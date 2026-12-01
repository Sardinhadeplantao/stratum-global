# -*- coding: utf-8 -*-
"""Bloco Stress & Vol: família de volatilidade, spreads, curva, VRP e FX vol.

Regras puras sobre séries (data, valor). Percentis sempre expansivos contra a
história cheia da própria série (janela declarada em cada saída).
"""
import math

from . import series as S

# Membros da família exibida no painel (id, nome, índice subjacente, detalhe).
FAMILIA = [
    ("vix", "VIX", "S&P 500"),
    ("vxn", "VXN", "Nasdaq-100"),
    ("rvx", "RVX", "Russell 2000"),
    ("vxd", "VXD", "Dow Jones"),
    ("vvix", "VVIX", "vol do VIX"),
    ("move", "MOVE", "Treasuries"),
    ("skew", "SKEW", "cauda do S&P 500"),
    ("cor3m", "COR3M", "correlação implícita"),
    ("vixeq", "VIXEQ", "ações do S&P 500"),
]

# Índices de dispersão entre índices de ações (VIXEQ fica fora: é média de
# ações individuais, não índice — mesma escolha da produção).
DISPERSAO_IDS = ["vix", "vxn", "rvx", "vxd"]

TENORS_CURVA = [("1d", 1, "vix1d"), ("9d", 9, "vix9d"), ("1m", 30, "vix"),
                ("3m", 90, "vix3m"), ("6m", 180, "vix6m"), ("1a", 365, "vix1y")]


def resumo_indice(serie, ref):
    """{valor, data, percentil} do último valor até ref."""
    s = S.ate(serie, ref)
    if not s:
        return {"valor": None, "data": None, "percentil": None}
    data, valor = s[-1]
    return {
        "valor": S.arred(valor, 2),
        "data": data.isoformat(),
        "percentil": S.arred(S.percentil_serie(s), 1),
    }


def familia(series_por_id, ref):
    """Lista da família com variação 1d/5d e percentil (formato da produção)."""
    saida = []
    for sid, nome, indice in FAMILIA:
        serie = S.ate(series_por_id.get(sid, []), ref)
        if not serie:
            continue
        data, valor = serie[-1]
        saida.append({
            "id": sid,
            "nome": nome,
            "indice": indice,
            "detalhe": sid,
            "valor": S.arred(valor, 2),
            "data": data.isoformat(),
            "var_1d_pct": S.arred(S.variacao_pct(serie, 1), 2),
            "var_5d_pct": S.arred(S.variacao_pct(serie, 5), 2),
            "percentil": S.arred(S.percentil_serie(serie), 1),
            "desde": str(serie[0][0].year),
        })
    return saida


def spread_resumo(serie_spread, ref):
    """{valor, data, percentil} de um spread calculado nas datas comuns."""
    s = S.ate(serie_spread, ref)
    if not s:
        return {"valor": None, "data": None, "percentil": None}
    data, valor = s[-1]
    return {
        "valor": S.arred(valor, 2),
        "data": data.isoformat(),
        "percentil": S.arred(S.percentil_serie(s), 1),
    }


def spreads(series_por_id, ref):
    """Spreads da família contra o VIX (datas comuns, percentil do spread)."""
    vix = series_por_id.get("vix", [])
    detalhe = {}
    simples = {}
    for sid in ("vxn", "rvx", "vxd", "vixeq"):
        sp = S.diferenca(series_por_id.get(sid, []), vix)
        r = spread_resumo(sp, ref)
        detalhe[f"{sid}_menos_vix"] = r
        simples[f"{sid}_menos_vix"] = r["valor"]
    return simples, detalhe


def dispersao(familia_lista):
    """Amplitude (máx−mín) dos percentis dos índices de ações da família."""
    pcts = [f["percentil"] for f in familia_lista
            if f["id"] in DISPERSAO_IDS and f["percentil"] is not None]
    if len(pcts) < 2:
        return {"amplitude_pp": None, "leitura": "Dispersão indisponível (família incompleta)."}
    amplitude = max(pcts) - min(pcts)
    if amplitude <= 20:
        leitura = ("Dispersão baixa: o stress (ou a calma) atinge a família "
                   "toda de forma homogênea entre os índices.")
    elif amplitude <= 40:
        leitura = ("Dispersão intermediária: o stress atinge a família toda, "
                   "mas com intensidade desigual entre os índices.")
    else:
        leitura = ("Dispersão alta: o stress está concentrado em parte da "
                   "família — olhe qual índice lidera.")
    return {"amplitude_pp": S.arred(amplitude, 1), "leitura": leitura}


def curva_vol(series_por_id, ref):
    """Curva de volatilidade do S&P 500 (1d → 1a) e sua forma."""
    pontos = []
    for tenor, dias, sid in TENORS_CURVA:
        r = resumo_indice(series_por_id.get(sid, []), ref)
        pontos.append({"tenor": tenor, "dias": dias, "valor": r["valor"]})
    valores = [p["valor"] for p in pontos if p["valor"] is not None]
    if len(valores) >= 2:
        difs = [b - a for a, b in zip(valores, valores[1:])]
        if all(d >= 0 for d in difs):
            forma = "contango"
            leitura = ("Contango limpo: a curva sobe com o prazo — o mercado "
                       "não precifica stress imediato maior que o de longo prazo.")
        elif all(d <= 0 for d in difs):
            forma = "backwardation"
            leitura = ("Backwardation completa: a ponta curta está acima da "
                       "longa — stress imediato precificado acima do estrutural.")
        else:
            forma = "mista"
            leitura = ("Curva mista: nem contango limpo nem backwardation "
                       "completa — o stress está em parte da curva; olhe onde ela inverte.")
    else:
        forma = None
        leitura = "Curva indisponível (pontos insuficientes)."
    # front (9d) − 1a, com percentil na história das datas comuns
    sp_front = S.diferenca(series_por_id.get("vix9d", []), series_por_id.get("vix1y", []))
    r_front = spread_resumo(sp_front, ref)
    sp_3m = S.diferenca(series_por_id.get("vix", []), series_por_id.get("vix3m", []))
    r_3m = spread_resumo(sp_3m, ref)
    return {
        "pontos": pontos,
        "front_menos_1y": r_front["valor"],
        "front_1y_percentil": r_front["percentil"],
        "front_1y_desde": sp_front[0][0].isoformat() if sp_front else None,
        "vix_menos_vix3m": r_3m["valor"],
        "forma": forma,
        "data": ref.isoformat(),
        "leitura": leitura,
    }


def vrp(spx, vix, ref):
    """Volatility Risk Premium: VRP = VIX − RV21(SPX), com z e percentil.

    RV21/RV10: desvio amostral dos log-retornos diários do SPX × √252.
    z e percentil sobre o histórico diário do VRP (datas comuns SPX×VIX).
    Exposição vol-target = min(100%, 10/RV21) — regra de dimensionamento de
    fundos vol-control com alvo de 10% ao ano.
    """
    spx_r = S.ate(spx, ref)
    vix_r = S.ate(vix, ref)
    rv21 = S.vol_realizada(spx_r, 21)
    rv10 = S.vol_realizada(spx_r, 10)
    if not rv21 or not vix_r:
        return None
    vrp_serie = S.diferenca(vix_r, rv21)
    if not vrp_serie:
        return None
    data_vrp, vrp_atual = vrp_serie[-1]
    historico = [v for _, v in vrp_serie]
    media = sum(historico) / len(historico)
    dp = S.desvio_populacional(historico)
    z = (vrp_atual - media) / dp if dp else None
    rv21_atual = rv21[-1][1]
    rv10_atual = rv10[-1][1] if rv10 else None
    rv21_5s = rv21[-6][1] if len(rv21) > 5 else None
    exposicao = min(100.0, 1000.0 / rv21_atual) if rv21_atual else None
    percentil = S.percentil_expansivo(historico)
    if z is not None and z <= -2:
        leitura = ("Prêmio de risco de volatilidade travado: a vol realizada "
                   "está muito acima da implícita — fundos vol-control ficam "
                   "desalavancados e a queda da vol, quando vier, tende a ser "
                   "rápida (reversão do prêmio).")
    elif vrp_atual is not None and vrp_atual < 0:
        leitura = ("VRP negativo: a vol realizada supera a implícita — o "
                   "mercado cobra menos pela proteção do que a oscilação "
                   "recente justifica.")
    else:
        leitura = ("VRP positivo: a vol implícita está acima da realizada — "
                   "há prêmio sendo pago por proteção.")
    return {
        "vix": S.arred(vix_r[-1][1], 2),
        "rv21": S.arred(rv21_atual, 2),
        "rv10": S.arred(rv10_atual, 2),
        "vrp": S.arred(vrp_atual, 2),
        "vrp_z": S.arred(z, 2),
        "vrp_percentil": S.arred(percentil, 1),
        "exposicao_vol_target_pct": S.arred(exposicao, 1),
        "rv21_ha_5s": S.arred(rv21_5s, 2),
        "data": data_vrp.isoformat(),
        "desde": vrp_serie[0][0].isoformat(),
        "leitura": leitura,
        "metodo": ("RV21/RV10 = desvio-padrão amostral dos log-retornos "
                   "diários do SPX (Yahoo ^GSPC) × √252; VRP = VIX − RV21 na "
                   "mesma data; z e percentil sobre o histórico longo do "
                   "VRP; exposição vol-target = min(100%, 10/RV21), alvo de "
                   "10% de vol."),
        "serie_2a": [[d.isoformat(), S.arred(v, 2)] for d, v in vrp_serie[-504:]],
    }


def fx_vol(series_fx, ref):
    """Vol realizada de câmbio (21 sessões) por par e composto (média simples).

    Rotulada como REALIZADA: não é vol implícita (os índices implícitos de
    câmbio são pagos). Desvio populacional (método da produção);
    percentis e mediana sobre a série de 2 anos.
    """
    pares = {}
    compostos = {}
    for nome, serie in series_fx.items():
        vol = S.vol_realizada(S.ate(serie, ref), 21, amostral=False)
        if not vol:
            continue
        data, valor = vol[-1]
        janela_2a = vol[-504:]
        pares[nome] = {
            "valor_pct": S.arred(valor, 2),
            "data": data.isoformat(),
            "percentil": S.arred(S.percentil_serie(janela_2a), 1),
        }
        for d, v in vol:
            compostos.setdefault(d, []).append(v)
    serie_composta = sorted(
        (d, sum(vs) / len(vs)) for d, vs in compostos.items()
        if len(vs) == len(series_fx))
    if not serie_composta:
        return None, pares
    data, valor = serie_composta[-1]
    janela_2a = serie_composta[-504:]
    composto = {
        "valor_pct": S.arred(valor, 2),
        "data": data.isoformat(),
        "percentil": S.arred(S.percentil_serie(janela_2a), 1),
        "mediana_pct": S.arred(S.mediana([v for _, v in janela_2a]), 2),
    }
    return composto, pares
