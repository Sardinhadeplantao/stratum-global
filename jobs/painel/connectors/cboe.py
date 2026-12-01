# -*- coding: utf-8 -*-
"""Conector CBOE — CSVs públicos diários dos índices de volatilidade.

URL: https://cdn.cboe.com/api/global/us_indices/daily_prices/{IDX}_History.csv
(responde 307 sem seguir redirect — requests segue por padrão).
Formato: DATE,OPEN,HIGH,LOW,CLOSE com data MM/DD/YYYY. Usamos o CLOSE.

Put/Call: a URL histórica (totalpc.csv) morreu (404 em 01/12/2026). A
sonda tenta as rotas conhecidas; sem rota viva, a série fica n/d com a
data do último valor bom — nunca inventada.
"""
import csv
import datetime as dt
import io
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
BASE = "https://cdn.cboe.com/api/global/us_indices/daily_prices"

INDICES = ["VIX", "VIX3M", "VIX6M", "VIX9D", "VIX1D", "VIX1Y", "VVIX",
           "COR3M", "RVX", "VXN", "VXD", "SKEW", "VIXEQ"]


def parse_csv(texto):
    """Aceita os dois formatos da CBOE: OHLC (5 colunas, fecha na 5ª) e
    valor único (2 colunas: DATE,VALOR — VVIX, SKEW, VIXEQ)."""
    saida = []
    leitor = csv.reader(io.StringIO(texto))
    cabecalho = next(leitor, None)
    if not cabecalho or cabecalho[0].strip().upper() != "DATE":
        raise ValueError("formato CBOE inesperado")
    coluna_valor = 4 if len(cabecalho) >= 5 else 1
    for linha in leitor:
        if len(linha) <= coluna_valor:
            continue
        try:
            data = dt.datetime.strptime(linha[0].strip(), "%m/%d/%Y").date()
            saida.append((data, float(linha[coluna_valor])))
        except ValueError:
            continue
    return saida


def _get(url, tentativas=4):
    ultimo = None
    for i in range(tentativas):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            r.raise_for_status()
            return r
        except Exception as e:
            ultimo = e
            time.sleep(3 * (i + 1))
    raise ultimo


def historico(indice):
    r = _get(f"{BASE}/{indice}_History.csv")
    return parse_csv(r.text)


ROTAS_PUT_CALL = [
    "https://cdn.cboe.com/api/global/us_indices/daily_prices/PUTCALL_History.csv",
    "https://cdn.cboe.com/api/global/us_indices/daily_prices/totalpc.csv",
    "https://www.cboe.com/publish/scheduledtask/mktdata/datahouse/totalpc.csv",
]


def sonda_put_call():
    """Tenta as rotas conhecidas do Put/Call total. Devolve (status, detalhe)."""
    for url in ROTAS_PUT_CALL:
        try:
            r = requests.get(url, headers=UA, timeout=30)
            if r.status_code == 200 and r.text.strip():
                return "ok", f"{url} respondeu 200 ({len(r.text)} bytes)"
            detalhe = f"{url} -> HTTP {r.status_code}"
        except Exception as e:
            detalhe = f"{url} -> {type(e).__name__}"
    return "indisponivel", detalhe
