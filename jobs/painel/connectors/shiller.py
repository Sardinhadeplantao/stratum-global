# -*- coding: utf-8 -*-
"""Conector Shiller — registro mensal público (shillerdata.com).

O arquivo atual vive em shillerdata.com (link versionado no HTML da
página); a cópia antiga de Yale (econ.yale.edu) parou em set/2023 e só
serve de reserva. Planilha "Data": Date, P, D, E, CPI, ..., CAPE na
coluna 12. Devolve tuplas (data, preço, dividendo, lucro, cpi,
cape_oficial) mensais desde 1871. O CAPE oficial da coluna serve de
conferência do cálculo próprio.
"""
import datetime as dt
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
PAGINA = "https://shillerdata.com"
URL_RESERVA = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
_PADRAO_LINK = re.compile(r'href="([^"]*ie_data\.xls[^"]*)"', re.I)


def parse_xls(conteudo):
    import xlrd
    wb = xlrd.open_workbook(file_contents=conteudo)
    ws = wb.sheet_by_name("Data")
    saida = []
    for i in range(8, ws.nrows):
        data = ws.cell_value(i, 0)
        if not isinstance(data, (int, float)) or data < 1871:
            continue
        ano = int(data)
        mes = int(round((data - ano) * 100))
        if mes < 1 or mes > 12:
            continue

        def num(col):
            v = ws.cell_value(i, col)
            return float(v) if isinstance(v, (int, float)) and v != "" else None

        saida.append((dt.date(ano, mes, 1), num(1), num(2), num(3),
                      num(4), num(12)))
    return saida


def _url_atual():
    r = requests.get(PAGINA, headers=UA, timeout=60)
    r.raise_for_status()
    m = _PADRAO_LINK.search(r.text)
    if not m:
        raise ValueError("link do ie_data.xls não encontrado em shillerdata.com")
    return m.group(1)


def registro():
    ultimo = None
    for i in range(4):
        try:
            url = _url_atual()
            r = requests.get(url, headers=UA, timeout=120)
            r.raise_for_status()
            return parse_xls(r.content)
        except Exception as e:
            ultimo = e
            time.sleep(3 * (i + 1))
    # reserva: cópia de Yale (parada em set/2023; só em último caso)
    try:
        r = requests.get(URL_RESERVA, headers=UA, timeout=60)
        r.raise_for_status()
        return parse_xls(r.content)
    except Exception:
        raise ultimo
