# -*- coding: utf-8 -*-
"""Conector Yahoo Finance (chart API) — fechamentos diários.

Parser próprio do painel (precisão cheia, só fechamentos): o parser do
Stratum arredonda a 6 algarismos significativos e sobrescreve o último dia
com regularMarketPrice, o que serve ao mapa de eventos mas não à paridade
número a número do painel.

`range=max` rebaixa para mensal no Yahoo — por isso period1/period2 com
interval=1d. Timestamps são UTC; a data do pregão é a data UTC do carimbo
(pregões dos EUA caem no mesmo dia UTC).
"""
import datetime as dt
import time
import urllib.parse

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def _get_json(url, tentativas=4):
    ultimo = None
    for i in range(tentativas):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            ultimo = e
            time.sleep(3 * (i + 1))
    raise ultimo


def parse_chart(dados):
    """Extrai [(data, fechamento)] do JSON da chart API."""
    resultado = dados["chart"]["result"][0]
    ts = resultado["timestamp"]
    closes = resultado["indicators"]["quote"][0]["close"]
    saida = []
    for t, c in zip(ts, closes):
        if c is None:
            continue
        dia = dt.datetime.fromtimestamp(t, dt.timezone.utc).date()
        saida.append((dia, float(c)))
    return saida


def historico_diario(simbolo, desde=dt.date(1990, 1, 1), ate=None):
    ate = ate or (dt.date.today() + dt.timedelta(days=1))
    p1 = int(dt.datetime(desde.year, desde.month, desde.day,
                         tzinfo=dt.timezone.utc).timestamp())
    p2 = int(dt.datetime(ate.year, ate.month, ate.day,
                         tzinfo=dt.timezone.utc).timestamp())
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/"
           f"{urllib.parse.quote(simbolo)}?period1={p1}&period2={p2}&interval=1d")
    return parse_chart(_get_json(url))


def parse_chart_completo(dados):
    """Extrai (ajustado, cru, splits) do JSON com events.

    splits: [(data, fator)] com fator = numerador/denominador
    (10.0 num 10:1) — para ajustar shares históricas do EDGAR.
    """
    resultado = dados["chart"]["result"][0]
    ts = resultado["timestamp"]
    closes = resultado["indicators"]["quote"][0]["close"]
    adj = (resultado["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    ajustado, cru = [], []
    for i, t in enumerate(ts):
        dia = dt.datetime.fromtimestamp(t, dt.timezone.utc).date()
        if closes[i] is not None:
            cru.append((dia, float(closes[i])))
        if adj and adj[i] is not None:
            ajustado.append((dia, float(adj[i])))
    splits = []
    eventos = (resultado.get("events") or {}).get("splits") or {}
    for evento in eventos.values():
        dia = dt.datetime.fromtimestamp(evento["date"],
                                        dt.timezone.utc).date()
        denominador = evento.get("denominator") or 1
        splits.append((dia, float(evento.get("numerator", 1)) / denominador))
    return ajustado, cru, sorted(splits)


def historico_completo(simbolo, desde, ate=None):
    """Fechamentos ajustado e cru numa chamada só (events=div,splits)."""
    ate = ate or (dt.date.today() + dt.timedelta(days=1))
    p1 = int(dt.datetime(desde.year, desde.month, desde.day,
                         tzinfo=dt.timezone.utc).timestamp())
    p2 = int(dt.datetime(ate.year, ate.month, ate.day,
                         tzinfo=dt.timezone.utc).timestamp())
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/"
           f"{urllib.parse.quote(simbolo)}?period1={p1}&period2={p2}"
           f"&interval=1d&events=div,splits")
    return parse_chart_completo(_get_json(url))


def historico_lote(simbolos, desde, ate=None, trabalhadores=8):
    """Coleta vários símbolos em paralelo (constituintes).

    Devolve {simbolo: (ajustado, cru)}; símbolo que falhar fica fora do
    dict e entra em `falhas` — uma ação fora do ar não derruba o lote.
    """
    from concurrent.futures import ThreadPoolExecutor

    def um(simbolo):
        return simbolo, historico_completo(simbolo, desde, ate)

    saida, falhas = {}, []
    with ThreadPoolExecutor(max_workers=trabalhadores) as pool:
        for futuro in pool.map(lambda s: _tentar(um, s), simbolos):
            simbolo, resultado, erro = futuro
            if erro:
                falhas.append({"simbolo": simbolo, "erro": erro})
            else:
                saida[simbolo] = resultado
    return saida, falhas


def _tentar(fn, simbolo):
    try:
        s, r = fn(simbolo)
        return s, r, None
    except Exception as e:
        return simbolo, None, f"{type(e).__name__}: {str(e)[:160]}"


def cotacao_intradiaria(simbolo):
    """Última cotação de 1m + fechamento anterior (faixa ao vivo).

    Devolve {preco, fechamento_anterior, horario} ou None. O Yahoo
    devolve `regularMarketPrice` e `chartPreviousClose` no meta.
    """
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/"
           f"{urllib.parse.quote(simbolo)}?interval=1m&range=1d")
    dados = _get_json(url, tentativas=2)
    resultado = dados["chart"]["result"][0]
    meta = resultado.get("meta") or {}
    preco = meta.get("regularMarketPrice")
    anterior = meta.get("chartPreviousClose") or meta.get("previousClose")
    if preco is None:
        return None
    horario = meta.get("regularMarketTime")
    return {
        "preco": float(preco),
        "fechamento_anterior": float(anterior) if anterior else None,
        "horario": (dt.datetime.fromtimestamp(horario, dt.timezone.utc)
                    .isoformat() if horario else None),
    }


def parse_quote_caps(dados):
    """Extrai {simbolo: valor de mercado em US$} do JSON da quote API.

    Símbolo sem `marketCap` (ou ≤ 0) fica fora — peso ausente é
    declarado no snapshot, nunca inventado.
    """
    saida = {}
    for item in (dados.get("quoteResponse") or {}).get("result") or []:
        simbolo = item.get("symbol")
        cap = item.get("marketCap")
        if simbolo and cap:
            saida[simbolo] = float(cap)
    return saida


def _sessao_com_crumb():
    """Sessão requests com cookie + crumb da quote API do Yahoo."""
    sessao = requests.Session()
    sessao.headers.update(UA)
    sessao.get("https://fc.yahoo.com", timeout=30)
    r = sessao.get("https://query1.finance.yahoo.com/v1/test/getcrumb",
                   timeout=30)
    r.raise_for_status()
    return sessao, r.text.strip()


def valores_de_mercado(simbolos, lote=50):
    """Valor de mercado (US$) por símbolo, via quote API em lotes.

    Devolve {simbolo: cap}; cada lote tem até 3 tentativas (crumb
    renovado em 401/403 ou resposta vazia, espera crescente em falha
    de rede). Lote que falhar de vez fica fora — a cobertura é
    declarada no snapshot. Levanta se nenhum lote responder: a
    rodada mantém a última coleta boa do banco.
    """
    saida = {}
    sessao, crumb = _sessao_com_crumb()
    ultimo_erro = None
    for i in range(0, len(simbolos), lote):
        grupo = simbolos[i:i + lote]
        for tentativa in range(3):
            url = ("https://query1.finance.yahoo.com/v7/finance/quote"
                   f"?symbols={','.join(grupo)}&crumb={crumb}")
            try:
                r = sessao.get(url, timeout=60)
                if r.status_code in (401, 403):
                    sessao, crumb = _sessao_com_crumb()
                    continue
                r.raise_for_status()
                caps = parse_quote_caps(r.json())
                if not caps:
                    sessao, crumb = _sessao_com_crumb()
                    continue
                saida.update(caps)
                break
            except Exception as e:
                ultimo_erro = e
                time.sleep(3 * (tentativa + 1))
    if not saida:
        raise ultimo_erro or RuntimeError("quote API sem caps")
    return saida
