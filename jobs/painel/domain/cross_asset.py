# -*- coding: utf-8 -*-
"""Cross-asset, contexto e correlações realizadas.

Momentum 12−1 conferido contra a produção (01/12/2026): retorno de
P[−21] contra P[−252] nas sessões do próprio ativo (8 de 9 ativos
idênticos; Brent via BZ=F difere 0,4pp — a produção usa outra série de
Brent; divergência declarada no relatório).
"""
import math

from . import series as S

MOMENTUM_ATIVOS = [
    ("spx", "S&P 500"), ("tlt", "TLT (bonds 20a+)"), ("ouro", "Ouro"),
    ("dxy", "Dólar (DXY)"), ("brent", "Petróleo (Brent)"),
    ("btc", "Bitcoin"), ("eth", "Ethereum"), ("dbmf", "DBMF (CTA)"),
    ("kmlm", "KMLM (CTA)"),
]

CONTEXTO = [
    ("us10y", "us10y"), ("hy_oas", "hy_oas"), ("ccc_oas", "ccc_oas"),
    ("baa10y", "baa10y"), ("brent", "brent"), ("wti", "wti"),
    ("gold", "ouro"), ("btc", "btc"), ("eth", "eth"), ("spx", "spx"),
    ("vix", "vix"), ("dxy", "dxy"), ("qqq", "qqq"), ("soxx", "soxx"),
    ("nvda", "nvda"),
]


def _momentum_12_1(serie):
    if len(serie) <= 252:
        return None
    return (serie[-22][1] / serie[-253][1] - 1.0) * 100.0


def bloco_cross_asset(series_por_chave, ref):
    cobre = S.ate(series_por_chave.get("cobre", []), ref)
    ouro = S.ate(series_por_chave.get("ouro", []), ref)
    if not cobre or not ouro:
        return None
    razao = S.razao(ouro, cobre)
    momentum = []
    for chave, nome in MOMENTUM_ATIVOS:
        s = S.ate(series_por_chave.get(chave, []), ref)
        m = _momentum_12_1(s)
        momentum.append({"ativo": nome, "retorno_12_1m_pct": S.arred(m, 1)})
    positivos = sum(1 for m in momentum
                    if (m["retorno_12_1m_pct"] or 0) > 0)
    leitura = (
        f"Trend following comprado em {positivos} de {len(momentum)} classes: "
        "momentum 12−1 positivo é a posição que os CTAs tendem a carregar — "
        "quando vira junto, a virada se amplifica.")
    return {
        "cobre": {"valor": S.arred(cobre[-1][1], 3),
                  "data": cobre[-1][0].isoformat(),
                  "var_5s_pct": S.arred(S.variacao_pct(cobre, 5), 2)},
        "ouro": {"valor": S.arred(ouro[-1][1], 1),
                 "data": ouro[-1][0].isoformat()},
        "razao_ouro_cobre": {
            "valor": S.arred(razao[-1][1], 0) if razao else None,
            "percentil": S.arred(S.percentil_serie(razao), 1),
            "data": razao[-1][0].isoformat() if razao else None},
        "momentum": momentum,
        "leitura": leitura,
    }


def bloco_contexto(series_por_chave, ref):
    """Cartões de contexto: valor, data e percentil (só onde a produção
    mostra percentil — us10y; nos demais, percentil null como lá)."""
    saida = {}
    for rotulo, chave in CONTEXTO:
        s = S.ate(series_por_chave.get(chave, []), ref)
        if not s:
            saida[rotulo] = {"valor": None, "data": None, "percentil": None}
            continue
        casas = 3 if rotulo in ("us10y", "hy_oas", "ccc_oas", "baa10y") else 2
        if rotulo == "spx":
            casas = 2
        percentil = None
        if rotulo == "us10y":
            longo = S.ate(series_por_chave.get("dgs10_longo", []), ref)
            percentil = S.arred(S.percentil_serie(longo or s), 1)
        saida[rotulo] = {"valor": S.arred(s[-1][1], casas),
                         "data": s[-1][0].isoformat(),
                         "percentil": percentil}
    return saida


def _correlacao_60d(serie_a, serie_b, ref, janela=60):
    a = dict(S.ate(serie_a, ref))
    b = dict(S.ate(serie_b, ref))
    datas = sorted(set(a) & set(b))
    if len(datas) <= janela:
        return None
    ra, rb = [], []
    for i in range(len(datas) - janela, len(datas)):
        d0, d1 = datas[i - 1], datas[i]
        ra.append(math.log(a[d1] / a[d0]))
        rb.append(math.log(b[d1] / b[d0]))
    ma = sum(ra) / len(ra)
    mb = sum(rb) / len(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra)
                    * sum((y - mb) ** 2 for y in rb))
    return S.arred(num / den, 2) if den else None


def bloco_correlacao(series_por_chave, ref):
    """Estrutura a termo da correlação implícita (CBOE) + realizadas 60d."""
    def resumo(chave):
        s = S.ate(series_por_chave.get(chave, []), ref)
        if not s:
            return {"valor": None, "percentil": None}
        return {"valor": S.arred(s[-1][1], 2),
                "percentil": S.arred(S.percentil_serie(s), 1)}
    spx = series_por_chave.get("spx", [])
    realizadas = {
        "spx_tlt": _correlacao_60d(spx, series_por_chave.get("tlt", []), ref),
        "spx_dxy": _correlacao_60d(spx, series_por_chave.get("dxy", []), ref),
        "spx_gold": _correlacao_60d(spx, series_por_chave.get("ouro", []), ref),
        "spx_btc": _correlacao_60d(spx, series_por_chave.get("btc", []), ref),
    }
    tlt = realizadas["spx_tlt"]
    if tlt is not None and tlt < 0:
        realizadas["leitura"] = "SPX vs TLT negativo = hedge 60/40 ainda funciona"
    elif tlt is not None:
        realizadas["leitura"] = ("SPX vs TLT positivo = bonds não estão "
                                 "protegendo a carteira de ações")
    return {
        "cor1m": resumo("cor1m"), "cor3m": resumo("cor3m"),
        "cor6m": resumo("cor6m"), "cor1y": resumo("cor1y"),
        "leitura": "Estrutura a termo da correlação implícita por tenor (CBOE, desde 2006)",
        "realizadas": realizadas,
    }
