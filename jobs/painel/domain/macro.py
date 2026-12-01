# -*- coding: utf-8 -*-
"""Blocos de juros & macro: prêmio de prazo, breakevens, curva, funding,
inflação (núcleo) e trabalho (básico). Regras puras.
"""
import datetime as dt

from . import series as S


def premio_prazo(serie, ref):
    """Prêmio de prazo Kim-Wright 10a (FRED THREEFYTP10).

    Publicação semanal com observações diárias (lag estrutural ~1 semana,
    datado). var_5s/var_1m em pp contra 5 e ~21 observações atrás.
    """
    s = S.ate(serie, ref)
    if not s:
        return None
    data, valor = s[-1]
    pico_ano = [(d, v) for d, v in s if d.year == data.year]
    pico_data, pico_valor = S.pico(pico_ano) if pico_ano else (data, valor)
    var_1m = S.variacao_abs(s, 21)
    percentil = S.percentil_serie(s)
    direcao = "em queda" if (var_1m or 0) < 0 else "em alta"
    leitura = (
        f"Prêmio de prazo de 10 anos em {S.fmt_pt(valor)}% (observação de "
        f"{data.isoformat()}), {direcao} de {S.fmt_pt(abs(var_1m or 0))}pp em "
        f"~1 mês — prêmio caindo é vento a favor para bonds longos (o mercado "
        f"pede menos compensação para carregar duration). No histórico desde "
        f"{s[0][0].year}, o nível atual está no percentil "
        f"{S.fmt_pt(percentil, 1)}.")
    return {
        "valor": S.arred(valor, 4),
        "data": data.isoformat(),
        "percentil": S.arred(percentil, 1),
        "var_5s_pp": S.arred(S.variacao_abs(s, 5), 3),
        "var_1m_pp": S.arred(var_1m, 2),
        "pico_2026": {"valor": S.arred(pico_valor, 4),
                      "data": pico_data.isoformat()},
        "desde": s[0][0].isoformat(),
        "leitura": leitura,
        "fonte": ("Kim-Wright (FRED THREEFYTP10), publicação semanal — "
                  "modelo do Fed Board (Kim & Wright, 2005)"),
        "serie_2a": [[d.isoformat(), S.arred(v, 4)] for d, v in s[-504:]],
    }


def _resumo(serie, ref, casas=2, leitura=None):
    s = S.ate(serie, ref)
    if not s:
        return {"valor": None, "data": None, "percentil": None}
    data, valor = s[-1]
    saida = {"valor": S.arred(valor, casas), "data": data.isoformat(),
             "percentil": S.arred(S.percentil_serie(s), 1)}
    if leitura:
        saida["leitura"] = leitura
    return saida


def bloco_macro(series_por_id, ref):
    """Bloco macro: breakevens, juro real, NFCI e prêmio de prazo."""
    return {
        "breakeven_10y": _resumo(series_por_id.get("t10yie", []), ref,
                                 leitura="Inflação média precificada para os próximos 10 anos"),
        "breakeven_5y": _resumo(series_por_id.get("t5yie", []), ref),
        "breakeven_5y5y": _resumo(series_por_id.get("t5yifr", []), ref,
                                  leitura="Inflação precificada para 5 anos, daqui a 5 anos"),
        "yield_real_10y": _resumo(series_por_id.get("real10y", []), ref,
                                  leitura="Juro real (TIPS 10Y): onde o aperto monetário morde"),
        "nfci": _resumo(series_por_id.get("nfci", []), ref, casas=3,
                        leitura="Chicago Fed: negativo = condições mais frouxas que a média histórica"),
        "premio_prazo": premio_prazo(series_por_id.get("premio_prazo_10y", []), ref),
    }


def mesclar_yield(fred_serie, yahoo_serie):
    """Yield mesclado: histórico FRED (DGS) com o Yahoo por cima.

    É a construção do painel atual ("Yahoo ^TNX sobre histórico FRED
    DGS10"): onde o Yahoo tem o dia, vale o Yahoo (fecha no dia, com 3
    casas); o FRED cobre o histórico anterior. Uma série só por número,
    com a regra declarada.
    """
    mapa = dict(fred_serie)
    for d, v in yahoo_serie:
        mapa[d] = v
    return sorted(mapa.items())


def curva_juros(series_por_id, ref):
    """Curva de juros do Tesouro (yields mesclados) e spreads."""
    tenores = [("3m", "us3m"), ("2y", "dgs2"), ("5y", "us5y"),
               ("10y", "us10y"), ("30y", "us30y")]
    pontos = []
    for nome, sid in tenores:
        r = _resumo(series_por_id.get(sid, []), ref, casas=3)
        pontos.append({"tenor": nome, "valor": r["valor"], "data": r["data"],
                       "percentil": r["percentil"]})
    def _sp(serie):
        s = S.ate(serie, ref)
        if not s:
            return {"valor": None, "data": None, "var_5s": None, "var_1s": None,
                    "percentil": None}
        return {"valor": S.arred(s[-1][1], 3), "data": s[-1][0].isoformat(),
                "var_5s": S.arred(S.variacao_abs(s, 5), 3),
                "var_1s": S.arred(S.variacao_abs(s, 1), 3),
                "percentil": S.arred(S.percentil_serie(s), 1)}
    return {"pontos": pontos,
            "spread_10y_2y": _sp(series_por_id.get("curva_10y2y", [])),
            "spread_10y_3m": _sp(series_por_id.get("curva_10y3m", []))}


def funding(series_por_id, ref):
    """Taxas de funding: EFFR, SOFR, IORB (FRED)."""
    return {
        "effr": _resumo(series_por_id.get("effr", []), ref),
        "sofr": _resumo(series_por_id.get("sofr", []), ref),
        "iorb": _resumo(series_por_id.get("iorb", []), ref),
    }


def _mes_anterior(data, meses):
    ano = data.year + (data.month - 1 - meses) // 12
    mes = (data.month - 1 - meses) % 12 + 1
    return dt.date(ano, mes, 1)


def inflacao_serie(serie_mensal, ref):
    """yoy/mom/anualizado 3m e 6m de um índice mensal de preços.

    Quando a base de 12 meses atrás não existe na fonte (ex.: CPI de
    out/2025, não publicado pelo BLS no shutdown), o yoy é ESTIMADO por
    interpolação geométrica da base entre os meses vizinhos disponíveis e
    marcado yoy_estimado=true — nunca apresentado como oficial.
    """
    s = S.ate(serie_mensal, ref)
    if len(s) < 13:
        return None
    mapa = dict(s)
    data, atual = s[-1]
    def em(meses):
        return mapa.get(_mes_anterior(data, meses))
    mom = (atual / em(1) - 1) * 100 if em(1) else None
    anual_3m = ((atual / em(3)) ** 4 - 1) * 100 if em(3) else None
    anual_6m = ((atual / em(6)) ** 2 - 1) * 100 if em(6) else None
    base12 = em(12)
    estimado = False
    if base12 is None:
        antes, depois = em(13), em(11)
        if antes and depois:
            base12 = (antes * depois) ** 0.5
            estimado = True
    yoy = (atual / base12 - 1) * 100 if base12 else None
    return {
        "data": data.isoformat(),
        "yoy": S.arred(yoy, 2),
        "yoy_estimado": estimado,
        "mom": S.arred(mom, 2),
        "anual_3m": S.arred(anual_3m, 2),
        "anual_6m": S.arred(anual_6m, 2),
    }


def ultimo_yoy_oficial(serie_mensal, ref):
    """Último yoy calculável sem estimativa (base de 12m presente)."""
    s = S.ate(serie_mensal, ref)
    mapa = dict(s)
    for data, valor in reversed(s):
        base = mapa.get(_mes_anterior(data, 12))
        if base:
            return {"data": data.isoformat(),
                    "yoy": S.arred((valor / base - 1) * 100, 2)}
    return None


def bloco_inflacao(series_por_id, ref):
    cpi = series_por_id.get("cpi", [])
    return {
        "cpi": inflacao_serie(cpi, ref),
        "cpi_nucleo": inflacao_serie(series_por_id.get("cpi_core", []), ref),
        "ppi": inflacao_serie(series_por_id.get("ppi", []), ref),
        "pce": inflacao_serie(series_por_id.get("pce", []), ref),
        "pce_nucleo": inflacao_serie(series_por_id.get("pce_core", []), ref),
        "ultimo_yoy_oficial": ultimo_yoy_oficial(cpi, ref),
    }


def trabalho(series_por_id, ref):
    """Trabalho básico: claims semanais, desemprego, payroll, Sahm."""
    payems = S.ate(series_por_id.get("payems", []), ref)
    payrolls = {"valor_mil": None, "var_mes_mil": None,
                "var_12m_mil": None, "data": None}
    if payems:
        payrolls["valor_mil"] = S.arred(payems[-1][1], 0)
        payrolls["data"] = payems[-1][0].isoformat()
        if len(payems) >= 2:
            payrolls["var_mes_mil"] = S.arred(payems[-1][1] - payems[-2][1], 0)
        if len(payems) >= 13:
            payrolls["var_12m_mil"] = S.arred(payems[-1][1] - payems[-13][1], 0)
    return {
        "claims_iniciais": _resumo(series_por_id.get("icsa", []), ref, casas=0),
        "claims_continuados": _resumo(series_por_id.get("ccsa", []), ref, casas=0),
        "desemprego": _resumo(series_por_id.get("unrate", []), ref, casas=1),
        "u6": _resumo(series_por_id.get("u6rate", []), ref, casas=1),
        "payrolls": payrolls,
        "sahm": _resumo(series_por_id.get("sahm", []), ref, casas=2),
    }
