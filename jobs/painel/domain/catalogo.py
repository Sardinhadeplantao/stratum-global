# -*- coding: utf-8 -*-
"""Catálogo de séries (equivalente a getcatalog/getseries da produção).

Cada entrada: valor atual, percentil expansivo, variações de 1 e 5
observações (%) e sparkline dos últimos 26 pontos. As páginas de
detalhe leem os JSONs por série exportados junto (semanal completo +
diário de 2 anos).
"""
from . import series as S

CATEGORIAS = [
    ("volatilidade", "Volatilidade", ("vix", "vxn", "rvx", "vxd", "vvix",
                                      "skew", "vixeq", "move", "vrp")),
    ("correlacao", "Correlação", ("cor1m", "cor3m", "cor6m", "cor1y")),
    ("juros", "Juros", ("dgs", "tnx", "fvx", "tyx", "irx", "us10y", "us5y",
                        "us30y", "us3m", "curva", "real10y", "t10yie",
                        "t5yie", "t5yifr", "premio_prazo", "effr", "sofr",
                        "iorb", "dfedtar", "expinf")),
    ("credito", "Crédito", ("hy_oas", "ccc_oas", "ig_oas", "baa10y",
                            "inadimplencia", "sloos", "totll")),
    ("precos", "Preços e índices", ("spx", "ndx", "spy", "rsp", "qqq",
                                    "soxx", "nvda", "dxy", "hyg", "tlt",
                                    "gld", "xl", "cobre", "ouro", "brent",
                                    "wti", "btc", "eth", "dbmf", "kmlm",
                                    "eurusd", "usdjpy", "gbpusd")),
    ("inflacao", "Inflação", ("cpi", "pce", "ppi", "medcpi", "trim_pce")),
    ("macro", "Macro", ("nfci", "gdp", "gdpc1", "indpro", "cfnai", "wei",
                        "dspic", "rrsfs", "pcec", "tcu", "payems", "unrate",
                        "u6", "uempmean", "epop", "jts", "icsa", "ccsa",
                        "sahm", "rsafs", "umcsent", "houst", "permit",
                        "mortgage", "walcl", "tga", "rrp", "reservas",
                        "divida", "juros_fed", "m2", "case_shiller",
                        "recpro", "gdpnow", "cpatax")),
    ("valuation", "Valuation", ("shiller", "ndx_lucro", "ndx_mktcap",
                                "ndx_pe")),
    ("breadth", "Breadth e internos", ("breadth", "mcclellan", "putcall")),
]


def _categoria(chave):
    for _id, nome, prefixos in CATEGORIAS:
        if any(chave.startswith(p) for p in prefixos):
            return nome
    return "Outras"


def _entrada(chave, nome, fonte, freq, serie, ref):
    s = S.ate(serie, ref)
    if not s:
        return None
    return {
        "key": chave, "nome": nome, "categoria": _categoria(chave),
        "fonte": fonte, "freq": freq,
        "data": s[-1][0].isoformat(), "valor": S.arred(s[-1][1], 4),
        "percentil": S.arred(S.percentil_serie(s), 1),
        "var1": S.arred(S.variacao_pct(s, 1), 2),
        "var5": S.arred(S.variacao_pct(s, 5), 2),
        "spark": [S.arred(v, 3) for _, v in s[-26:]],
        "n_obs": len(s), "desde": s[0][0].isoformat(),
    }


def catalogo(series_por_chave, metadados, ref):
    """metadados: {chave: {nome, fonte, frequencia}} das séries nomeadas
    e derivadas. Devolve a lista ordenada por categoria/nome."""
    entradas = []
    for chave, meta in metadados.items():
        entrada = _entrada(chave, meta["nome"], meta["fonte"],
                           meta["frequencia"],
                           series_por_chave.get(chave, []), ref)
        if entrada:
            entradas.append(entrada)
    entradas.sort(key=lambda e: (e["categoria"], e["nome"]))
    return entradas


def serie_detalhe(serie, ref):
    """Payload da página de detalhe: semanal completo + diário 2a."""
    s = S.ate(serie, ref)
    if not s:
        return None
    semanal = {}
    for d, v in s:
        semanal[d.isocalendar()[:2]] = (d, v)
    return {
        "semanal": [[d.isoformat(), S.arred(v, 4)]
                    for _, (d, v) in sorted(semanal.items())],
        "diario_2a": [[d.isoformat(), S.arred(v, 4)] for d, v in s[-504:]],
        "inicio": s[0][0].isoformat(), "fim": s[-1][0].isoformat(),
        "percentil": S.arred(S.percentil_serie(s), 1),
        "n_obs": len(s),
    }
