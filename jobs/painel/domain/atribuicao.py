# -*- coding: utf-8 -*-
"""Atribuição de stress: de onde vem o stress (6 fontes).

Método (PESQUISA-atribuicao-stress-v3.md): cada fonte tem um score 0–100 =
percentil expansivo contra a história cheia da(s) sua(s) série(s), com a
janela declarada. Score da fonte = média dos percentis dos seus inputs.

Veredito:
- líder claro: score ≥ 80 e lidera a segunda por ≥ 5 pontos;
- duas fontes nomeadas: diferença < 5 pontos entre as duas primeiras;
- sistêmico: as três primeiras ≥ 70 E percentil do COR3M > 60;
- sem dominante: maior score < 70;
- tech-led: Tech lidera E percentil do spread VXN−VIX > 90.
"""
from . import series as S


def _evidencia(rotulo, valor_texto, percentil, janela):
    return {
        "rotulo": rotulo,
        "valor": valor_texto,
        "percentil": S.arred(percentil, 1),
        "janela": janela,
    }


def _pct(serie, ref):
    s = S.ate(serie, ref)
    if not s:
        return None, None, None
    return s[-1][1], S.percentil_serie(s), s[0][0].year


def _media(valores):
    vals = [v for v in valores if v is not None]
    return sum(vals) / len(vals) if vals else None


def atribuicao(series_por_id, credito_vol, ref):
    """Monta o bloco atribuicao. credito_vol: dict com percentis já calculados
    das vols realizadas de crédito (hy_oas e hyg) e seus valores."""
    def g(sid):
        return series_por_id.get(sid, [])

    fontes = []

    # Tech
    vxn_v, vxn_p, vxn_ano = _pct(g("vxn"), ref)
    sp_vxn = S.diferenca(g("vxn"), g("vix"))
    sp_v, sp_p, _ = _pct(sp_vxn, ref)
    fontes.append({
        "id": "tech", "nome": "Tech", "score": S.arred(vxn_p, 1),
        "evidencias": [
            _evidencia("VXN (Nasdaq-100)", S.fmt_pt(vxn_v), vxn_p,
                       f"história cheia, desde {vxn_ano}"),
            _evidencia("Spread VXN − VIX (mesma data)", S.fmt_pt(sp_v), sp_p,
                       "história do spread, datas comuns"),
        ],
    })

    # Ações ex-tech
    evs, pcts = [], []
    for sid, rotulo in (("vix", "VIX (S&P 500)"), ("rvx", "RVX (Russell 2000)"),
                        ("vxd", "VXD (Dow Jones)")):
        v, p, ano = _pct(g(sid), ref)
        pcts.append(p)
        evs.append(_evidencia(rotulo, S.fmt_pt(v), p, f"história cheia, desde {ano}"))
    fontes.append({"id": "acoes_ex_tech", "nome": "Ações ex-tech",
                   "score": S.arred(_media(pcts), 1), "evidencias": evs})

    # Bonds
    move_v, move_p, move_ano = _pct(g("move"), ref)
    fontes.append({
        "id": "bonds", "nome": "Bonds / juros", "score": S.arred(move_p, 1),
        "evidencias": [_evidencia("MOVE (vol dos Treasuries)", S.fmt_pt(move_v),
                                  move_p, f"história cheia, desde {move_ano}")],
    })

    # Crédito
    baa_v, baa_p, _ = _pct(g("baa10y"), ref)
    hy_v, hy_p, _ = _pct(g("hy_oas"), ref)
    evs = [
        _evidencia("Spread Baa − 10a (nível)", f"{S.fmt_pt(baa_v)}pp", baa_p,
                   "FRED BAA10Y, desde 1986"),
        _evidencia("HY OAS (nível)", f"{S.fmt_pt(hy_v)}pp", hy_p,
                   credito_vol.get("hy_oas_janela", "janela disponível")),
        _evidencia("Vol realizada 21d do HY OAS (vol do spread)",
                   f"{S.fmt_pt(credito_vol.get('hy_oas_vol_bp'), 0)} bp/ano",
                   credito_vol.get("hy_oas_vol_pct"),
                   credito_vol.get("hy_oas_janela", "janela disponível")),
        _evidencia("Vol realizada 21d do HYG (preço)",
                   f"{S.fmt_pt(credito_vol.get('hyg_vol_pct'), 1)}%/ano",
                   credito_vol.get("hyg_vol_pctil"),
                   credito_vol.get("hyg_janela", "janela disponível")),
    ]
    pcts_cred = [baa_p, hy_p, credito_vol.get("hy_oas_vol_pct"),
                 credito_vol.get("hyg_vol_pctil")]
    score_cred = _media(pcts_cred)
    fontes.append({"id": "credito", "nome": "Crédito",
                   "score": S.arred(score_cred, 1), "evidencias": evs})

    # Pânico / vol-da-vol
    vvix_v, vvix_p, vvix_ano = _pct(g("vvix"), ref)
    raz_v, raz_p, raz_ano = _pct(g("vix_vix3m"), ref)
    fontes.append({
        "id": "panico", "nome": "Pânico / vol-da-vol",
        "score": S.arred(_media([vvix_p, raz_p]), 1),
        "evidencias": [
            _evidencia("VVIX (vol do VIX)", S.fmt_pt(vvix_v), vvix_p,
                       f"história cheia, desde {vvix_ano}"),
            _evidencia("VIX/VIX3M (estrutura)", S.fmt_pt(raz_v), raz_p,
                       f"história cheia, desde {raz_ano}"),
        ],
    })

    # Correlação & cauda
    cor_v, cor_p, cor_ano = _pct(g("cor3m"), ref)
    skew_v, skew_p, skew_ano = _pct(g("skew"), ref)
    fontes.append({
        "id": "correlacao_cauda", "nome": "Correlação & cauda",
        "score": S.arred(_media([cor_p, skew_p]), 1),
        "evidencias": [
            _evidencia("COR3M (correlação implícita)", S.fmt_pt(cor_v), cor_p,
                       f"história cheia, desde {cor_ano}"),
            _evidencia("SKEW (cauda)", S.fmt_pt(skew_v), skew_p,
                       f"história cheia, desde {skew_ano}"),
        ],
    })

    fontes.sort(key=lambda f: (f["score"] is None, -(f["score"] or 0)))
    veredito, sistemico, tech_led = _veredito(fontes, cor_p, sp_p)
    return {
        "data": ref.isoformat(),
        "veredito": veredito,
        "sistemico": sistemico,
        "tech_led": tech_led,
        "fontes": fontes,
    }


def _veredito(fontes, cor3m_pct, spread_vxn_pct):
    validas = [f for f in fontes if f["score"] is not None]
    if not validas:
        return "Atribuição indisponível (séries insuficientes).", False, False
    primeira = validas[0]
    segunda = validas[1] if len(validas) > 1 else None
    terceira = validas[2] if len(validas) > 2 else None
    mais_calma = validas[-1]
    sistemico = bool(
        terceira and terceira["score"] >= 70
        and cor3m_pct is not None and cor3m_pct > 60)
    tech_led = bool(
        primeira["id"] == "tech"
        and spread_vxn_pct is not None and spread_vxn_pct > 90)
    if primeira["score"] < 70:
        texto = (f"Sem fonte dominante de stress: a maior é {primeira['nome']} "
                 f"(score {S.fmt_pt(primeira['score'], 0)}), abaixo de 70.")
    elif sistemico:
        texto = (f"Stress sistêmico: {primeira['nome']}, {segunda['nome']} e "
                 f"{terceira['nome']} acima de 70 com correlação implícita "
                 f"elevada (COR3M no percentil {S.fmt_pt(cor3m_pct, 0)}).")
    elif tech_led:
        texto = (f"Stress liderado por tech — a concentração em tech é "
                 f"confirmada pelo spread VXN−VIX no percentil "
                 f"{S.fmt_pt(spread_vxn_pct, 0)} da sua história; "
                 f"o crédito é a perna mais calma (score "
                 f"{S.fmt_pt(mais_calma['score'], 0)})."
                 if mais_calma["id"] == "credito" else
                 f"Stress liderado por tech — spread VXN−VIX no percentil "
                 f"{S.fmt_pt(spread_vxn_pct, 0)}; a perna mais calma é "
                 f"{mais_calma['nome']} (score {S.fmt_pt(mais_calma['score'], 0)}).")
    elif segunda and (primeira["score"] - segunda["score"]) < 5:
        texto = (f"Stress dividido entre {primeira['nome']} (score "
                 f"{S.fmt_pt(primeira['score'], 0)}) e {segunda['nome']} "
                 f"(score {S.fmt_pt(segunda['score'], 0)}); a perna mais "
                 f"calma é {mais_calma['nome']} (score "
                 f"{S.fmt_pt(mais_calma['score'], 0)}).")
    else:
        texto = (f"Stress liderado por {primeira['nome']} (score "
                 f"{S.fmt_pt(primeira['score'], 0)}); a perna mais calma é "
                 f"{mais_calma['nome']} (score {S.fmt_pt(mais_calma['score'], 0)}).")
    return texto, sistemico, tech_led
