# -*- coding: utf-8 -*-
"""Breadth e internos do S&P 500 a partir dos fechamentos ajustados dos
constituintes (lista atual — mesmo método da produção, com o aviso de
viés de sobrevivência declarado).

Blocos: %>MM50/MM200/MM20, avanços×recuos, linha A/D, oscilador de
McClellan (EMA19−EMA39 do saldo diário), novas máximas/mínimas de 52
semanas, Hindenburg, mapa do treemap (variação do dia por papel),
RSP/SPY, peso de tech (valor de mercado) e os insumos do Zweig
Breadth Thrust (EMA10 da % de avanços — aqui sobre os constituintes do
S&P 500; o índice clássico usa avanços da NYSE, que não tem rota
pública — rótulo declara a base).
"""
import datetime as dt

from . import series as S

MIN_SESSOES_MM200 = 200
JANELA_52S = 252


def _ema(valores, n):
    k = 2.0 / (n + 1)
    saida = []
    atual = None
    for v in valores:
        atual = v if atual is None else v * k + atual * (1 - k)
        saida.append(atual)
    return saida


def _grade_e_series(fechamentos, ref):
    """Grade = datas do SPX até ref; séries por ticker restritas a ela."""
    grade = [d for d, _ in S.ate(fechamentos.get("_grade", []), ref)]
    series = {}
    for ticker, serie in fechamentos.items():
        if ticker == "_grade":
            continue
        mapa = dict(S.ate(serie, ref))
        series[ticker] = mapa
    return grade, series


def bloco_breadth(fechamentos, constituintes, ref, serie_grade):
    """Breadth + internos. `fechamentos`: {ticker: [(data, ajustado)]};
    `constituintes`: [{ticker, setor, ...}]; `serie_grade`: série do SPX."""
    grade, series = _grade_e_series(
        {**fechamentos, "_grade": serie_grade}, ref)
    if len(grade) < MIN_SESSOES_MM200:
        return None
    idx = {d: i for i, d in enumerate(grade)}

    # Matriz de fechamentos alinhada à grade (None = sem dado no dia).
    # Universo = símbolos da lista atual (503, incl. classes múltiplas),
    # como na produção.
    matriz = {}
    for c in constituintes:
        mapa = series.get(c["ticker"], {})
        matriz[c["ticker"]] = [mapa.get(d) for d in grade]

    def pct_acima(janela, i):
        acima = total = 0
        for valores in matriz.values():
            trecho = valores[max(0, i - janela + 1):i + 1]
            if len(trecho) < janela or any(v is None for v in trecho):
                continue
            total += 1
            if trecho[-1] > sum(trecho) / janela:
                acima += 1
        return (100.0 * acima / total if total else None), total

    def avancos_recuos(i):
        adv = rec = iguais = 0
        for valores in matriz.values():
            if i == 0 or valores[i] is None or valores[i - 1] is None:
                continue
            if valores[i] > valores[i - 1]:
                adv += 1
            elif valores[i] < valores[i - 1]:
                rec += 1
            else:
                iguais += 1
        return adv, rec, iguais

    def extremos_52s(i):
        maximas = minimas = 0
        for valores in matriz.values():
            trecho = [v for v in valores[max(0, i - JANELA_52S + 1):i + 1]
                      if v is not None]
            if len(trecho) < JANELA_52S:
                continue
            if trecho[-1] >= max(trecho):
                maximas += 1
            elif trecho[-1] <= min(trecho):
                minimas += 1
        return maximas, minimas

    i_ref = len(grade) - 1
    mm50, n50 = pct_acima(50, i_ref)
    mm200, n200 = pct_acima(200, i_ref)
    mm20, _ = pct_acima(20, i_ref)
    mm50_5s, _ = pct_acima(50, i_ref - 5)
    mm200_5s, _ = pct_acima(200, i_ref - 5)
    mm20_5s, _ = pct_acima(20, i_ref - 5)

    # Série histórica (breadth + internos) nas últimas 122 sessões
    inicio_serie = max(MIN_SESSOES_MM200 - 1, i_ref - 121)
    serie_breadth = []
    serie_internos = []
    serie_mm20 = []
    saldos = []
    for i in range(len(grade)):
        adv, rec, _ = avancos_recuos(i)
        saldos.append(adv - rec)
    ema19 = _ema([float(x) for x in saldos], 19)
    ema39 = _ema([float(x) for x in saldos], 39)
    mcclellan = [a - b for a, b in zip(ema19, ema39)]
    ad_linha = []
    acumulado = 0
    for saldo in saldos:
        acumulado += saldo
        ad_linha.append(acumulado)
    for i in range(inicio_serie, i_ref + 1):
        b50, _ = pct_acima(50, i)
        b200, _ = pct_acima(200, i)
        b20, _ = pct_acima(20, i)
        mx, mn = extremos_52s(i)
        serie_breadth.append([grade[i].isoformat(), S.arred(b50, 1),
                              S.arred(b200, 1)])
        serie_mm20.append([grade[i].isoformat(), S.arred(b20, 1)])
        serie_internos.append([grade[i].isoformat(), ad_linha[i],
                               S.arred(mcclellan[i], 1), mx, mn])

    adv, rec, iguais = avancos_recuos(i_ref)
    maximas, minimas = extremos_52s(i_ref)
    n_acoes = sum(1 for valores in matriz.values()
                  if valores[i_ref] is not None)
    pct_max = 100.0 * maximas / n_acoes if n_acoes else 0
    pct_min = 100.0 * minimas / n_acoes if n_acoes else 0
    mc = mcclellan[i_ref]
    condicoes = [
        {"rotulo": "Novas máximas > 2,2% dos papéis", "ok": pct_max > 2.2,
         "detalhe": f"{S.fmt_pt(pct_max, 1)}% ({maximas} papéis)"},
        {"rotulo": "Novas mínimas > 2,2% dos papéis", "ok": pct_min > 2.2,
         "detalhe": f"{S.fmt_pt(pct_min, 1)}% ({minimas} papéis)"},
        {"rotulo": "Oscilador de McClellan negativo", "ok": mc < 0,
         "detalhe": f"McClellan em {S.fmt_pt(mc, 1)}"},
        {"rotulo": "Máximas ≤ 2× mínimas", "ok": maximas <= 2 * minimas,
         "detalhe": f"{maximas} máximas × {minimas} mínimas"},
    ]
    hindenburg = {
        "pct_maximas": S.arred(pct_max, 1), "pct_minimas": S.arred(pct_min, 1),
        "condicoes": condicoes,
        "disparado": all(c["ok"] for c in condicoes),
    }

    mapa = []
    for c in constituintes:
        valores = matriz.get(c["ticker"], [])
        if len(valores) > i_ref and valores[i_ref] and valores[i_ref - 1]:
            var = (valores[i_ref] / valores[i_ref - 1] - 1) * 100
            mapa.append({"t": c["ticker"], "setor": c.get("setor"),
                         "var_pct": S.arred(var, 2)})

    # Zweig: EMA10 da % de avanços (constituintes S&P 500)
    pct_adv = []
    for i in range(len(grade)):
        adv_i, rec_i, _ = avancos_recuos(i)
        total = adv_i + rec_i
        pct_adv.append(100.0 * adv_i / total if total else 50.0)
    zweig_ema = _ema(pct_adv, 10)
    zweig = {
        "ema10_pct_avancos": S.arred(zweig_ema[i_ref] / 100.0, 3),
        "base": ("constituintes do S&P 500 (o índice clássico usa avanços "
                 "da NYSE; sem rota pública para a série da NYSE, a base "
                 "aqui é declarada)"),
        "serie_30s": [[grade[i].isoformat(), S.arred(zweig_ema[i] / 100.0, 3)]
                      for i in range(max(0, i_ref - 29), i_ref + 1)],
        "leitura": ("Zweig Breadth Thrust: EMA10 de avanços saindo de <0,40 "
                    "para >0,615 em até 10 sessões"),
    }

    breadth = {
        "acima_mm50": S.arred(mm50, 1), "acima_mm200": S.arred(mm200, 1),
        "data": ref.isoformat(), "n_mm50": n50, "n_mm200": n200,
        "var_5s_mm50": S.arred(mm50 - mm50_5s, 1) if mm50_5s is not None else None,
        "var_5s_mm200": S.arred(mm200 - mm200_5s, 1) if mm200_5s is not None else None,
        "membership": "lista atual de constituintes (GitHub datasets/s-and-p-500-companies)",
        "fonte": "Yahoo Finance (fechamentos ajustados) — breadth calculado pelo robô a cada rodada",
        "aviso": ("Aproximação com a lista atual de constituintes (viés de "
                  "sobrevivência conhecido)."),
        "serie": serie_breadth,
        "zweig": zweig,
    }
    internos = {
        "data": ref.isoformat(), "n_acoes": n_acoes,
        "avancos": adv, "recuos": rec, "inalteradas": iguais,
        "ad_linha": ad_linha[i_ref],
        "ad_linha_desde": grade[0].isoformat(),
        "mcclellan": S.arred(mc, 1),
        "novas_maximas": maximas, "novas_minimas": minimas,
        "serie": serie_internos,
        "mapa": mapa, "coletados": len(mapa),
        "hindenburg": hindenburg,
        "mm20": {"atual": S.arred(mm20, 1), "data": ref.isoformat(),
                 "var_5s_pp": S.arred(mm20 - mm20_5s, 1) if mm20_5s is not None else None,
                 "serie": serie_mm20},
        "breadth_calc": {
            "data": ref.isoformat(), "acima_mm50": S.arred(mm50, 1),
            "acima_mm200": S.arred(mm200, 1), "n_mm50": n50, "n_mm200": n200,
            "var_5s_mm50": breadth["var_5s_mm50"],
            "var_5s_mm200": breadth["var_5s_mm200"], "serie": serie_breadth},
    }
    return breadth, internos


def rsp_spy(series_por_chave, ref):
    rsp = S.ate(series_por_chave.get("rsp", []), ref)
    spy = S.ate(series_por_chave.get("spy", []), ref)
    if not rsp or not spy:
        return None
    razao = S.razao(rsp, spy)
    if not razao:
        return None
    return {"razao": S.arred(razao[-1][1], 3),
            "var_21d_pct": S.arred(S.variacao_pct(razao, 21), 2),
            "data": razao[-1][0].isoformat()}


def peso_tech(constituintes, precos_crus, acoes_por_ticker, ref):
    """Peso de Information Technology no valor de mercado do índice.

    precos_crus: {ticker: [(data, fechamento cru)]}; acoes_por_ticker:
    {ticker: ações em circulação (EDGAR)}. Só entram papéis com preço e
    ações conhecidos (n_com_cik declara a cobertura).
    """
    total = tech = 0.0
    n = 0
    for c in constituintes:
        t = c["ticker"]
        acoes = acoes_por_ticker.get(t)
        s = S.ate(precos_crus.get(t, []), ref)
        if not acoes or not s:
            continue
        cap = s[-1][1] * acoes
        total += cap
        n += 1
        if c.get("setor") == "Information Technology":
            tech += cap
    if not total:
        return None
    return {"pct": S.arred(100.0 * tech / total, 1),
            "tech_usd_tri": S.arred(tech / 1e12, 2),
            "total_usd_tri": S.arred(total / 1e12, 2),
            "n_com_cik": n, "data": ref.isoformat(),
            "fonte": "preço de fechamento × ações em circulação (EDGAR)"}


def peso_tech_por_caps(constituintes, caps, ref):
    """Peso de Information Technology a partir de valores de mercado.

    Rota de reserva quando as ações do EDGAR não chegam (a SEC
    responde 403 aos runners): caps {ticker: US$} do Yahoo. Mesma
    definição do peso_tech — só muda o insumo, declarado na fonte.
    """
    total = tech = 0.0
    n = 0
    for c in constituintes:
        cap = caps.get(c["ticker"])
        if not cap:
            continue
        total += cap
        n += 1
        if c.get("setor") == "Information Technology":
            tech += cap
    if not total:
        return None
    return {"pct": S.arred(100.0 * tech / total, 1),
            "tech_usd_tri": S.arred(tech / 1e12, 2),
            "total_usd_tri": S.arred(total / 1e12, 2),
            "n_com_cik": n, "data": ref.isoformat(),
            "fonte": "valor de mercado (Yahoo Finance)"}
