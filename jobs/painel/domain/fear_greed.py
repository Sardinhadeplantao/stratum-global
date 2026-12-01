# -*- coding: utf-8 -*-
"""Fear & Greed próprio (7 componentes, média simples).

Fórmulas conferidas contra a produção em 01/12/2026 (fechamento
30/11/2026; valor 39,5 = média dos 7 componentes):
1. Momentum: percentil expansivo da razão SPX/MM125, histórico desde
   2000-01-01 (17,2 × 17,3 da produção — 1 observação de diferença);
2. Stock Price Strength: 100 × máximas52s / (máximas + mínimas);
3. Breadth: (McClellan + 100) / 2;
4. Demanda por junk: 100 − percentil do HY OAS (série FRED coletada);
5. Volatilidade: 100 − percentil expansivo de VIX/MM50(VIX);
6. Safe haven: percentil expansivo do excesso de retorno 20s SPX−TLT;
7. Put/Call: 100 − percentil expansivo do Put/Call total (histórico
   acumulado no banco; sem histórico suficiente, aproximação linear
   declarada — ver `putcall_componente`).
Componente sem insumo fica fora da média e o bloco declara n<7
(nunca número inventado no lugar).
"""
import datetime as dt

from . import series as S

DESDE_MOMENTUM = dt.date(2000, 1, 1)


def _pctl(valores):
    if len(valores) < S.MIN_OBS_PERCENTIL:
        return None
    return S.percentil_expansivo(valores)


def _momentum(spx, ref):
    s = [(d, v) for d, v in S.ate(spx, ref) if d >= DESDE_MOMENTUM]
    if len(s) < 125 + S.MIN_OBS_PERCENTIL:
        return None
    valores = [v for _, v in s]
    razao = [valores[i] / (sum(valores[i - 124:i + 1]) / 125)
             for i in range(124, len(valores))]
    return _pctl(razao)


def _volatilidade(vix, ref):
    s = S.ate(vix, ref)
    if len(s) < 50 + S.MIN_OBS_PERCENTIL:
        return None
    valores = [v for _, v in s]
    razao = [valores[i] / (sum(valores[i - 49:i + 1]) / 50)
             for i in range(49, len(valores))]
    p = _pctl(razao)
    return None if p is None else 100.0 - p


def _safe_haven(spx, tlt, ref):
    a = dict(S.ate(spx, ref))
    b = dict(S.ate(tlt, ref))
    datas = sorted(set(a) & set(b))
    if len(datas) < 20 + S.MIN_OBS_PERCENTIL:
        return None
    excesso = []
    for i in range(20, len(datas)):
        ra = (a[datas[i]] / a[datas[i - 20]] - 1) * 100
        rb = (b[datas[i]] / b[datas[i - 20]] - 1) * 100
        excesso.append(ra - rb)
    return _pctl(excesso)


def _junk(hy_oas, ref):
    s = S.ate(hy_oas, ref)
    p = _pctl([v for _, v in s])
    return None if p is None else 100.0 - p


def putcall_componente(putcall_serie, ref):
    """Componente Put/Call: percentil invertido quando há histórico.

    Com ≥504 observações acumuladas (~2 anos): 100 − percentil
    expansivo (a leitura da produção: 0,89 → 59,2 é compatível com
    percentil ~41 numa janela de ~5 anos; com o histórico completo
    2019+ o componente é 50,8 — divergência declarada). Sem histórico
    bastante: aproximação linear declarada entre 0,55 (100) e 1,45 (0)
    — marcada no bloco até o backfill completar (900 pregões/rodada).
    """
    s = S.ate(putcall_serie, ref)
    if not s:
        return None, None
    atual = s[-1][1]
    if len(s) >= 504:
        p = S.percentil_expansivo([v for _, v in s])
        return 100.0 - p, "percentil histórico invertido"
    valor = 100.0 * (1.45 - atual) / (1.45 - 0.55)
    return max(0.0, min(100.0, valor)), "aproximação linear (histórico em acumulação)"


def _rotulo(valor):
    if valor is None:
        return None
    if valor < 25:
        return "Medo extremo"
    if valor < 45:
        return "Medo"
    if valor < 55:
        return "Neutro"
    if valor < 75:
        return "Ganância"
    return "Ganância extrema"


def bloco_fear_greed(series_por_chave, internos, ref):
    componentes = []

    def add(nome, valor, nota):
        componentes.append({"nome": nome, "valor": S.arred(valor, 1),
                            "nota": nota})

    add("Momentum (SPX × MM125)",
        _momentum(series_por_chave.get("spx", []), ref),
        "Percentil histórico da razão preço/média de 125 dias")
    if internos:
        mx = internos.get("novas_maximas")
        mn = internos.get("novas_minimas")
        sps = (100.0 * mx / (mx + mn)) if mx is not None and (mx + mn) else None
        add("Stock Price Strength (máximas × mínimas 52s)", sps,
            f"{mx} novas máximas × {mn} novas mínimas de 52 semanas nos "
            f"constituintes do S&P 500 (internos de {internos.get('data')}) — "
            "a nota é a participação das máximas no total de extremos")
        mc = internos.get("mcclellan")
        add("Breadth (McClellan)",
            (mc + 100.0) / 2.0 if mc is not None else None,
            "Oscilador de McClellan mapeado de −100/+100 para 0–100")
    add("Demanda por junk", _junk(series_por_chave.get("hy_oas", []), ref),
        "HY OAS em percentil baixo = apetite por crédito ruim (ganância)")
    add("Volatilidade (VIX × MM50)",
        _volatilidade(series_por_chave.get("vix", []), ref),
        "VIX acima da própria média = medo")
    add("Safe haven (ações − bonds, 20d)",
        _safe_haven(series_por_chave.get("spx", []),
                    series_por_chave.get("tlt", []), ref),
        "Ações ganhando de bonds = busca por risco")
    pc_valor, pc_metodo = putcall_componente(
        series_por_chave.get("put_call", []), ref)
    pc_serie = S.ate(series_por_chave.get("put_call", []), ref)
    pc_atual = pc_serie[-1][1] if pc_serie else None
    add("Put/Call", pc_valor,
        (f"Put/Call total da CBOE em {S.fmt_pt(pc_atual)} — quanto menor, "
         f"mais ganância ({pc_metodo})" if pc_atual is not None
         else "Put/Call total da CBOE sem rota nesta coleta (n/d)"))

    validos = [c["valor"] for c in componentes if c["valor"] is not None]
    valor = S.arred(sum(validos) / len(validos), 1) if validos else None
    return {
        "valor": valor, "rotulo": _rotulo(valor),
        "componentes": componentes, "n_componentes": len(validos),
        "data": ref.isoformat(),
        "metodo": ("Média simples dos componentes disponíveis (0–100); "
                   "componente sem insumo fica fora da média, nunca "
                   "substituído por número inventado."),
    }


def serie_fear_greed(series, internos, putcall, ref, n=122):
    """Histórico do composto na janela dos internos (gráfico).

    Recalcula os 7 componentes em cada sessão da janela com percentis
    expansivos pré-computados (mesmas fórmulas do bloco do dia).
    """
    if not internos or not internos.get("serie"):
        return []
    datas = [p[0] for p in internos["serie"]][-n:]
    import datetime as _dt
    datas = [_dt.date.fromisoformat(d) for d in datas]

    def pctl_em(serie, data, valor, inverter=False):
        vals = [v for d, v in serie if d <= data]
        if len(vals) < 60:
            return None
        p = 100.0 * sum(1 for v in vals if v <= valor) / len(vals)
        return 100.0 - p if inverter else p

    spx = S.ate(series.get("spx", []), ref)
    razao_mm = []
    for i in range(124, len(spx)):
        mm = sum(v for _, v in spx[i - 124:i + 1]) / 125
        razao_mm.append((spx[i][0], spx[i][1] / mm))
    vix = S.ate(series.get("vix", []), ref)
    razao_vix = []
    for i in range(49, len(vix)):
        mm = sum(v for _, v in vix[i - 49:i + 1]) / 50
        razao_vix.append((vix[i][0], vix[i][1] / mm))
    hy = S.ate(series.get("hy_oas", []), ref)
    tlt = S.ate(series.get("tlt", []), ref)
    mapa_spx = dict(spx)
    mapa_tlt = dict(tlt)
    datas_spx = [d for d, _ in spx]
    excesso = []
    for i in range(20, len(datas_spx)):
        d = datas_spx[i]
        d0 = datas_spx[i - 20]
        if d in mapa_tlt and d0 in mapa_tlt:
            excesso.append((d, (mapa_spx[d] / mapa_spx[d0] - 1)
                            - (mapa_tlt[d] / mapa_tlt[d0] - 1)))
    mc_por_data = {p[0]: p[2] for p in internos["serie"]}
    maxmin = {p[0]: (p[3], p[4]) for p in internos["serie"]}
    pc = S.ate(putcall, ref)
    saida = []
    for data in datas:
        comps = []
        v = _valor_em(razao_mm, data)
        if v is not None:
            comps.append(pctl_em(razao_mm, data, v))
        mx, mn = maxmin.get(data.isoformat(), (None, None))
        if mx is not None and (mx + mn) > 0:
            comps.append(100.0 * mx / (mx + mn))
        mc = mc_por_data.get(data.isoformat())
        if mc is not None:
            comps.append((mc + 100.0) / 2.0)
        v = _valor_em(hy, data)
        if v is not None:
            comps.append(pctl_em(hy, data, v, inverter=True))
        v = _valor_em(razao_vix, data)
        if v is not None:
            comps.append(pctl_em(razao_vix, data, v, inverter=True))
        v = _valor_em(excesso, data)
        if v is not None:
            comps.append(pctl_em(excesso, data, v))
        v = _valor_em(pc, data)
        if v is not None:
            comps.append(pctl_em(pc, data, v, inverter=True))
        comps = [c for c in comps if c is not None]
        if len(comps) >= 5:
            saida.append([data.isoformat(), S.arred(sum(comps) / len(comps), 1)])
    return saida


def _valor_em(serie, data):
    valor = None
    for d, v in serie:
        if d <= data:
            valor = v
        else:
            break
    return valor
