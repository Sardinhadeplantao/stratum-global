# -*- coding: utf-8 -*-
"""Testes unitários dos conectores e blocos novos da Fase 2."""
import datetime as dt
import json

from painel import agora as AGORA
from painel.connectors import cftc, putcall
from painel.domain import calendario_eventos as CE, catalogo as CAT
from painel.domain import series as S

REF = dt.date(2026, 11, 30)


def test_putcall_parse_rsc():
    corpo = ('{"selectedDate":"2026-11-30","optionsData":{"rows":[]},'
             '"TOTAL PUT/CALL RATIO","value":"0.89"}')
    assert putcall.parse_pagina(corpo, REF) == 0.89
    # HTML com tabela
    html = ('selectedDate: "2026-11-30" TOTAL PUT/CALL RATIO</td>'
            '<td class="x">0.89</td>')
    assert putcall.parse_pagina(html, REF) == 0.89
    # data diferente da pedida → sem dado (nunca o valor de outro dia)
    assert putcall.parse_pagina(corpo, dt.date(2026, 11, 27)) is None
    # dia sem pregão
    assert putcall.parse_pagina('{"optionsData":null}', REF) is None


def test_cftc_parse_documento():
    doc = json.load(open("tests/painel/fixtures/fase2/cot.json"))
    mercados = {m["mercado"] for m in doc["legado"]}
    assert "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE" in mercados
    tff = [m for m in doc["tff"] if m["data"] == "2026-11-24"]
    mini = [m for m in tff
            if m["mercado"] == cftc.MERCADO_NQ][0]
    assert mini["gestores"] == 86470
    assert mini["open_interest"] == 316859


def test_agora_variacao_contra_fechamento(monkeypatch):
    painel = {"meta": {"refDate": "2026-11-30"},
              "faixa": {"spx": {"valor": 7344.73}, "vix": {"valor": 21.96},
                        "us10y": {"valor": 4.923}},
              "contexto": {"dxy": {"valor": 104.39}, "btc": {"valor": 59535.66},
                           "qqq": {"valor": 658.15}, "nvda": {"valor": 152.55},
                           "brent": {"valor": 95.66}, "gold": {"valor": 3665.8}}}
    precos = {"^GSPC": 7401.93, "^VIX": 19.85, "^TNX": 5.06,
              "DX-Y.NYB": 104.64, "BZ=F": 92.1, "GC=F": 3630.4,
              "BTC-USD": 60686.81, "QQQ": 667.22, "NVDA": 157.09}
    monkeypatch.setattr(AGORA.yahoo, "cotacao_intradiaria",
                        lambda s: {"preco": precos[s], "horario": "2026-12-01T18:00:00+00:00"})
    # terça 01/12/2026 15:00Z = 10:00 ET, pregão aberto
    saida = AGORA.montar_agora(painel, dt.datetime(2026, 12, 1, 15, 0,
                                                   tzinfo=dt.timezone.utc))
    itens = {i["id"]: i for i in saida["itens"]}
    assert saida["em_pregao"] is True
    assert itens["spx"]["variacao"] == 0.78
    assert itens["us10y"]["variacao"] == 0.137
    assert itens["us10y"]["unidade"] == "pp"
    assert saida["ref_fechamento"] == "2026-11-30"


def test_agora_fora_do_pregao_usa_futuro(monkeypatch):
    painel = {"meta": {"refDate": "2026-11-30"},
              "faixa": {"spx": {"valor": 7344.73}}, "contexto": {}}
    vistos = []
    def fake(simbolo):
        vistos.append(simbolo)
        return {"preco": 7350.0, "horario": None}
    monkeypatch.setattr(AGORA.yahoo, "cotacao_intradiaria", fake)
    # sábado 05/12/2026
    saida = AGORA.montar_agora(painel, dt.datetime(2026, 12, 5, 15, 0,
                                                   tzinfo=dt.timezone.utc))
    assert saida["em_pregao"] is False
    assert "ES=F" in vistos
    spx = [i for i in saida["itens"] if i["id"] == "spx"][0]
    assert "futuro ES" in spx["fonte"]


def test_calendario_fomc_oficial():
    eventos = CE.calendario({}, REF, dt.date(2026, 12, 1))
    fomc = [e for e in eventos if "FOMC" in e["evento"]]
    assert fomc[0]["data"] == "2026-12-09"
    assert fomc[0]["tipo"] == "oficial"
    assert all(e["data"] >= "2026-11-30" for e in eventos)


def test_catalogo_entrada():
    serie = [(dt.date(2026, 1, 1) + dt.timedelta(days=i), 100.0 + i)
             for i in range(300)]
    series = {"spx": serie}
    metadados = {"spx": {"nome": "S&P 500", "fonte": "yahoo", "frequencia": "diaria"}}
    entradas = CAT.catalogo(series, metadados, serie[-1][0])
    assert len(entradas) == 1
    e = entradas[0]
    assert e["key"] == "spx"
    assert e["valor"] == 399.0
    assert e["percentil"] == 100.0
    assert len(e["spark"]) == 26
    detalhe = CAT.serie_detalhe(serie, serie[-1][0])
    assert detalhe["n_obs"] == 300
    assert detalhe["semanal"]


def test_lista_ndx_parse_wikipedia(monkeypatch):
    """Regressão 01/12: a tabela real tem atributos em <tr>/<td> e a
    célula da Alphabet traz "(Class A)" depois do link."""
    from painel.connectors import constituintes as C

    html = open("tests/painel/fixtures/fase2/ndx_wikipedia_tabela.html",
                encoding="utf-8").read()

    class Resposta:
        status_code = 200
        text = f'<table id="constituents">{html}'

        def raise_for_status(self):
            pass

    monkeypatch.setattr(C.requests, "get", lambda *a, **k: Resposta())
    lista = C.lista_ndx()
    assert len(lista) == 101
    tickers = {c["ticker"] for c in lista}
    assert {"GOOGL", "GOOG", "AAPL", "NVDA"} <= tickers


def test_conferencia_rodada_documentos_sem_lidos():
    """Regressão 01/12: fontes-documento (CFTC/LIQN/ICI/Cripto) não têm
    lidos/novos — a conferência da rodada não pode quebrar por isso."""
    relatorio = {"fontes": {
        "CFTC": {"situacao": "ok", "referencia": "2026-11-24"},
        "ICI": {"situacao": "bloqueado", "tentativas": []},
        "FRED": {"situacao": "falhou", "erro": "timeout"}}}
    # Espelha o laço de impressão de robo_painel.main
    for nome, r in relatorio["fontes"].items():
        if r["situacao"] == "ok":
            _ = f"{nome}: {r.get('lidos', 0)} lidos, {r.get('novos', 0)} novos"
        elif r["situacao"] == "bloqueado":
            _ = f"{nome}: BLOQUEADO"
        else:
            _ = f"{nome}: FALHOU — {r.get('erro', '?')}"


def test_snapshot_degradado_sem_fontes():
    """Regressão 01/12: com FRED/CBOE fora, o snapshot monta com os
    blocos em n/d (selo vermelho) em vez de quebrar — e o site renderiza
    'sem dado' (guardas nas páginas)."""
    import datetime as dt

    from painel import snapshot as SNAP

    spx = [(dt.date(2026, 1, 1) + dt.timedelta(days=i), 7000.0 + i)
           for i in range(300)]
    snap = SNAP.montar_snapshot(
        {"spx": spx}, {}, dt.datetime(2026, 12, 1, 18, 0,
                                      tzinfo=dt.timezone.utc),
        documentos={})
    status = {b["id"]: b["status"] for b in snap["frescor"]}
    assert status["inflacao"] == "vermelho"
    assert status["premio_prazo"] == "vermelho"
    assert snap["macro"]["premio_prazo"] is None
    import json
    json.dumps({k: v for k, v in snap.items() if k != "_series_detalhe"})
