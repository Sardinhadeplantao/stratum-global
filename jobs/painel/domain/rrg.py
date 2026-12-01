# -*- coding: utf-8 -*-
"""RRG (Relative Rotation Graph) setorial e cross-asset.

Fórmula conferida contra a produção em 01/12/2026 (trail do XLB,
semanal e diário, erro total < 1 ponto em 22 valores):
- RS = fechamento do ativo / fechamento do SPY (benchmark);
- RS-Ratio = 100 × RS / SMA(RS, 14);
- RS-Momentum = 100 × RS-Ratio / SMA(RS-Ratio, 14);
- semanal: último fechamento de cada semana ISO (a semana corrente
  parcial entra com o fechamento mais recente, como na produção).
Quadrantes: liderando (ratio>100, mom>100), enfraquecendo (>100,<100),
lanterna (<100,<100), melhorando (<100,>100).
"""
from . import series as S

JANELA = 14
PONTOS_TRAIL = 11

SETORES = [
    ("xlb", "Materiais"), ("xlc", "Comunicação"), ("xle", "Energia"),
    ("xlf", "Financeiro"), ("xli", "Industrial"), ("xlk", "Tecnologia"),
    ("xlp", "Consumo básico"), ("xlre", "Imobiliário"),
    ("xlu", "Serviços públicos"), ("xlv", "Saúde"),
    ("xly", "Consumo discricionário"),
]
EXTRAS = [("qqq", "Nasdaq 100"), ("soxx", "Semicondutores")]
CROSS = [("tlt", "Bonds 20a+"), ("gld", "Ouro"), ("btc", "Bitcoin"),
         ("dxy", "Dólar")]


def _sma(valores, i, n):
    if i < n - 1:
        return None
    return sum(valores[i - n + 1:i + 1]) / n


def _rrg_de_rs(rs):
    """[(data, ratio, mom)] a partir da série RS (só pontos completos)."""
    valores = [v for _, v in rs]
    ratio = []
    for i, v in enumerate(valores):
        m = _sma(valores, i, JANELA)
        ratio.append(None if m is None else 100.0 * v / m)
    saida = []
    for i, r in enumerate(ratio):
        if r is None:
            continue
        janela = [x for x in ratio[i - JANELA + 1:i + 1] if x is not None]
        if len(janela) < JANELA:
            continue
        mom = 100.0 * r / (sum(janela) / len(janela))
        saida.append((rs[i][0], r, mom))
    return saida


def _semanal(serie):
    por_semana = {}
    for d, v in serie:
        por_semana[d.isocalendar()[:2]] = (d, v)
    return [por_semana[k] for k in sorted(por_semana)]


def _quadrante(ratio, mom):
    if ratio >= 100 and mom >= 100:
        return "liderando"
    if ratio >= 100:
        return "perdendo_forca"
    if mom >= 100:
        return "melhorando"
    return "lanterna"


def _item(chave, nome, ativo, benchmark, ref, semanal=False):
    a = S.ate(ativo, ref)
    b = S.ate(benchmark, ref)
    if not a or not b:
        return None
    rs = S.razao(a, b)
    if semanal:
        rs = _semanal(rs)
    pontos = _rrg_de_rs(rs)
    if not pontos:
        return None
    data, ratio, mom = pontos[-1]
    return {
        "ticker": chave.upper(), "nome": nome,
        "rs_ratio": S.arred(ratio, 1), "rs_momentum": S.arred(mom, 1),
        "quadrante": _quadrante(ratio, mom),
        "trail": [[S.arred(r, 1), S.arred(m, 1)]
                  for _, r, m in pontos[-PONTOS_TRAIL:]],
        "data": data.isoformat(),
    }


def bloco_rrg(series_por_chave, ref):
    """RRG setorial (11 SPDR), extras (QQQ/SOXX) e cross (TLT/GLD/BTC/DXY)."""
    bench = series_por_chave.get("spy", [])
    if not bench:
        return None, None, None

    def montar(lista, semanal):
        itens = []
        for chave, nome in lista:
            item = _item(chave, nome, series_por_chave.get(chave, []),
                         bench, ref, semanal=semanal)
            if item:
                itens.append(item)
        return itens

    return ({"semanal": montar(SETORES, True), "diario": montar(SETORES, False)},
            {"semanal": montar(EXTRAS, True), "diario": montar(EXTRAS, False)},
            {"semanal": montar(CROSS, True), "diario": montar(CROSS, False)})
