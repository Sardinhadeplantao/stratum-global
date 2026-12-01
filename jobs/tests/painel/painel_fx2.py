# -*- coding: utf-8 -*-
"""Fixtures da Fase 2: séries e documentos reais colhidos em 01/12/2026.

- FRED: CSVs da API oficial (pesquisa de rotas FRED/BLS, 01/12/2026);
- Yahoo/CBOE: chart API e CSVs públicos até 30/11/2026;
- Constituintes: lote Yahoo (ajustado+cru+splits) de 01/12/2026;
- EDGAR: companyconcept (sweep da pesquisa de viabilidade) + 8-K NVDA;
- COT: ZIPs anuais da CFTC baixados em 01/12/2026;
- Put/Call: backfill da página CBOE (2019–2026).
Sem rede: os testes de paridade reproduzem a produção de 30/11/2026.
"""
import csv
import datetime as dt
import gzip
import json
import os

import pytest

from painel import fontes as FONTES
from painel.connectors import cboe, constituintes as CONST, fred
from painel.domain import series as S

from painel_fx import COLETA, REF, registro_shiller, series, strip_zq  # noqa: F401

FIX2 = os.path.join(os.path.dirname(__file__), "fixtures", "fase2")


def _fred2(serie_id):
    with open(os.path.join(FIX2, "fred", f"fred_{serie_id}.csv")) as f:
        return fred.parse_csv_publico(f.read())


def _yahoo2(nome):
    with open(os.path.join(FIX2, "yahoo", f"{nome}.json")) as f:
        return [(dt.date.fromisoformat(d), v) for d, v in json.load(f)]


def _cboe2(indice):
    with open(os.path.join(FIX2, f"cboe_{indice}.csv")) as f:
        return cboe.parse_csv(f.read())


@pytest.fixture(scope="session")
def series2(series):
    """Séries da Fase 1 + Fase 2, por chave."""
    s = dict(series)
    # FRED Fase 2 (símbolo → chave pelas definições de fontes.py)
    for definicao in FONTES.SERIES:
        if definicao["fonte"] != "fred":
            continue
        caminho = os.path.join(FIX2, "fred",
                               f"fred_{definicao['simbolo']}.csv")
        if os.path.exists(caminho):
            s[definicao["chave"]] = _fred2(definicao["simbolo"])
    # dgs10 da rodada real começa em 1986 (fontes); a fixture longa
    # (1962+) alimenta só dgs10_longo.
    from painel_fx import _fred as _fred1
    s["dgs10"] = _fred1("DGS10")
    # Yahoo Fase 2
    yahoo_map = {
        "spy": "spy", "rsp": "rsp", "qqq": "qqq", "soxx": "soxx",
        "ndx": "ndx", "gld": "gld", "cobre": "hg", "ouro": "gc",
        "brent": "bz", "wti": "cl", "btc": "btc", "eth": "eth",
        "dbmf": "dbmf", "kmlm": "kmlm",
        "xlb": "xlb", "xlc": "xlc", "xle": "xle", "xlf": "xlf",
        "xli": "xli", "xlk": "xlk", "xlp": "xlp", "xlre": "xlre",
        "xlu": "xlu", "xlv": "xlv", "xly": "xly",
    }
    for chave, nome in yahoo_map.items():
        s[chave] = _yahoo2(nome)
    s["cor1m"] = _yahoo2("cboe_COR1M")
    s["cor6m"] = _yahoo2("cboe_COR6M")
    s["cor1y"] = _yahoo2("cboe_COR1Y")
    # Constituintes (ajustado/cru) + splits
    with gzip.open(os.path.join(FIX2, "constituintes.json.gz"), "rt") as f:
        constituintes = json.load(f)
    splits = {}
    for simbolo, dados in constituintes.items():
        s[f"acao_{simbolo.lower()}"] = [
            (dt.date.fromisoformat(d), v) for d, v in dados["adj"]]
        s[f"preco_{simbolo.lower()}"] = [
            (dt.date.fromisoformat(d), v) for d, v in dados["cru"]]
        if dados["splits"]:
            splits[simbolo] = [(dt.date.fromisoformat(d), f)
                               for d, f in dados["splits"]]
    s["_splits"] = splits
    # Put/Call histórico completo (CBOE, 2019–2026)
    with open(os.path.join(FIX2, "putcall.json")) as f:
        s["put_call"] = [(dt.date.fromisoformat(d), v) for d, v in json.load(f)]
    return s


@pytest.fixture(scope="session")
def documentos2(series2):
    """Documentos de coleta bruta da Fase 2 (listas, COT, EDGAR)."""
    with open(os.path.join(FIX2, "lista_sp.csv")) as f:
        lista_sp = [{"ticker": r["Symbol"], "nome": r["Security"],
                     "setor": r["GICS Sector"], "cik": r["CIK"] or None}
                    for r in csv.DictReader(f)]
    with open(os.path.join(FIX2, "lista_ndx.csv")) as f:
        lista_ndx = [{"ticker": r["Ticker"], "nome": r["Company"]}
                     for r in csv.DictReader(f)]
    with open(os.path.join(FIX2, "cot.json")) as f:
        cot = json.load(f)
    # Agregados NDX a partir das fixtures EDGAR + preços crus
    ciks = CONST.mapa_cik()
    with open(os.path.join(FIX2, "edgar_ndx.json")) as f:
        edgar = json.load(f)
    trimestres, acoes_cik = {}, {}
    splits = series2.get("_splits", {})
    for cik_txt, dados in edgar.items():
        cik = int(cik_txt)
        trimestres[cik] = [
            (dt.date.fromisoformat(d), v, dt.date.fromisoformat(fl))
            for d, v, fl in dados["trimestres"]]
        acoes_hist = [(dt.date.fromisoformat(d), v)
                      for d, v in dados["acoes"]]
        acoes_cik[cik] = CONST.ajustar_shares_splits(
            acoes_hist, splits.get(dados["ticker"].replace(".", "-"), []))
    for c in lista_ndx:
        c["cik"] = ciks.get(c["ticker"])
    precos_crus = {c["ticker"]: series2.get(
        "preco_" + c["ticker"].replace(".", "-").lower(), [])
        for c in lista_ndx}
    datas_mensais = []
    ano, mes = 2016, 1
    while dt.date(ano, mes, 1) <= REF:
        proximo = dt.date(ano + (mes // 12), mes % 12 + 1, 1)
        datas_mensais.append(proximo - dt.timedelta(days=1))
        ano, mes = proximo.year, proximo.month
    lucro, mktcap, coberturas = CONST.agregar_ndx(
        lista_ndx, precos_crus, trimestres, acoes_cik, datas_mensais)
    series2["ndx_lucro_ttm"] = lucro
    series2["ndx_mktcap"] = mktcap
    # Shares do S&P (peso tech / treemap)
    acoes_ticker = {}
    caminho_acoes = os.path.join(FIX2, "acoes_sp.json.gz")
    if os.path.exists(caminho_acoes):
        with gzip.open(caminho_acoes, "rt") as f:
            bruto = json.load(f)
        for ticker, historico in bruto.items():
            acoes_hist = [(dt.date.fromisoformat(d), v) for d, v in historico]
            acoes_ticker[ticker] = [
                [d.isoformat(), v] for d, v in CONST.ajustar_shares_splits(
                    acoes_hist, splits.get(ticker.replace(".", "-"), []))]
    return {
        "cftc": cot,
        "liqn": None,
        "liqn_coletado_em": None,
        "ici_auto": None,
        "ici_manual": None,
        "lista_sp": lista_sp,
        "lista_ndx": lista_ndx,
        "acoes_por_ticker": acoes_ticker,
        "edgar_coberturas": coberturas,
        "cripto": {"fear_greed": 12, "fear_greed_rotulo": "Extreme Fear",
                   "fear_greed_data": "2026-12-01",
                   "dominancia_btc_pct": 57.9,
                   "market_cap_total_tri": 2.11,
                   "fonte": "alternative.me (Fear & Greed) + CoinGecko (global)"},
    }
