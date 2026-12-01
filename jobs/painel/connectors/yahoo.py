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
