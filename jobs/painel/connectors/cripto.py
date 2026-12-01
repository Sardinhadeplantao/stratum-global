# -*- coding: utf-8 -*-
"""Cripto: Fear & Greed (alternative.me) e dominância/market cap
(CoinGecko público). BTC/ETH de preço vêm do Yahoo (séries)."""
import datetime as dt

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
URL_FNG = "https://api.alternative.me/fng/?limit=1"
URL_GLOBAL = "https://api.coingecko.com/api/v3/global"


def coletar():
    saida = {"fonte": "alternative.me (Fear & Greed) + CoinGecko (global)"}
    r = requests.get(URL_FNG, headers=UA, timeout=30)
    r.raise_for_status()
    dado = (r.json().get("data") or [{}])[0]
    saida["fear_greed"] = int(dado["value"])
    saida["fear_greed_rotulo"] = dado.get("value_classification")
    saida["fear_greed_data"] = dt.datetime.fromtimestamp(
        int(dado["timestamp"]), dt.timezone.utc).date().isoformat()
    try:
        g = requests.get(URL_GLOBAL, headers=UA, timeout=30)
        g.raise_for_status()
        dados = g.json().get("data") or {}
        saida["dominancia_btc_pct"] = round(
            (dados.get("market_cap_percentage") or {}).get("btc", 0), 1)
        total = (dados.get("total_market_cap") or {}).get("usd")
        saida["market_cap_total_tri"] = round(total / 1e12, 2) if total else None
    except Exception:
        saida["dominancia_btc_pct"] = None
        saida["market_cap_total_tri"] = None
    return saida
