# -*- coding: utf-8 -*-
"""Termômetros de stress v1, v2 e v3 — média de percentis em grade comum.

Método (documentado em TERMOMETRO-v2.md e PESQUISA-termometro-v3):
- Cada componente entra pelo seu percentil expansivo calculado sobre a
  GRADE COMUM: apenas as datas em que todos os componentes têm observação.
  Isso evita comparar percentis de janelas diferentes.
- O valor atual de cada componente é a sua observação mais recente até a
  data de referência (o Baa, por exemplo, publica com D+1).
- v1: VIX, VVIX, MOVE, COR3M, VIX/VIX3M.
- v2: v1 + SKEW + spread Baa 10a (BAA10Y).
- v3: sete sub-scores (vol de ações = média de VIX/VXN/RVX/VXD; vol-da-vol
  = VVIX; vol de bonds = MOVE; correlação = COR3M; cauda = SKEW; crédito =
  BAA10Y; estrutura = VIX/VIX3M), grade comum desde 2009 (início de RVX/VXD).
"""
from . import series as S

COMPONENTES_V1 = ["vix", "vvix", "move", "cor3m", "vix_vix3m"]
COMPONENTES_V2 = COMPONENTES_V1 + ["skew", "baa10y"]


def _percentis_grade(series_por_id, ids, ref):
    """Percentil de cada componente na janela comum dos ids dados.

    Janela comum: começa na data mais recente entre os inícios dos
    componentes (o gargalo); cada componente usa as próprias datas dentro
    da janela. É a definição que reproduz os termômetros de produção
    (v1 60,8 / v2 57,4 em 30/11/2026).
    """
    series = []
    for sid in ids:
        s = S.ate(series_por_id.get(sid, []), ref)
        if not s:
            return None, None
        series.append(s)
    inicio = max(s[0][0] for s in series)
    pcts = {}
    for sid, s in zip(ids, series):
        valores = [v for d, v in s if d >= inicio]
        if len(valores) < S.MIN_OBS_PERCENTIL:
            return None, None
        pcts[sid] = S.percentil_expansivo(valores, s[-1][1])
    return pcts, inicio


def termometro_v1_v2(series_por_id, ref):
    """Devolve (v1, v2, detalhe) — detalhe no formato termometro_v2_detalhe."""
    pcts, inicio = _percentis_grade(series_por_id, COMPONENTES_V2, ref)
    if pcts is None:
        return None, None, None
    v1 = sum(pcts[c] for c in COMPONENTES_V1) / len(COMPONENTES_V1)
    v2 = sum(pcts[c] for c in COMPONENTES_V2) / len(COMPONENTES_V2)
    detalhe = {
        "componentes": {c: S.arred(pcts[c], 1) for c in COMPONENTES_V2},
        "divergencia": S.arred(v1 - v2, 1),
        "janela_desde": inicio.isoformat(),
    }
    return S.arred(v1, 1), S.arred(v2, 1), detalhe


def termometro_v3(series_por_id, ref):
    """Termômetro v3: média de sete sub-scores na janela comum 2009+."""
    ids = ["vix", "vxn", "rvx", "vxd", "vvix", "move", "cor3m", "skew",
           "baa10y", "vix_vix3m"]
    pcts, inicio = _percentis_grade(series_por_id, ids, ref)
    if pcts is None:
        return None
    vol_acoes = sum(pcts[c] for c in ("vix", "vxn", "rvx", "vxd")) / 4.0
    subscores = {
        "vol_acoes": vol_acoes,
        "vol_vol": pcts["vvix"],
        "vol_bonds": pcts["move"],
        "correlacao": pcts["cor3m"],
        "cauda": pcts["skew"],
        "credito": pcts["baa10y"],
        "estrutura": pcts["vix_vix3m"],
    }
    valor = sum(subscores.values()) / len(subscores)
    return {
        "valor": S.arred(valor, 1),
        "subscores": {k: S.arred(v, 1) for k, v in subscores.items()},
        "gap_vol_credito": S.arred(vol_acoes - pcts["baa10y"], 1),
        "data": ref.isoformat(),
        "janela_desde": inicio.isoformat(),
    }
