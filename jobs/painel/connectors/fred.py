# -*- coding: utf-8 -*-
"""Conector FRED — API oficial com chave, CSV público sem chave.

Com FRED_API_KEY no ambiente usa a API (api.stlouisfed.org), que traz
revisões com data de vintage. Sem chave, cai para o CSV público
(fredgraph.csv) — mesma rota pública que o Stratum usa (decisão 0011:
arquivo público antes de API com chave). A rota usada fica registrada na
rodada; o valor da chave nunca é impresso.

Limite conhecido: as séries ICE BofA (OAS) vêm com 3 anos na rota pública
(restrição da ICE); a API também limita. O banco acumula o histórico daqui
em diante.
"""
import csv
import datetime as dt
import io
import os
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def _get(url, params=None, tentativas=4):
    ultimo = None
    for i in range(tentativas):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=60)
            r.raise_for_status()
            return r
        except Exception as e:
            ultimo = e
            time.sleep(3 * (i + 1))
    raise ultimo


def parse_csv_publico(texto):
    """CSV do fredgraph: observation_date,VALOR ("." = sem observação)."""
    saida = []
    leitor = csv.reader(io.StringIO(texto))
    next(leitor, None)
    for linha in leitor:
        if len(linha) < 2 or linha[1] in (".", ""):
            continue
        try:
            data = dt.date.fromisoformat(linha[0])
            saida.append((data, float(linha[1])))
        except ValueError:
            continue
    return saida


def _via_api(serie_id, chave, desde):
    r = _get("https://api.stlouisfed.org/fred/series/observations", params={
        "series_id": serie_id, "api_key": chave, "file_type": "json",
        "observation_start": desde.isoformat(),
    })
    saida = []
    for obs in r.json().get("observations", []):
        if obs["value"] in (".", ""):
            continue
        saida.append((dt.date.fromisoformat(obs["date"]), float(obs["value"])))
    return saida


def _via_csv_publico(serie_id):
    r = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={serie_id}")
    return parse_csv_publico(r.text)


def historico(serie_id, desde=dt.date(1986, 1, 1)):
    """Histórico da série. Devolve (observações, rota) — rota ∈ {api, csv}."""
    chave = os.environ.get("FRED_API_KEY")
    if chave:
        try:
            return _via_api(serie_id, chave, desde), "api"
        except Exception:
            pass  # cai para o CSV público; a rodada registra a rota
    return _via_csv_publico(serie_id), "csv_publico"
