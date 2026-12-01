# -*- coding: utf-8 -*-
"""Faixa ao vivo ("agora") — rota (b): JSON gerado pelo robô de 15 min.

O fetch client-side ao Yahoo é inviável (a chart API não manda
Access-Control-Allow-Origin — testado em 01/12/2026, query1/query2 e
preflight). Então o robô do Stratum (15 min) gera `agora.json` com
cotações de 1 minuto e o site lê esse JSON. A variação é sempre
contra o fechamento do snapshot (nunca contra a referência do Yahoo),
com o horário da cotação e a fonte rotulados. Fora do pregão, o SPX
vem do futuro ES=F, rotulado.
"""
import datetime as dt
import json
import os

from .connectors import yahoo
from .domain import calendario as CAL
from .domain import series as S

FUSO_ET = dt.timezone(dt.timedelta(hours=-5))

ITENS = [
    ("spx", "S&P 500", "^GSPC", "ES=F"),
    ("vix", "VIX", "^VIX", None),
    ("dxy", "DXY (dólar)", "DX-Y.NYB", None),
    ("us10y", "US 10 anos", "^TNX", None),
    ("brent", "Brent", "BZ=F", None),
    ("ouro", "Ouro", "GC=F", None),
    ("btc", "Bitcoin", "BTC-USD", None),
    ("qqq", "QQQ", "QQQ", None),
    ("nvda", "NVDA", "NVDA", None),
]


def _em_pregao(agora_utc):
    et = agora_utc.astimezone(FUSO_ET)
    if not CAL.eh_pregao(et.date()):
        return False
    minutos = et.hour * 60 + et.minute
    return 9 * 60 + 30 <= minutos < 16 * 60


def montar_agora(painel, agora_utc=None):
    """painel: snapshot (dict) com os fechamentos de referência."""
    agora_utc = agora_utc or dt.datetime.now(dt.timezone.utc)
    fechamentos = {}
    for id_, item in (painel.get("faixa") or {}).items():
        if isinstance(item, dict):
            fechamentos[id_] = item.get("valor")
    contexto = painel.get("contexto") or {}
    for chave in ("btc", "qqq", "nvda", "brent", "dxy", "vix"):
        if contexto.get(chave):
            fechamentos.setdefault(chave, contexto[chave].get("valor"))
    if contexto.get("gold"):
        fechamentos["ouro"] = contexto["gold"].get("valor")
    em_pregao = _em_pregao(agora_utc)
    itens = []
    for id_, nome, simbolo, simbolo_fora in ITENS:
        simbolo_uso = simbolo if (em_pregao or not simbolo_fora) else simbolo_fora
        rotulo_fonte = "Yahoo Finance (1m)"
        if simbolo_uso == "ES=F":
            rotulo_fonte = "Yahoo Finance — futuro ES (fora do pregão)"
        try:
            cotacao = yahoo.cotacao_intradiaria(simbolo_uso)
        except Exception:
            continue
        preco = cotacao.get("preco")
        fechamento = fechamentos.get(id_)
        if preco is None or fechamento is None:
            continue
        if id_ == "us10y":
            variacao = S.arred(preco - fechamento, 3)
            unidade = "pp"
        else:
            variacao = S.arred(100.0 * (preco / fechamento - 1.0), 2)
            unidade = "%"
        itens.append({
            "id": id_, "nome": nome, "preco": S.arred(preco, 2),
            "fechamento": fechamento, "variacao": variacao,
            "unidade": unidade,
            "horario": (cotacao["horario"].isoformat()
                        if hasattr(cotacao.get("horario"), "isoformat")
                        else cotacao.get("horario")),
            "fonte": rotulo_fonte,
        })
    return {
        "gerado_em": agora_utc.isoformat(),
        "ref_fechamento": (painel.get("meta") or {}).get("refDate"),
        "em_pregao": em_pregao,
        "itens": itens,
        "nota": "Variação contra o fechamento do snapshot; cotações de "
                "1 minuto via Yahoo Finance, atualizadas pelo robô a "
                "cada 15 minutos.",
    }


def main():
    base = os.environ.get("PAINEL_DADOS_DIR", "web/public/dados")
    caminho_painel = os.path.join(base, "painel.json")
    if not os.path.exists(caminho_painel):
        print("agora: painel.json ausente; nada a fazer")
        return 0
    with open(caminho_painel, encoding="utf-8") as f:
        painel = json.load(f)
    agora = montar_agora(painel)
    destino = os.path.join(base, "agora.json")
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(agora, f, ensure_ascii=False)
    print(f"agora: {len(agora['itens'])} itens -> {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
