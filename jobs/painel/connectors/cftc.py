# -*- coding: utf-8 -*-
"""CFTC Commitments of Traders (COT) — ZIPs anuais públicos.

- Legacy (fut_fin_txt): líquido não-comercial dos contratos de S&P 500;
- TFF (fut_tff_txt): categorias do E-mini Nasdaq-100 (dealers, gestores,
  alavancados, outros reportáveis, não-reportáveis) + micro.
A data de referência é a terça-feira do relatório (publicado na sexta).
Valores em US$ bi: contratos × multiplicador × nível do índice.
"""
import csv
import datetime as dt
import io
import zipfile

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
BASE = "https://www.cftc.gov/files/dea/history"

MERCADOS_SP = [
    "S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE",
    "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",
    "MICRO E-MINI S&P 500 INDEX - CHICAGO MERCANTILE EXCHANGE",
    "ADJUSTED INT RATE S&P 500 TOTL - CHICAGO MERCANTILE EXCHANGE",
]
MERCADO_NQ = "NASDAQ MINI - CHICAGO MERCANTILE EXCHANGE"
MERCADO_NQ_MICRO = "MICRO E-MINI NASDAQ-100 INDEX - CHICAGO MERCANTILE EXCHANGE"
MULT_EMINI_NQ = 20.0
MULT_MICRO_NQ = 2.0


def _baixar_zip(nome):
    r = requests.get(f"{BASE}/{nome}", headers=UA, timeout=120)
    r.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(r.content))


def _linhas(zf):
    nome = zf.namelist()[0]
    texto = zf.read(nome).decode("utf-8", errors="replace")
    return list(csv.DictReader(io.StringIO(texto)))


def _int(valor):
    try:
        return int(float(str(valor).replace(",", "")))
    except (TypeError, ValueError):
        return None


def _data(linha):
    bruto = (linha.get("Report_Date_as_YYYY-MM-DD")
             or linha.get("As of Date in Form YYYY-MM-DD")
             or linha.get("As_of_Date_In_Form_YYMMDD") or "")
    try:
        return dt.date.fromisoformat(bruto.strip()[:10])
    except ValueError:
        return None


def _mercado(linha):
    return (linha.get("Market_and_Exchange_Names")
            or linha.get("Market and Exchange Names") or "").strip()


def coletar_legado(ano):
    """[{mercado, data, liquido_nao_comercial, open_interest}] do ano."""
    zf = _baixar_zip(f"deacot{ano}.zip")
    saida = []
    for linha in _linhas(zf):
        if _mercado(linha) not in MERCADOS_SP:
            continue
        longo = _int(linha.get("Noncommercial Positions-Long (All)"))
        curto = _int(linha.get("Noncommercial Positions-Short (All)"))
        if longo is None or curto is None:
            continue
        saida.append({
            "mercado": _mercado(linha), "data": _data(linha).isoformat(),
            "liquido_nao_comercial": longo - curto,
            "open_interest": _int(linha.get("Open Interest (All)")),
        })
    return saida


def _liquido(linha, prefixo):
    longo = _int(linha.get(f"{prefixo}_Positions_Long_All"))
    curto = _int(linha.get(f"{prefixo}_Positions_Short_All"))
    if longo is None or curto is None:
        return None
    return longo - curto


def coletar_tff(ano):
    """Linhas TFF do Nasdaq-100 (consolidado e micro) do ano."""
    zf = _baixar_zip(f"fut_fin_txt_{ano}.zip")
    saida = []
    for linha in _linhas(zf):
        mercado = _mercado(linha)
        if mercado not in (MERCADO_NQ, MERCADO_NQ_MICRO):
            continue
        saida.append({
            "mercado": mercado, "data": _data(linha).isoformat(),
            "open_interest": _int(linha.get("Open_Interest_All")),
            "dealers": _liquido(linha, "Dealer"),
            "gestores": _liquido(linha, "Asset_Mgr"),
            "alavancados": _liquido(linha, "Lev_Money"),
            "outros": _liquido(linha, "Other_Rept"),
            "nao_reportaveis": _liquido(linha, "NonRept"),
        })
    return saida


def coletar(ano_ref):
    """Documento COT completo (ano corrente + anterior p/ virada)."""
    legado, tff = [], []
    for ano in (ano_ref - 1, ano_ref):
        try:
            legado += coletar_legado(ano)
        except Exception:
            pass
        try:
            tff += coletar_tff(ano)
        except Exception:
            pass
    if not legado and not tff:
        raise RuntimeError("CFTC: nenhum ZIP baixou")
    datas = [l["data"] for l in legado + tff]
    return {"legado": legado, "tff": tff,
            "data_mais_recente": max(datas) if datas else None}
