# -*- coding: utf-8 -*-
"""Put/Call total da CBOE via página de estatísticas diárias.

Rota pública viva (pesquisa de 01/12/2026): a página
`cboe.com/markets/us/options/market-statistics/daily?dt=AAAA-MM-DD`
é renderizada no servidor e traz a tabela de ratios em texto; com o
header `RSC: 1` devolve o payload leve (~174 KB). Histórico desde
2019-10-07 (minDate da página). Dia sem pregão devolve optionsData
nulo — tratado como "sem dado", nunca como erro. A data retornada é
sempre conferida contra a pedida (selectedDate).
"""
import datetime as dt
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

URL = "https://www.cboe.com/markets/us/options/market-statistics/daily"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
MIN_DATA = dt.date(2019, 10, 7)

_RE_TOTAL = re.compile(r'TOTAL PUT/CALL RATIO"?\s*,\s*"value"\s*:\s*"([0-9.]+)"')
_RE_TOTAL_HTML = re.compile(r"TOTAL PUT/CALL RATIO</td><td[^>]*>([0-9.]+)</td>")
_RE_SELECTED = re.compile(r'"selectedDate"\s*:\s*"(\d{4}-\d{2}-\d{2})"')


def parse_pagina(texto, data_pedida):
    """Extrai o Put/Call total; None se a página não é do dia pedido."""
    m_sel = _RE_SELECTED.search(texto)
    if m_sel and m_sel.group(1) != data_pedida.isoformat():
        return None
    if "optionsData\":null" in texto.replace(" ", ""):
        return None
    m = _RE_TOTAL.search(texto) or _RE_TOTAL_HTML.search(texto)
    return float(m.group(1)) if m else None


def putcall_do_dia(data, tentativas=3):
    """Put/Call total de um pregão, ou None (sem pregão/sem dado)."""
    if data < MIN_DATA:
        return None
    ultimo = None
    for i in range(tentativas):
        try:
            r = requests.get(URL, params={"dt": data.isoformat()},
                             headers={**UA, "RSC": "1"}, timeout=45)
            r.raise_for_status()
            return parse_pagina(r.text, data)
        except Exception as e:
            ultimo = e
            time.sleep(2 * (i + 1))
    raise ultimo


def historico(datas, trabalhadores=4):
    """{data: valor} para os pregões pedidos (falhas viram ausência)."""
    saida = {}

    def um(data):
        try:
            return data, putcall_do_dia(data), None
        except Exception as e:
            return data, None, f"{type(e).__name__}: {str(e)[:120]}"

    with ThreadPoolExecutor(max_workers=trabalhadores) as pool:
        for data, valor, _erro in pool.map(um, datas):
            if valor is not None:
                saida[data] = valor
    return saida
