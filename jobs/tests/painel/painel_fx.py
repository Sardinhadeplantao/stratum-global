# -*- coding: utf-8 -*-
"""Fixtures dos testes do painel: dado real colhido em 01/12/2026.

Os arquivos em fixtures/ são as respostas reais das fontes (CBOE, FRED
público, Yahoo, Shiller) até 01/12/2026. Os testes reproduzem os valores
de produção do fechamento de 30/11/2026 a partir deles, sem rede.
"""
import csv
import datetime as dt
import json
import os

import pytest


from painel.connectors import cboe, fred

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
REF = dt.date(2026, 11, 30)
COLETA = dt.datetime(2026, 12, 1, 13, 32, tzinfo=dt.timezone.utc)


def _cboe(indice):
    with open(os.path.join(FIX, f"cboe_{indice}.csv")) as f:
        return cboe.parse_csv(f.read())


def _fred(serie_id):
    with open(os.path.join(FIX, f"fred_{serie_id}.csv")) as f:
        return fred.parse_csv_publico(f.read())


def _yahoo(nome):
    with open(os.path.join(FIX, f"yahoo_{nome}.json")) as f:
        dados = json.load(f)
    return [(dt.date.fromisoformat(d), v) for d, v in dados["serie"]]


def _shiller():
    registro = []
    with open(os.path.join(FIX, "shiller_mensal.csv")) as f:
        for linha in csv.DictReader(f):
            def num(chave):
                return float(linha[chave]) if linha[chave] else None
            registro.append((dt.date.fromisoformat(linha["data"]),
                             num("preco"), num("dividendo"), num("lucro"),
                             num("cpi"), num("cape_oficial")))
    return registro




@pytest.fixture(scope="session")
def series():
    """Todas as séries do núcleo, por chave, a partir dos fixtures reais."""
    s = {
        "vix": _yahoo("vix_y"), "vix3m": _yahoo("vix3m_y"),
        "vvix": _yahoo("vvix_y"),
        "vix6m": _cboe("VIX6M"), "vix9d": _cboe("VIX9D"),
        "vix1d": _cboe("VIX1D"), "vix1y": _cboe("VIX1Y"),
        "cor3m": _cboe("COR3M"), "rvx": _cboe("RVX"),
        "vxn": _cboe("VXN"), "vxd": _cboe("VXD"), "skew": _cboe("SKEW"),
        "vixeq": _cboe("VIXEQ"),
        "spx": _yahoo("spx"), "move": _yahoo("move"), "dxy": _yahoo("dxy"),
        "hyg": _yahoo("hyg"), "tlt": _yahoo("tlt"), "nvda": _yahoo("nvda"),
        "eurusd": _yahoo("eurusd"), "usdjpy": _yahoo("usdjpy"),
        "gbpusd": _yahoo("gbpusd"), "tnx": _yahoo("tnx"), "fvx": _yahoo("fvx"),
        "tyx": _yahoo("tyx"), "irx": _yahoo("irx"),
        "baa10y": _fred("BAA10Y"), "premio_prazo_10y": _fred("THREEFYTP10"),
        "real10y": _fred("DFII10"), "hy_oas": _fred("BAMLH0A0HYM2"),
        "ccc_oas": _fred("BAMLH0A3HYC"), "ig_oas": _fred("BAMLC0A0CM"),
        "effr": _fred("EFFR"), "sofr": _fred("SOFR"), "iorb": _fred("IORB"),
        "dgs3mo": _fred("DGS3MO"), "dgs2": _fred("DGS2"), "dgs5": _fred("DGS5"),
        "dgs10": _fred("DGS10"), "dgs30": _fred("DGS30"),
        "t10yie": _fred("T10YIE"), "t5yie": _fred("T5YIE"),
        "t5yifr": _fred("T5YIFR"), "dfedtaru": _fred("DFEDTARU"),
        "dfedtarl": _fred("DFEDTARL"), "nfci": _fred("NFCI"),
        "cpi": _fred("CPIAUCSL"), "cpi_core": _fred("CPILFESL"),
        "pce": _fred("PCEPI"), "pce_core": _fred("PCEPILFE"),
        "ppi": _fred("PPIFIS"), "ppi_commodities": _fred("PPIACO"),
        "ppi_core": _fred("WPSFD49116"), "icsa": _fred("ICSA"),
        "ccsa": _fred("CCSA"), "payems": _fred("PAYEMS"),
        "unrate": _fred("UNRATE"), "u6rate": _fred("U6RATE"),
        "sahm": _fred("SAHMREALTIME"), "inadimplencia": _fred("DRALACBS"),
        "cpatax": _fred("CPATAX"), "gdp": _fred("GDP"),
    }
    from painel.domain import series as S
    s["vix_vix3m"] = S.razao(s["vix"], s["vix3m"])
    # Put/Call: sem rota pública viva (sonda 01/12); valor de produção de
    # 30/11/2026 para o teste do placar — série de um ponto, datada.
    s["put_call"] = [(REF, 0.89)]
    return s


@pytest.fixture(scope="session")
def registro_shiller():
    return _shiller()


@pytest.fixture(scope="session")
def strip_zq():
    """Strip ZQ de produção (01/12/2026) — insumos do teste do Kuttner."""
    with open(os.path.join(FIX, "juros-producao.json")) as f:
        bruto = json.load(f)
    strip = {}
    for item in bruto["juros"]["zq_strip"]:
        ano, mes = (int(x) for x in item["vencimento"].split("-"))
        strip[(ano, mes)] = {
            "preco": item["preco"],
            "data": dt.date.fromisoformat(item["data"]),
        }
    return strip
