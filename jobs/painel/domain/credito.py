# -*- coding: utf-8 -*-
"""Bloco de crédito: OAS (IG/HY/CCC), spread HY−IG e vol realizada.

Janelas: a produção usa 2020–2026 (Equibles) para HY/IG e 2023–2026 para
CCC. O FRED público limita as séries ICE a 3 anos; a janela exibida é
sempre a janela real dos dados coletados (declarada em cada saída) — a
divergência de janela contra a produção está registrada no relatório da
Fase 1 e some à medida que o banco acumula histórico.
"""
from . import series as S


def _resumo_oas(serie, ref):
    s = S.ate(serie, ref)
    if not s:
        return {"valor": None, "data": None, "percentil": None,
                "janela": None, "mediana": None, "pico": None, "pico_data": None}
    data, valor = s[-1]
    pico_data, pico_valor = S.pico(s)
    return {
        "valor": S.arred(valor, 2),
        "data": data.isoformat(),
        "percentil": S.arred(S.percentil_serie(s), 1),
        "janela": f"{s[0][0].year}–{s[-1][0].year}",
        "mediana": S.arred(S.mediana([v for _, v in s]), 2),
        "pico": S.arred(pico_valor, 2),
        "pico_data": pico_data.isoformat(),
    }


def bloco_credito(series_por_id, ref):
    ig = _resumo_oas(series_por_id.get("ig_oas", []), ref)
    hy = _resumo_oas(series_por_id.get("hy_oas", []), ref)
    ccc = _resumo_oas(series_por_id.get("ccc_oas", []), ref)
    spread_serie = S.diferenca(series_por_id.get("hy_oas", []),
                               series_por_id.get("ig_oas", []))
    spread = _resumo_oas(spread_serie, ref)
    if spread_serie:
        spread["desde"] = spread_serie[0][0].isoformat()

    hy_s = S.ate(series_por_id.get("hy_oas", []), ref)
    ig_s = S.ate(series_por_id.get("ig_oas", []), ref)
    hy_var = S.variacao_abs(hy_s, 5)
    ig_var = S.variacao_abs(ig_s, 5)
    razao = None
    if hy_var is not None and ig_var is not None and abs(ig_var) >= 0.02:
        razao = S.arred(hy_var / ig_var, 1)
    hy_ig_5s = {
        "hy_var_bp": S.arred(hy_var * 100, 0) if hy_var is not None else None,
        "ig_var_bp": S.arred(ig_var * 100, 0) if ig_var is not None else None,
        "razao": razao,
        "data": hy["data"],
    }

    # Vol realizada: HY OAS (variações do spread, bp/ano) e HYG (preço, %/ano)
    vol_hy = S.vol_realizada_diferencas(hy_s, 21)
    vol_hy_bp = [(d, v * 100) for d, v in vol_hy]
    hyg_s = S.ate(series_por_id.get("hyg", []), ref)
    vol_hyg = S.vol_realizada(hyg_s, 21, amostral=False)
    vol_realizada = {
        "rotulo": ("Vol realizada de 21 pregões — proxy calculado das séries "
                   "que o painel já coleta. Não existe índice público de vol "
                   "implícita de crédito como o MOVE é para os Treasuries "
                   "(vol de CDX e de opções de HYG/LQD é dado pago)."),
        "hy_oas": {
            "valor_bp": S.arred(vol_hy_bp[-1][1], 0) if vol_hy_bp else None,
            "data": vol_hy_bp[-1][0].isoformat() if vol_hy_bp else None,
            "percentil": S.arred(S.percentil_serie(vol_hy_bp), 1) if vol_hy_bp else None,
            "mediana_bp": S.arred(S.mediana([v for _, v in vol_hy_bp]), 0) if vol_hy_bp else None,
            "janela": (f"{vol_hy_bp[0][0].year}–{vol_hy_bp[-1][0].year}"
                       if vol_hy_bp else None),
        },
        "hyg": {
            "valor_pct": S.arred(vol_hyg[-1][1], 1) if vol_hyg else None,
            "data": vol_hyg[-1][0].isoformat() if vol_hyg else None,
            "percentil": S.arred(S.percentil_serie(vol_hyg), 1) if vol_hyg else None,
            "mediana_pct": S.arred(S.mediana([v for _, v in vol_hyg]), 1) if vol_hyg else None,
            "janela": (f"{vol_hyg[0][0].year}–{vol_hyg[-1][0].year}"
                       if vol_hyg else None),
        },
    }

    leitura = _leitura(hy, ccc, spread)
    return {
        "ig_oas": ig, "hy_oas": hy, "ccc_oas": ccc,
        "spread_hy_ig": spread, "hy_ig_5s": hy_ig_5s,
        "vol_realizada": vol_realizada, "leitura": leitura,
    }


def _leitura(hy, ccc, spread):
    if hy["valor"] is None:
        return "Crédito indisponível (séries OAS sem dado)."
    partes = []
    partes.append(
        f"Na janela {hy['janela']}, o HY a {S.fmt_pt(hy['valor'])}pp está no "
        f"percentil {S.fmt_pt(hy['percentil'], 0)} — mediana de "
        f"{S.fmt_pt(hy['mediana'])}pp, pico de {S.fmt_pt(hy['pico'])}pp "
        f"({hy['pico_data'][:7].replace('-', '/')}).")
    if ccc["percentil"] is not None and ccc["percentil"] >= 99:
        partes.append(
            f"A exceção é o CCC: {S.fmt_pt(ccc['valor'])}pp é o ponto mais "
            f"alto da janela {ccc['janela']} (percentil "
            f"{S.fmt_pt(ccc['percentil'], 0)}) — o segmento mais fraco do "
            f"crédito está genuinamente estressado.")
    if spread["percentil"] is not None and spread["percentil"] >= 60:
        partes.append(
            "HY−IG em zona de atenção: o crédito de pior qualidade já paga "
            "um prêmio relevante sobre o IG.")
    elif spread["percentil"] is not None:
        partes.append(
            f"HY−IG em {S.fmt_pt(spread['valor'])}pp (percentil "
            f"{S.fmt_pt(spread['percentil'], 0)} da janela) — sem prêmio "
            f"anormal do crédito fraco sobre o IG.")
    return " ".join(partes)


def percentis_atribuicao(bloco, hy_janela):
    """Percentis que a atribuição de stress consome do bloco de crédito."""
    vol = bloco["vol_realizada"]
    return {
        "hy_oas_vol_bp": vol["hy_oas"]["valor_bp"],
        "hy_oas_vol_pct": vol["hy_oas"]["percentil"],
        "hy_oas_janela": hy_janela,
        "hyg_vol_pct": vol["hyg"]["valor_pct"],
        "hyg_vol_pctil": vol["hyg"]["percentil"],
        "hyg_janela": vol["hyg"]["janela"],
    }
