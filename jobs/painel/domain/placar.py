# -*- coding: utf-8 -*-
"""Placar de risco diário: 12 indicadores classificados Piora/Melhora/Neutro.

Regras de classificação recuperadas dos textos de leitura do painel atual
+ dois snapshots de produção (229, refDate 26/11/2026, e 274, refDate
30/11/2026). As regras de contagem são documentadas em
PAINEL-risco-diario.md: ≥8 Piora = "Convergência de Piora (Risco Alto)";
5–7 = "Deterioração (Risco Moderado)"; ≤4 = "Estável / Melhora (Risco
Baixo)". A auditoria de 27/11 registra que a regra muda por indicador
(nível para o VIX, variação para VVIX/DXY) — aqui ela fica explícita:

- VIX: nível — Piora se > 25 ("acima de 25 = atenção"); senão Neutro
  (26,80 em 26/11 é Piora mesmo caindo; Melhora nunca observada).
- VVIX: variação de 5 sessões com banda de 2% (−2,53% em 26/11 é
  Melhora; banda inferida desse único ponto discriminante).
- MOVE: Piora se nível > 100 ou var5s > +20%; Melhora se var5s < −20%
  com nível ≤ 100; senão Neutro (−11,23% em 30/11 é Neutro).
- DXY: sinal da var5s com banda de 0,1% (−0,18% em 26/11 é Melhora).
- Put/Call: Piora se > 1,0; senão Neutro.
- COR3M: Piora se nível > 25; senão Neutro.
- VIX/VIX3M: Piora se ≥ 1,0 (backwardation); senão Melhora.
- Curva 10Y−2Y: sinal da var5s (achatando = Piora), banda de 0,01pp.
- Rotações VXN−VIX e RVX−VIX: banda simétrica de 2,0 na var5s
  (VXN−VIX +1,68 em 26/11 é Neutro; RVX−VIX −2,71 é Melhora).
- SPX trend: binário contra a MM200 (abaixo = Piora; acima = Melhora).
- HYG/TLT: sinal da var5s da razão (subindo = apetite/Melhora).
"""
from . import series as S


def _ind(sid, nome, valor, data, var5s_pct, var5s, var1s_pct, var1s,
         percentil, status, leitura):
    return {
        "id": sid, "nome": nome, "valor": valor,
        "data": data.isoformat() if data else None,
        "var_5s_pct": S.arred(var5s_pct, 2), "var_5s": S.arred(var5s, 3),
        "var_1s_pct": S.arred(var1s_pct, 2), "var_1s": S.arred(var1s, 3),
        "percentil": S.arred(percentil, 1),
        "status": status, "leitura": leitura,
    }


def _base(serie, ref):
    s = S.ate(serie, ref)
    if not s:
        return None
    return {
        "valor": s[-1][1], "data": s[-1][0],
        "var5s_pct": S.variacao_pct(s, 5), "var5s": S.variacao_abs(s, 5),
        "var1s_pct": S.variacao_pct(s, 1), "var1s": S.variacao_abs(s, 1),
        "percentil": S.percentil_serie(s), "serie": s,
    }


def placar(series_por_id, ref):
    def g(sid):
        return series_por_id.get(sid, [])

    inds = []

    b = _base(g("vix"), ref)
    if b:
        status = "Piora" if b["valor"] > 25 else "Neutro"
        inds.append(_ind("vix", "VIX", S.arred(b["valor"], 2), b["data"],
                         b["var5s_pct"], None, b["var1s_pct"], None,
                         b["percentil"], status,
                         "Acima de 25 = atenção; acima de 35 = capitulação"))

    b = _base(g("vvix"), ref)
    if b:
        v5 = b["var5s_pct"]
        status = ("Piora" if v5 is not None and v5 > 2 else
                  "Melhora" if v5 is not None and v5 < -2 else "Neutro")
        inds.append(_ind("vvix", "VVIX (vol do VIX)", S.arred(b["valor"], 2),
                         b["data"], b["var5s_pct"], None, b["var1s_pct"], None,
                         b["percentil"], status,
                         "Subindo forte em 5 sessões = pânico se alimentando"))

    b = _base(g("move"), ref)
    if b:
        v5 = b["var5s_pct"]
        if b["valor"] > 100 or (v5 is not None and v5 > 20):
            status = "Piora"
        elif v5 is not None and v5 < -20:
            status = "Melhora"
        else:
            status = "Neutro"
        inds.append(_ind("move", "MOVE (vol de bonds)", S.arred(b["valor"], 2),
                         b["data"], b["var5s_pct"], None, b["var1s_pct"], None,
                         b["percentil"], status,
                         "Acima de 100 = stress na renda fixa"))

    b = _base(g("dxy"), ref)
    if b:
        v5 = b["var5s_pct"]
        status = ("Piora" if v5 is not None and v5 > 0.1 else
                  "Melhora" if v5 is not None and v5 < -0.1 else "Neutro")
        inds.append(_ind("dxy", "DXY (dólar)", S.arred(b["valor"], 2), b["data"],
                         b["var5s_pct"], None, b["var1s_pct"], None,
                         b["percentil"], status,
                         "Dólar subindo forte em 5 sessões = aperto de liquidez global"))

    b = _base(g("put_call"), ref)
    if b:
        status = "Piora" if b["valor"] > 1.0 else "Neutro"
        inds.append(_ind("put_call", "Put/Call ratio", S.arred(b["valor"], 2),
                         b["data"], None, None, None, None, None, status,
                         "Total da CBOE (automático, D+1) — acima de 1,0 = hedging de pânico"))
    else:
        inds.append(_ind("put_call", "Put/Call ratio", None, None,
                         None, None, None, None, None, "Neutro",
                         "Total da CBOE — fonte indisponível nesta coleta (n/d)"))

    b = _base(g("cor3m"), ref)
    if b:
        status = "Piora" if b["valor"] > 25 else "Neutro"
        inds.append(_ind("cor3m", "COR3M (correlação)", S.arred(b["valor"], 2),
                         b["data"], b["var5s_pct"], None, b["var1s_pct"], None,
                         b["percentil"], status,
                         "Acima de 25 = sell-everything (tudo caindo junto). Histórico completo via CBOE, desde 2006"))

    b = _base(g("vix_vix3m"), ref)
    if b:
        status = "Piora" if b["valor"] >= 1.0 else "Melhora"
        inds.append(_ind("vix_vix3m", "VIX/VIX3M", S.arred(b["valor"], 4),
                         b["data"], None, None, None, b["var1s"],
                         b["percentil"], status,
                         "Acima de 1,0 = backwardation (pânico de curto prazo)"))

    curva = series_por_id.get("curva_10y2y") or S.diferenca(g("dgs10"), g("dgs2"))
    b = _base(curva, ref)
    if b:
        v5 = b["var5s"]
        status = ("Piora" if v5 is not None and v5 < -0.01 else
                  "Melhora" if v5 is not None and v5 > 0.01 else "Neutro")
        inds.append(_ind("curva", "Curva 10Y–2Y", S.arred(b["valor"], 3),
                         b["data"], None, b["var5s"], None, b["var1s"],
                         None, status,
                         "Alargando em 5 sessões = Melhora; achatando = Piora"))

    for sid, nome, leitura in (
            ("vxn", "Rotação VXN–VIX", "Spread subindo = stress concentrado em tech"),
            ("rvx", "Rotação RVX–VIX", "Spread subindo = stress concentrado em small caps")):
        sp = S.diferenca(g(sid), g("vix"))
        b = _base(sp, ref)
        if b:
            v5 = b["var5s"]
            status = ("Piora" if v5 is not None and v5 > 2.0 else
                      "Melhora" if v5 is not None and v5 < -2.0 else "Neutro")
            inds.append(_ind(f"{sid}_vix", nome, S.arred(b["valor"], 2),
                             b["data"], None, b["var5s"], None, b["var1s"],
                             None, status, leitura))

    spx = S.ate(g("spx"), ref)
    if spx:
        mm200 = S.media_movel(spx, 200)
        if mm200 is not None:
            abaixo = spx[-1][1] < mm200
            inds.append(_ind("spx_trend", "SPX tendência (MM200)",
                             "Baixa" if abaixo else "Alta", spx[-1][0],
                             None, None, None, None, None,
                             "Piora" if abaixo else "Melhora",
                             "SPX abaixo da média de 200 dias = tendência de baixa"))

    razao = S.razao(g("hyg"), g("tlt"))
    b = _base(razao, ref)
    if b:
        v5 = b["var5s_pct"]
        status = ("Melhora" if v5 is not None and v5 > 0 else
                  "Piora" if v5 is not None and v5 < 0 else "Neutro")
        inds.append(_ind("hyg_tlt", "HYG/TLT (apetite por crédito)",
                         "Apetite" if status == "Melhora" else
                         "Fuga" if status == "Piora" else "Neutro",
                         b["data"], b["var5s_pct"], None, b["var1s_pct"], None,
                         None, status,
                         "Razão HYG/TLT caindo = fuga de crédito para segurança"))

    piora = sum(1 for i in inds if i["status"] == "Piora")
    melhora = sum(1 for i in inds if i["status"] == "Melhora")
    if piora >= 8:
        classificacao = "Convergência de Piora (Risco Alto)"
    elif piora >= 5:
        classificacao = "Deterioração (Risco Moderado)"
    else:
        classificacao = "Estável / Melhora (Risco Baixo)"
    return {
        "placar_piora": piora,
        "placar_melhora": melhora,
        "classificacao": classificacao,
        "indicadores": inds,
    }
