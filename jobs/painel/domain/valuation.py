# -*- coding: utf-8 -*-
"""Valuation próprio a partir do registro público do Shiller.

Substitui o multpl (fora do ar desde 24/11/2026) por cálculo próprio,
rotulado "estimativa própria":
- P/E = preço do SPX / lucro TTM do registro Shiller (mês mais fresco);
- CAPE = preço / média real de 10 anos dos lucros (lucro do mês ×
  CPI atual / CPI do mês, 120 meses);
- dividend yield = dividendo do registro / preço;
- ERP = earnings yield − juro real de 10 anos (DFII10);
- bandas: percentis (p25/mediana/p75) do P/E mensal desde 1960-02 ×
  lucro TTM atual → piso/típico/teto em preço;
- decomposição desde o topo: preço = lucro × múltiplo, com o lucro
  implícito de cada data dado pelo registro vigente naquela data
  (vintage: o mês mais fresco conhecido então).

P/S não tem insumo gratuito: fica congelado com carimbo (valor preservado
do painel atual, datado) — nunca recalculado com dado inventado.
"""
import datetime as dt

from . import series as S

PS_CONGELADO = {"valor": 3.41, "data": "2026-11-20"}

# Trava de sanidade (correção de 01/12/2026): o registro do Shiller
# publica o lucro com ~2 meses de atraso. Se o lucro mais fresco do
# arquivo obtido estiver mais velho que este limite em relação ao
# refDate, o arquivo está indisponível/atrasado (ex.: a reserva de
# Yale, parada em 2023) e o valuation NÃO é recalculado — número
# errado nunca sai como corrente.
LIMITE_ATRASO_LUCRO_MESES = 4


def mes_lucro_e_atraso(registro, ref):
    """(mês do lucro mais fresco, atraso em meses até o refDate)."""
    validos = [r for r in registro if r[3] and r[3] > 0]
    if not validos:
        return None, None
    mes = validos[-1][0]
    atraso = (ref.year - mes.year) * 12 + (ref.month - mes.month)
    return mes, atraso


def lucro_defasado(registro, ref):
    """True se o registro não sustenta um valuation corrente no refDate."""
    mes, atraso = mes_lucro_e_atraso(registro, ref)
    return mes is None or atraso > LIMITE_ATRASO_LUCRO_MESES


def _meses_entre(inicio, fim):
    """Lista de datas (dia 1) de inicio a fim, mês a mês."""
    saida = []
    d = dt.date(inicio.year, inicio.month, 1)
    while d <= fim:
        saida.append(d)
        d = dt.date(d.year + (d.month // 12), d.month % 12 + 1, 1)
    return saida


def serie_pe_mensal(registro):
    """P/E mensal do registro Shiller: preço do mês / lucro do mês."""
    return [(d, p / e) for d, p, div, e, cpi, cape in registro
            if p and e and e > 0]


def serie_cape_mensal(registro):
    """CAPE mensal pelo método oficial do Shiller.

    O CAPE do mês m usa a média real dos lucros dos 120 meses ANTERIORES a
    m (exclui o próprio mês) — é o que reproduz a coluna oficial do
    registro (conferido: set/2026 = 40,2683).
    """
    validos = [r for r in registro if r[1] and r[3] and r[4]]
    saida = []
    for i in range(120, len(validos)):
        janela = validos[i - 120:i]
        cpi_m = validos[i][4]
        media_real = sum(e * cpi_m / cpi for _, _, _, e, cpi, _ in janela) / 120.0
        if media_real > 0:
            saida.append((validos[i][0], validos[i][1] / media_real))
    return saida


def media_real_10a(registro, cpi_atual):
    """Média real de 10 anos dos lucros com o CPI atual (para o CAPE diário).

    CAPE diário: últimos 120 meses de lucro disponíveis no registro
    (inclui o mais fresco), com o CPI mais recente do registro como base
    — reproduz o CAPE de produção de 30/11/2026 (38,0631).
    """
    janela = [r for r in registro if r[3] and r[4]][-120:]
    if len(janela) < 120 or not cpi_atual:
        return None
    return sum(e * cpi_atual / cpi for _, _, _, e, cpi, _ in janela) / 120.0


def _percentil_mensal(valores_mensais, atual):
    if not valores_mensais:
        return None
    return 100.0 * sum(1 for v in valores_mensais if v <= atual) / len(valores_mensais)


def bloco_valuation(registro, spx, real10y, cpi_fred, ref):
    """Bloco valuacao completo. registro: lista de tuplas Shiller ordenada.

    A base de CPI do CAPE é o CPI mais recente do próprio registro (a
    coluna do arquivo inclui meses recentes estimados) — é o que
    reproduz o CAPE de produção. `cpi_fred` fica como reserva.
    """
    spx_r = S.ate(spx, ref)
    if not spx_r or not registro:
        return None
    data_preco, preco = spx_r[-1]
    validos = [r for r in registro if r[3] and r[3] > 0]
    if not validos:
        return None
    mes_lucro, _, dividendo, lucro_ttm, cpi_registro, _ = validos[-1]
    cpis = [r[4] for r in registro if r[4]]
    cpi_atual = cpis[-1] if cpis else cpi_fred

    pe = preco / lucro_ttm
    media_real = media_real_10a(validos, cpi_atual)
    cape = preco / media_real if media_real else None
    dy = dividendo / preco * 100 if dividendo else None

    pe_mensal = serie_pe_mensal(registro)
    cape_mensal = serie_cape_mensal(registro)
    yield_mensal = [(d, div / p * 100) for d, p, div, e, cpi, _ in registro
                    if p and div]
    earnings_mensal = [(d, e) for d, p, div, e, cpi, _ in registro if e]

    juro_real = None
    r10 = S.ate(real10y, ref)
    if r10:
        juro_real = r10[-1][1]
    erp = None
    if juro_real is not None:
        ey_ttm = 100.0 / pe
        ey_cape = 100.0 / cape if cape else None
        erp = {
            "ey_ttm_pct": S.arred(ey_ttm, 2),
            "erp_ttm_pp": S.arred(ey_ttm - juro_real, 2),
            "ey_cape_pct": S.arred(ey_cape, 2),
            "erp_cape_pp": S.arred(ey_cape - juro_real, 2) if ey_cape else None,
            "juro_real_10y": S.arred(juro_real, 2),
        }

    lucro_mes_str = f"{mes_lucro.year:04d}-{mes_lucro.month:02d}"
    meses_pt = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago",
                "set", "out", "nov", "dez"]
    rotulo = (f"estimativa própria — lucro Shiller de "
              f"{meses_pt[mes_lucro.month - 1]}/{mes_lucro.year} × preço de "
              f"{data_preco.day:02d}/{data_preco.month:02d}/{data_preco.year}")
    return {
        "pe": {"valor": S.arred(pe, 4), "data": data_preco.isoformat(),
               "percentil": S.arred(_percentil_mensal(
                   [v for _, v in pe_mensal], pe), 1)},
        "cape": {"valor": S.arred(cape, 4), "data": data_preco.isoformat(),
                 "percentil": S.arred(_percentil_mensal(
                     [v for _, v in cape_mensal], cape), 1) if cape else None},
        "dividend_yield": {"valor": S.arred(dy, 4),
                           "data": data_preco.isoformat(),
                           "percentil": S.arred(_percentil_mensal(
                               [v for _, v in yield_mensal], dy), 1) if dy else None},
        "earnings_ttm": {"valor": S.arred(lucro_ttm, 4),
                         "data": data_preco.isoformat(),
                         "percentil": S.arred(_percentil_mensal(
                             [v for _, v in earnings_mensal], lucro_ttm), 1)},
        "price_sales": None,
        "fonte_status": {
            "tipo": "proprio",
            "fora_do_ar": True,
            "parcial": False,
            "preservadas": ["val_pe", "val_cape", "val_yield", "val_earnings",
                            "val_ps"],
            "ultima_data": data_preco.isoformat(),
            "rotulo": rotulo,
            "lucro_mes": lucro_mes_str,
            "preco_data": data_preco.isoformat(),
            "preservado": False,
            "ps_data": PS_CONGELADO["data"],
            "ps_congelado": True,
            "ps_valor": PS_CONGELADO["valor"],
        },
        "erp": erp,
        "_lucro_ttm": lucro_ttm,
        "_mes_lucro": mes_lucro,
    }


def bandas_sp(registro, lucro_ttm, preco, ref):
    """Bandas piso/típico/teto: quantis do P/E mensal dos últimos 10 anos.

    p25/mediana/p75 dos últimos 120 meses do P/E mensal (P_m/E_m do
    registro) × lucro TTM atual — reproduz as bandas de produção de
    30/11/2026 (22,64 / 24,13 / 27,75).
    """
    pe_mensal = serie_pe_mensal(registro)[-120:]
    valores = [v for _, v in pe_mensal]
    if not valores or not lucro_ttm:
        return None
    p25 = S.quantil(valores, 0.25)
    mediana = S.quantil(valores, 0.5)
    p75 = S.quantil(valores, 0.75)
    piso = p25 * lucro_ttm
    tipico = mediana * lucro_ttm
    teto = p75 * lucro_ttm
    if preco < piso:
        posicao = "abaixo do piso"
    elif preco > teto:
        posicao = "acima do teto"
    else:
        posicao = "dentro da banda"
    return {
        "pe_atual": S.arred(preco / lucro_ttm, 2),
        "data": ref.isoformat(),
        "preco": S.arred(preco, 2),
        "piso_preco": S.arred(piso, 2),
        "teto_preco": S.arred(teto, 2),
        "tipico_preco": S.arred(tipico, 2),
        "pe_p25": S.arred(p25, 2),
        "pe_p75": S.arred(p75, 2),
        "pe_mediana": S.arred(mediana, 2),
        "posicao": posicao,
        "desde": pe_mensal[0][0].isoformat(),
        "janela": "últimos 120 meses do P/E mensal",
    }


def _lucro_vintage(registro, data):
    """Lucro TTM do registro vigente em `data`.

    O lucro do mês m só é publicado no fim de m+1 (a temporada de
    resultados fecha depois); a vintage de uma data usa o mês m mais
    fresco com m+2 ≤ mês da data. É o que reproduz o P/E de 02/11/2026
    da produção (lucro de set/2026 já vigente).
    """
    limite = dt.date(data.year, data.month, 1)
    vigente = None
    for d, p, div, e, cpi, _ in registro:
        conhecido = dt.date(d.year + (d.month + 1) // 12, (d.month + 1) % 12 + 1, 1)
        if conhecido <= limite and e and e > 0:
            vigente = e
    return vigente


def decomposicao(registro, spx, ref):
    """Decomposição preço = lucro × múltiplo desde o topo (12 meses).

    Definição da produção (reproduz 30/11/2026 número a número):
    - pe_topo = P/E mensal (P_m/E_m) do mês mais fresco do registro até
      o topo; lucro implícito do topo = preço do topo / pe_topo;
    - pe_atual = preço atual / lucro TTM atual; lucro atual = lucro TTM;
    - pe_inicio_mes = preço do 1º pregão do mês / lucro TTM atual.
    """
    spx_r = S.ate(spx, ref)
    if len(spx_r) < 20:
        return None
    janela = spx_r[-252:] if len(spx_r) >= 252 else spx_r
    topo_data, topo_preco = S.pico(janela)
    data_atual, preco_atual = spx_r[-1]
    pe_mensal = serie_pe_mensal(registro)
    pe_topo = None
    for d, v in pe_mensal:
        if d <= topo_data:
            pe_topo = v
    lucro_atual = _lucro_vintage(registro, data_atual)
    if not pe_topo or not lucro_atual:
        return None
    lucro_topo = topo_preco / pe_topo
    pe_atual = preco_atual / lucro_atual
    var_preco = (preco_atual / topo_preco - 1) * 100
    var_lucro = (lucro_atual / lucro_topo - 1) * 100
    var_mult = (pe_atual / pe_topo - 1) * 100
    primeiro_mes = next(((d, v) for d, v in spx_r
                         if d.year == data_atual.year and d.month == data_atual.month),
                        None)
    pe_inicio = None
    var_pe_mes = None
    if primeiro_mes:
        pe_inicio = primeiro_mes[1] / lucro_atual
        var_pe_mes = (pe_atual / pe_inicio - 1) * 100
    earnings = [e for _, _, _, e, _, _ in registro if e]
    lucro_em_maxima = bool(earnings and lucro_atual >= max(earnings))
    if var_lucro < 0:
        leitura = (
            f"Desde o topo ({topo_data.day:02d}/{topo_data.month:02d}/"
            f"{str(topo_data.year)[2:]}), o preço variou "
            f"{S.fmt_pt(var_preco, 1)}%: múltiplo {S.fmt_pt(var_mult, 1)}% e "
            f"lucro implícito {S.fmt_pt(var_lucro, 1)}%. O lucro implícito já "
            f"cai — não é só compressão de múltiplo: as duas pernas da "
            f"decomposição (preço = lucro × múltiplo) estão caindo juntas, o "
            f"que muda a leitura da correção.")
    else:
        leitura = (
            f"Desde o topo ({topo_data.day:02d}/{topo_data.month:02d}/"
            f"{str(topo_data.year)[2:]}), o preço variou "
            f"{S.fmt_pt(var_preco, 1)}%: múltiplo {S.fmt_pt(var_mult, 1)}% e "
            f"lucro implícito {S.fmt_pt(var_lucro, 1)}%. O lucro implícito "
            f"segue subindo — a queda é compressão de múltiplo, não "
            f"deterioração do lucro.")
    return {
        "topo_data": topo_data.isoformat(),
        "topo_preco": S.arred(topo_preco, 2),
        "preco_atual": S.arred(preco_atual, 2),
        "data_atual": data_atual.isoformat(),
        "var_preco_pct": S.arred(var_preco, 2),
        "var_lucro_pct": S.arred(var_lucro, 2),
        "var_multiplo_pct": S.arred(var_mult, 2),
        "pe_topo": S.arred(pe_topo, 4),
        "pe_atual": S.arred(pe_atual, 4),
        "pe_inicio_mes": S.arred(pe_inicio, 4),
        "pe_inicio_mes_data": primeiro_mes[0].isoformat() if primeiro_mes else None,
        "var_pe_mes_pct": S.arred(var_pe_mes, 2),
        "lucro_ttm_usd": S.arred(lucro_atual, 4),
        "lucro_ttm_data": data_atual.isoformat(),
        "lucro_em_maxima": lucro_em_maxima,
        "leitura": leitura,
    }


def lucros(registro, cpatax, gdp, ref):
    """Lucros: TTM do S&P (Shiller) e lucros corporativos BEA (CPATAX)."""
    validos = [r for r in registro if r[3]]
    if not validos:
        return None
    mes, _, _, lucro, _, _ = validos[-1]
    mapa = {r[0]: r[3] for r in validos}
    ano_atras = dt.date(mes.year - 1, mes.month, 1)
    yoy = None
    if ano_atras in mapa and mapa[ano_atras]:
        yoy = (lucro / mapa[ano_atras] - 1) * 100
    saida = {
        "sp_ttm_usd": S.arred(lucro, 4),
        "sp_ttm_data": mes.isoformat(),
        "sp_yoy_pct": S.arred(yoy, 2),
    }
    cp = S.ate(cpatax, ref)
    gp = S.ate(gdp, ref)
    if cp:
        data_cp, valor_cp = cp[-1]
        saida["bea_cpatax_usd_bi"] = S.arred(valor_cp, 3)
        saida["bea_cpatax_data"] = data_cp.isoformat()
        mapa_cp = dict(cp)
        base = mapa_cp.get(dt.date(data_cp.year - 1, data_cp.month, 1))
        saida["bea_cpatax_yoy_pct"] = (
            S.arred((valor_cp / base - 1) * 100, 2) if base else None)
        if gp:
            mapa_gp = dict(gp)
            gdp_na_data = mapa_gp.get(data_cp)
            if gdp_na_data:
                pct = valor_cp / gdp_na_data * 100
                historico = [c / mapa_gp[d] * 100 for d, c in cp if d in mapa_gp]
                saida["lucros_pib_pct"] = S.arred(pct, 2)
                saida["lucros_pib_data"] = data_cp.isoformat()
                saida["lucros_pib_percentil"] = S.arred(
                    S.percentil_expansivo(historico, pct), 1)
    return saida


def serie_pe_ndx_mensal(lucro_serie, mktcap_serie):
    """P/E mensal do Nasdaq-100: valor de mercado / lucro TTM agregado."""
    lucros_map = dict(lucro_serie)
    return [(d, m / lucros_map[d]) for d, m in mktcap_serie
            if d in lucros_map and lucros_map[d] > 0]


def bandas_ndx(lucro_serie, mktcap_serie, ndx_serie, ref):
    """Bandas do Nasdaq-100, espelho das bandas do S&P.

    P/E mensal = Σ valor de mercado / Σ lucro TTM dos constituintes
    (agregação EDGAR; ver conector). Bandas = p25/mediana/p75 dos
    últimos 120 meses do P/E mensal. O P/E atual escala o último mês
    pelo movimento do índice desde o fim do mês (o lucro não muda no
    meio do mês) — piso/típico/teto em preço via EPS implícito atual.
    """
    pe_mensal = serie_pe_ndx_mensal(lucro_serie, mktcap_serie)
    ndx_r = S.ate(ndx_serie, ref)
    if not pe_mensal or not ndx_r:
        return None
    janela = pe_mensal[-120:]
    valores = [v for _, v in janela]
    p25 = S.quantil(valores, 0.25)
    mediana = S.quantil(valores, 0.5)
    p75 = S.quantil(valores, 0.75)
    data_mes, pe_mes = pe_mensal[-1]
    preco_mes = None
    for d, v in ndx_r:
        if d <= data_mes:
            preco_mes = v
    preco, data_preco = ndx_r[-1][1], ndx_r[-1][0]
    pe_atual = pe_mes * (preco / preco_mes) if preco_mes else pe_mes
    eps = preco / pe_atual if pe_atual else None
    piso = p25 * eps if eps else None
    tipico = mediana * eps if eps else None
    teto = p75 * eps if eps else None
    if piso is not None and preco < piso:
        posicao = "abaixo do piso"
    elif teto is not None and preco > teto:
        posicao = "acima do teto"
    else:
        posicao = "dentro da banda"
    return {
        "pe_atual": S.arred(pe_atual, 2),
        "data": data_preco.isoformat(),
        "preco": S.arred(preco, 2),
        "piso_preco": S.arred(piso, 2),
        "teto_preco": S.arred(teto, 2),
        "tipico_preco": S.arred(tipico, 2),
        "pe_p25": S.arred(p25, 2),
        "pe_p75": S.arred(p75, 2),
        "pe_mediana": S.arred(mediana, 2),
        "posicao": posicao,
        "desde": janela[0][0].isoformat(),
        "janela": "últimos 120 meses do P/E mensal agregado (EDGAR)",
    }


def divergencia_ndx_cape(bandas, cape, cape_percentil):
    """Texto da divergência NDX (lucro recente) × CAPE (lucro de 10a)."""
    if not bandas or cape is None:
        return None
    texto = (
        f"O Nasdaq 100 negocia a {S.fmt_pt(bandas['pe_atual'], 1)}x o lucro "
        f"trailing — {bandas['posicao']} de 10 anos (piso em "
        f"{S.fmt_pt(bandas['pe_p25'], 1)}x) — enquanto o S&P 500 marca CAPE "
        f"de {S.fmt_pt(cape)} (percentil {S.fmt_pt(cape_percentil, 1)}): "
        "\"barato\" no lucro recente, \"caro\" no lucro médio de 10 anos. As "
        "duas leituras são verdadeiras; a diferença é que o lucro recente "
        "do Nasdaq cresceu rápido (ciclo de capex de IA) e o CAPE, por "
        "construção, demora a reconhecê-lo.")
    return {
        "ndx_pe": bandas["pe_atual"], "ndx_piso_pe": bandas["pe_p25"],
        "ndx_posicao": bandas["posicao"], "cape": S.arred(cape, 4),
        "cape_percentil": S.arred(cape_percentil, 1), "texto": texto,
    }
