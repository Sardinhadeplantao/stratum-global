# -*- coding: utf-8 -*-
"""Paridade do núcleo contra a produção (fechamento 30/11/2026).

Valores de referência: snapshot 274 do painel atual, coletado em
01/12/2026. Tolerância: valores derivados de insumos idênticos batem na
casa exibida; divergências conhecidas (janela OAS do FRED, 0,1 em alguns
percentis) estão marcadas e explicadas no relatório da Fase 1.
"""
import datetime as dt

import pytest

from painel.domain import (atribuicao as ATR, credito as CRED,
                           fedwatch as FW, frescor as FRE, macro as MAC,
                           niveis as NIV, placar as PLA, series as S,
                           termometros as TER, valuation as VAL,
                           volatilidade as VOL)
from painel_fx import COLETA, REF, registro_shiller, series, strip_zq  # noqa: F401 (fixtures)


def aprox(valor, esperado, tol=0.05):
    assert valor is not None, "valor n/d inesperado"
    assert abs(valor - esperado) <= tol, f"{valor} != {esperado} (tol {tol})"


# ---------- preços e família de volatilidade ----------

def test_spx_e_mm200(series):
    spx = S.ate(series["spx"], REF)
    aprox(spx[-1][1], 7344.73, 0.01)
    aprox(S.media_movel(spx, 200), 7356.83, 0.01)
    aprox(S.variacao_pct(spx, 1), 0.65, 0.01)


def test_familia_valores_e_percentis(series):
    esperado = {
        "vix": (21.96, 72.0), "vxn": (30.46, 89.5), "rvx": (23.40, 58.9),
        "vxd": (18.54, 70.9), "vvix": (100.91, 72.5), "skew": (148.46, 95.4),
        "cor3m": (17.80, 10.5), "vixeq": (44.96, 94.8), "vix3m": (22.63, 69.4),
        "vix6m": (23.97, 67.2), "vix1d": (17.03, 66.8), "vix1y": (24.20, 62.8),
        "move": (94.37, 65.3),
    }
    for sid, (valor, pct) in esperado.items():
        r = VOL.resumo_indice(series[sid], REF)
        aprox(r["valor"], valor, 0.01)
        aprox(r["percentil"], pct, 0.05)
    # VIX9D: produção 83,6; CBOE dá 83,5 (uma observação de diferença)
    aprox(VOL.resumo_indice(series["vix9d"], REF)["percentil"], 83.6, 0.15)


def test_razao_vix_vix3m(series):
    r = VOL.resumo_indice(series["vix_vix3m"], REF)
    aprox(r["valor"], 0.9704, 0.0005)
    aprox(r["percentil"], 81.4, 0.15)  # produção 81,4; Yahoo/Yahoo 81,3


def test_spreads(series):
    _, detalhe = VOL.spreads(series, REF)
    aprox(detalhe["vxn_menos_vix"]["valor"], 8.50, 0.01)
    aprox(detalhe["vxn_menos_vix"]["percentil"], 98.0, 0.05)
    aprox(detalhe["rvx_menos_vix"]["valor"], 1.44, 0.01)
    aprox(detalhe["rvx_menos_vix"]["percentil"], 3.8, 0.05)
    aprox(detalhe["vxd_menos_vix"]["valor"], -3.42, 0.01)
    aprox(detalhe["vxd_menos_vix"]["percentil"], 6.5, 0.15)
    aprox(detalhe["vixeq_menos_vix"]["valor"], 23.00, 0.01)
    aprox(detalhe["vixeq_menos_vix"]["percentil"], 95.4, 0.15)


def test_dispersao(series):
    fam = VOL.familia(series, REF)
    d = VOL.dispersao(fam)
    aprox(d["amplitude_pp"], 30.6, 0.05)


def test_curva_vol(series):
    c = VOL.curva_vol(series, REF)
    valores = {p["tenor"]: p["valor"] for p in c["pontos"]}
    assert valores == {"1d": 17.03, "9d": 22.89, "1m": 21.96,
                       "3m": 22.63, "6m": 23.97, "1a": 24.20}
    aprox(c["front_menos_1y"], -1.31, 0.01)
    aprox(c["front_1y_percentil"], 85.5, 0.3)
    aprox(c["vix_menos_vix3m"], -0.67, 0.01)
    assert c["forma"] == "mista"


def test_vrp(series):
    v = VOL.vrp(series["spx"], series["vix"], REF)
    aprox(v["rv21"], 31.81, 0.01)
    aprox(v["rv10"], 36.27, 0.01)
    aprox(v["vrp"], -9.85, 0.01)
    aprox(v["vrp_z"], -2.87, 0.02)          # produção −2,87; novo −2,86
    aprox(v["vrp_percentil"], 1.3, 0.05)
    aprox(v["exposicao_vol_target_pct"], 31.4, 0.05)
    aprox(v["rv21_ha_5s"], 25.86, 0.01)


def test_fx_vol(series):
    composto, pares = VOL.fx_vol(
        {"eurusd": series["eurusd"], "usdjpy": series["usdjpy"],
         "gbpusd": series["gbpusd"]}, REF)
    aprox(pares["eurusd"]["valor_pct"], 5.66, 0.02)
    aprox(pares["usdjpy"]["valor_pct"], 4.51, 0.02)
    aprox(pares["gbpusd"]["valor_pct"], 5.83, 0.02)
    aprox(composto["valor_pct"], 5.33, 0.02)
    aprox(composto["percentil"], 22.2, 0.5)
    aprox(composto["mediana_pct"], 6.77, 0.1)


# ---------- termômetros, atribuição, placar ----------

def test_termometros(series):
    v1, v2, det = TER.termometro_v1_v2(series, REF)
    aprox(v1, 60.8, 0.05)
    aprox(v2, 57.4, 0.05)
    aprox(det["divergencia"], 3.4, 0.05)
    comp = det["componentes"]
    aprox(comp["vix"], 72.4, 0.05)
    aprox(comp["vvix"], 72.4, 0.15)
    aprox(comp["move"], 67.0, 0.35)
    aprox(comp["cor3m"], 11.0, 0.05)
    aprox(comp["vix_vix3m"], 81.3, 0.05)
    aprox(comp["skew"], 91.4, 0.15)
    aprox(comp["baa10y"], 6.0, 0.05)
    v3 = TER.termometro_v3(series, REF)
    aprox(v3["valor"], 59.2, 0.15)
    aprox(v3["subscores"]["vol_acoes"], 74.3, 0.05)
    aprox(v3["subscores"]["vol_vol"], 69.7, 0.15)
    aprox(v3["subscores"]["vol_bonds"], 74.0, 0.25)
    aprox(v3["subscores"]["correlacao"], 12.8, 0.05)
    aprox(v3["subscores"]["cauda"], 90.1, 0.05)
    aprox(v3["subscores"]["credito"], 6.5, 0.05)
    aprox(v3["subscores"]["estrutura"], 86.6, 0.05)
    aprox(v3["gap_vol_credito"], 67.8, 0.15)


def test_atribuicao(series):
    cred = CRED.bloco_credito(series, REF)
    atr = ATR.atribuicao(series, CRED.percentis_atribuicao(
        cred, cred["hy_oas"]["janela"]), REF)
    scores = {f["id"]: f["score"] for f in atr["fontes"]}
    aprox(scores["tech"], 89.5, 0.05)
    aprox(scores["panico"], 77.0, 0.15)
    aprox(scores["acoes_ex_tech"], 67.3, 0.05)
    aprox(scores["bonds"], 65.3, 0.05)
    aprox(scores["correlacao_cauda"], 53.0, 0.05)
    # crédito diverge pela janela OAS (FRED 3 anos × Equibles 2020+):
    # produção 45; novo ~58 — divergência declarada no relatório
    assert atr["tech_led"] is True
    assert atr["sistemico"] is False
    assert atr["fontes"][0]["id"] == "tech"


def test_placar(series):
    series2 = dict(series)
    series2["us10y"] = MAC.mesclar_yield(series["dgs10"], series["tnx"])
    series2["curva_10y2y"] = S.diferenca(series2["us10y"], series["dgs2"])
    pl = PLA.placar(series2, REF)
    assert pl["placar_piora"] == 3
    assert pl["placar_melhora"] == 3
    assert pl["classificacao"] == "Estável / Melhora (Risco Baixo)"
    status = {i["id"]: i["status"] for i in pl["indicadores"]}
    assert status == {
        "vix": "Neutro", "vvix": "Melhora", "move": "Neutro", "dxy": "Piora",
        "put_call": "Neutro", "cor3m": "Neutro", "vix_vix3m": "Melhora",
        "curva": "Piora", "vxn_vix": "Neutro", "rvx_vix": "Neutro",
        "spx_trend": "Piora", "hyg_tlt": "Melhora",
    }
    curva = next(i for i in pl["indicadores"] if i["id"] == "curva")
    aprox(curva["valor"], 0.246, 0.001)
    aprox(curva["var_5s"], -0.046, 0.001)


def test_placar_26_11(series):
    """Snapshot 229 (refDate 26/11/2026, Thanksgiving): 5P / 3M / 4N."""
    series2 = dict(series)
    series2["us10y"] = MAC.mesclar_yield(series["dgs10"], series["tnx"])
    series2["curva_10y2y"] = S.diferenca(series2["us10y"], series["dgs2"])
    pl = PLA.placar(series2, dt.date(2026, 11, 26))
    status = {i["id"]: i["status"] for i in pl["indicadores"]}
    assert status == {
        "vix": "Piora", "vvix": "Melhora", "move": "Neutro", "dxy": "Melhora",
        "put_call": "Neutro", "cor3m": "Neutro", "vix_vix3m": "Piora",
        "curva": "Piora", "vxn_vix": "Neutro", "rvx_vix": "Melhora",
        "spx_trend": "Piora", "hyg_tlt": "Piora",
    }, status
    assert pl["placar_piora"] == 5
    assert pl["placar_melhora"] == 3
    assert pl["classificacao"] == "Deterioração (Risco Moderado)"


# ---------- crédito ----------

def test_credito_valores(series):
    cred = CRED.bloco_credito(series, REF)
    aprox(cred["hy_oas"]["valor"], 3.68, 0.01)
    aprox(cred["ccc_oas"]["valor"], 14.09, 0.01)
    aprox(cred["ig_oas"]["valor"], 0.97, 0.01)
    aprox(cred["spread_hy_ig"]["valor"], 2.71, 0.01)
    aprox(cred["ccc_oas"]["pico"], 14.17, 0.01)
    assert cred["ccc_oas"]["pico_data"] == "2026-11-25"
    assert cred["hy_oas"]["data"] == "2026-11-27"
    # percentis/mediana/pico de HY e IG divergem pela janela (FRED 3 anos
    # × Equibles 2020+ na produção) — valores declarados no relatório
    aprox(cred["hy_ig_5s"]["hy_var_bp"], -8, 1)
    aprox(cred["hy_ig_5s"]["ig_var_bp"], -1, 1)
    vol = cred["vol_realizada"]
    aprox(vol["hy_oas"]["valor_bp"], 154, 1)
    aprox(vol["hyg"]["valor_pct"], 4.8, 0.05)
    aprox(vol["hyg"]["percentil"], 37.6, 0.05)
    aprox(vol["hyg"]["mediana_pct"], 5.7, 0.15)


def test_baa_e_inadimplencia(series):
    baa = VOL.resumo_indice(series["baa10y"], REF)
    aprox(baa["valor"], 1.56, 0.01)
    aprox(baa["percentil"], 10.4, 0.05)
    inad = S.ate(series["inadimplencia"], REF)
    aprox(inad[-1][1], 1.42, 0.01)
    assert inad[-1][0] == dt.date(2026, 4, 1)


# ---------- juros & macro ----------

def test_premio_prazo(series):
    pp = MAC.premio_prazo(series["premio_prazo_10y"], REF)
    aprox(pp["valor"], 0.8888, 0.0001)
    assert pp["data"] == "2026-11-20"
    aprox(pp["percentil"], 57.2, 0.05)
    aprox(pp["var_5s_pp"], -0.098, 0.001)
    aprox(pp["var_1m_pp"], -0.11, 0.01)
    aprox(pp["pico_2026"]["valor"], 1.0965, 0.0001)
    assert pp["pico_2026"]["data"] == "2026-10-05"


def test_macro_breakevens_e_real(series):
    m = MAC.bloco_macro(series, REF)
    aprox(m["breakeven_10y"]["valor"], 2.15, 0.01)
    aprox(m["breakeven_10y"]["percentil"], 42.3, 0.05)
    aprox(m["breakeven_5y"]["valor"], 2.17, 0.01)
    aprox(m["breakeven_5y5y"]["valor"], 2.13, 0.01)
    aprox(m["breakeven_5y5y"]["percentil"], 29.0, 0.05)
    aprox(m["yield_real_10y"]["valor"], 2.79, 0.01)
    aprox(m["yield_real_10y"]["percentil"], 99.2, 0.05)
    aprox(m["nfci"]["valor"], -0.444, 0.001)
    aprox(m["nfci"]["percentil"], 44.9, 0.05)


def test_curva_juros(series):
    s2 = dict(series)
    s2["us10y"] = MAC.mesclar_yield(series["dgs10"], series["tnx"])
    s2["us5y"] = MAC.mesclar_yield(series["dgs5"], series["fvx"])
    s2["us30y"] = MAC.mesclar_yield(series["dgs30"], series["tyx"])
    s2["us3m"] = MAC.mesclar_yield(series["dgs3mo"], series["irx"])
    s2["curva_10y2y"] = S.diferenca(s2["us10y"], series["dgs2"])
    s2["curva_10y3m"] = S.diferenca(s2["us10y"], s2["us3m"])
    c = MAC.curva_juros(s2, REF)
    aprox(c["spread_10y_2y"]["valor"], 0.246, 0.001)
    aprox(c["spread_10y_2y"]["var_5s"], -0.046, 0.001)
    aprox(c["spread_10y_2y"]["var_1s"], 0.008, 0.002)
    p10 = next(p for p in c["pontos"] if p["tenor"] == "10y")
    aprox(p10["valor"], 4.923, 0.001)
    assert p10["data"] == "2026-11-30"


def test_inflacao(series):
    infl = MAC.bloco_inflacao(series, REF)
    cpi = infl["cpi"]
    assert cpi["data"] == "2026-10-01"
    aprox(cpi["mom"], 0.35, 0.01)
    aprox(cpi["anual_3m"], 5.72, 0.05)
    aprox(cpi["anual_6m"], 3.07, 0.05)
    assert cpi["yoy_estimado"] is True
    aprox(cpi["yoy"], 3.95, 0.05)
    aprox(infl["ultimo_yoy_oficial"]["yoy"], 3.72, 0.01)
    assert infl["ultimo_yoy_oficial"]["data"] == "2026-09-01"
    aprox(infl["cpi_nucleo"]["yoy"], 2.77, 0.05)
    aprox(infl["pce"]["yoy"], 3.84, 0.01)
    aprox(infl["pce_nucleo"]["yoy"], 3.26, 0.01)
    aprox(infl["ppi"]["yoy"], 6.52, 0.05)


# ---------- FedWatch ----------

def test_fedwatch_kuttner(series, strip_zq):
    effr = S.ate(series["effr"], REF)[-1][1]
    cme = FW.fedwatch(strip_zq, 3.75, 4.00, effr, dt.date(2026, 12, 1))
    assert cme["reuniao_data"] == "2026-12-09"
    assert cme["contrato_mes"] == "ZQZ6"
    assert cme["contrato_anterior"] == "ZQX6"
    aprox(cme["taxa_pre"], 3.882, 0.001)
    aprox(cme["taxa_mes"], 4.075, 0.001)
    aprox(cme["taxa_pos"], 4.154, 0.001)
    aprox(cme["p_alta_25"], 88.4, 0.05)
    aprox(cme["p_alta_50"], 11.6, 0.05)
    assert cme["faixa_atual_bps"] == "375-400"


def test_fedwatch_sem_contrato_anterior(strip_zq):
    """Sem o contrato do mês anterior não há Kuttner (bug de 01/12)."""
    strip = {k: v for k, v in strip_zq.items() if k != (2026, 11)}
    assert FW.fedwatch(strip, 3.75, 4.00, 3.88, dt.date(2026, 12, 1)) is None


# ---------- valuation ----------

def test_valuation(series, registro_shiller):
    val = VAL.bloco_valuation(registro_shiller, series["spx"],
                              series["real10y"], None, REF)
    aprox(val["pe"]["valor"], 24.8537, 0.0005)
    aprox(val["pe"]["percentil"], 92.0, 0.05)
    aprox(val["cape"]["valor"], 38.0631, 0.0005)
    aprox(val["cape"]["percentil"], 97.7, 0.15)
    aprox(val["dividend_yield"]["valor"], 1.1163, 0.0005)
    aprox(val["dividend_yield"]["percentil"], 0.4, 0.05)
    aprox(val["earnings_ttm"]["valor"], 295.5184, 0.0005)
    aprox(val["earnings_ttm"]["percentil"], 100.0, 0.05)
    erp = val["erp"]
    aprox(erp["ey_ttm_pct"], 4.02, 0.01)
    aprox(erp["erp_ttm_pp"], 1.23, 0.01)
    aprox(erp["ey_cape_pct"], 2.63, 0.01)
    aprox(erp["erp_cape_pp"], -0.16, 0.01)
    aprox(erp["juro_real_10y"], 2.79, 0.01)
    assert val["fonte_status"]["lucro_mes"] == "2026-09"
    assert val["fonte_status"]["ps_congelado"] is True


def test_cape_mensal_reproduz_oficial(registro_shiller):
    cape = dict(VAL.serie_cape_mensal(registro_shiller))
    aprox(cape[dt.date(2026, 9, 1)], 40.27, 0.01)
    # conferência em vários meses contra a coluna oficial
    for d, p, div, e, cpi, oficial in registro_shiller:
        if oficial and d in cape and d >= dt.date(1990, 1, 1):
            assert abs(cape[d] - oficial) < 0.01, (d, cape[d], oficial)


def test_bandas(series, registro_shiller):
    b = VAL.bandas_sp(registro_shiller, 295.5184, 7344.73, REF)
    aprox(b["pe_p25"], 22.64, 0.01)
    aprox(b["pe_mediana"], 24.13, 0.01)
    aprox(b["pe_p75"], 27.75, 0.01)
    aprox(b["piso_preco"], 6690.55, 0.5)
    aprox(b["tipico_preco"], 7129.98, 0.5)
    aprox(b["teto_preco"], 8200.32, 0.5)
    assert b["posicao"] == "dentro da banda"


def test_decomposicao(series, registro_shiller):
    d = VAL.decomposicao(registro_shiller, series["spx"], REF)
    assert d["topo_data"] == "2026-10-06"
    aprox(d["topo_preco"], 7818.93, 0.01)
    aprox(d["var_preco_pct"], -6.06, 0.01)
    aprox(d["var_lucro_pct"], -1.91, 0.01)
    aprox(d["var_multiplo_pct"], -4.23, 0.01)
    aprox(d["pe_topo"], 25.9524, 0.0005)
    aprox(d["pe_atual"], 24.8537, 0.0005)
    aprox(d["pe_inicio_mes"], 25.5192, 0.0005)
    assert d["pe_inicio_mes_data"] == "2026-11-02"
    aprox(d["var_pe_mes_pct"], -2.61, 0.01)
    assert d["lucro_em_maxima"] is True
    assert "já cai" in d["leitura"]


def test_lucros(series, registro_shiller):
    l = VAL.lucros(registro_shiller, series["cpatax"], series["gdp"], REF)
    aprox(l["sp_ttm_usd"], 295.5184, 0.001)
    assert l["sp_ttm_data"] == "2026-09-01"
    # produção 25,52 usa vintage anterior do lucro de set/2025 (235,43);
    # o arquivo atual traz 235,25 → 25,62 (divergência de vintage)
    aprox(l["sp_yoy_pct"], 25.52, 0.15)
    aprox(l["bea_cpatax_usd_bi"], 4026.156, 0.01)
    aprox(l["bea_cpatax_yoy_pct"], 18.34, 0.05)
    aprox(l["lucros_pib_pct"], 12.18, 0.05)
    aprox(l["lucros_pib_percentil"], 100.0, 0.05)


# ---------- níveis e frescor ----------

def test_niveis(series):
    niv = {n["id"]: n for n in NIV.bloco_niveis(series, REF)}
    aprox(niv["spx_6845"]["distancia_pct"], 7.3, 0.05)
    aprox(niv["nvda_126"]["distancia_pct"], 21.1, 0.15)
    aprox(niv["nvda_90"]["distancia_pct"], 69.5, 0.15)
    aprox(niv["hy_40"]["distancia_pct"], -8.0, 0.05)
    aprox(niv["vix_35"]["distancia_pct"], -37.3, 0.05)
    aprox(niv["vix_40"]["distancia_pct"], -45.1, 0.05)
    aprox(niv["move_120"]["distancia_pct"], -21.4, 0.05)
    assert all(n["atingido"] is False for n in niv.values())


def test_frescor():
    datas = {
        "termometro": REF, "volatilidade": REF, "curva_vol": REF,
        "fx_vol": REF, "vrp": REF, "credito": dt.date(2026, 11, 27),
        "fed_probs": dt.date(2026, 12, 1), "juros_curva": REF,
        "funding": REF, "premio_prazo": dt.date(2026, 11, 20),
        "valuacao": REF, "valuacao_ps": dt.date(2026, 11, 20),
        "bandas_sp": REF, "inflacao": dt.date(2026, 10, 1),
        "breakevens": REF, "pib": dt.date(2026, 7, 1),
        "sahm": dt.date(2026, 10, 1), "trabalho": dt.date(2026, 10, 1),
        "claims": dt.date(2026, 11, 21), "niveis": REF,
    }
    selo = FRE.selo(datas, dt.date(2026, 12, 1))
    status = {b["id"]: b["status"] for b in selo}
    esperado = {
        "termometro": "verde", "volatilidade": "verde", "curva_vol": "verde",
        "fx_vol": "verde", "vrp": "verde", "credito": "ambar",
        "fed_probs": "verde", "juros_curva": "verde", "funding": "verde",
        "premio_prazo": "ambar", "valuacao": "verde",
        "valuacao_ps": "vermelho", "bandas_sp": "verde", "inflacao": "verde",
        "breakevens": "verde", "pib": "verde", "sahm": "verde",
        "trabalho": "verde", "claims": "ambar", "niveis": "verde",
    }
    for bid, st in esperado.items():
        assert status[bid] == st, (bid, status[bid], st)
    lags = {b["id"]: b["lag_real_dias"] for b in selo}
    assert lags["credito"] == 2
    assert lags["premio_prazo"] == 7
    assert lags["claims"] == 7
    assert lags["inflacao"] == 43
    assert lags["pib"] == 109
    # Fase 2: todos os 38 blocos implementados — sem data, vermelho
    # (nunca "pendente" fingido nem verde sem dado).
    assert status["fear_greed"] == "vermelho"
    assert status["ici"] == "vermelho"
    assert "pendente" not in status.values()


def test_frescor_fase2():
    """Datas dos 18 blocos da Fase 2 em 01/12/2026 × selo de produção."""
    datas = {
        "fear_greed": REF, "expectativas": dt.date(2026, 11, 1),
        "recessao_profunda": dt.date(2026, 10, 1),
        "gdpnow": dt.date(2026, 12, 1),
        "trabalho_amplo": dt.date(2026, 10, 1),
        "consumo": dt.date(2026, 10, 1),
        "habitacao": dt.date(2026, 10, 1),
        "liquidez": dt.date(2026, 11, 25),
        "fiscal": dt.date(2026, 4, 1),
        "credito_bancario": dt.date(2026, 11, 18),
        "m2": dt.date(2026, 10, 1),
        "case_shiller": dt.date(2026, 9, 1),
        "liqn": dt.date(2026, 11, 27),
        "rrg": REF, "internos": REF, "breadth": REF, "cross_asset": REF,
        "ici": None,
    }
    selo = FRE.selo(datas, dt.date(2026, 12, 1))
    status = {b["id"]: b["status"] for b in selo}
    esperado = {
        "fear_greed": "verde", "expectativas": "verde",
        "recessao_profunda": "verde", "gdpnow": "verde",
        "trabalho_amplo": "verde", "consumo": "verde",
        "habitacao": "verde", "fiscal": "ambar",
        "credito_bancario": "ambar", "m2": "verde",
        "case_shiller": "ambar", "liqn": "ambar", "rrg": "verde",
        "internos": "verde", "breadth": "verde", "cross_asset": "verde",
        "ici": "vermelho",
        # liquidez: produção marca âmbar com data 20/11; aqui a data é a
        # quarta do H.4.1 (25/11, WALCL) → verde. Divergência declarada.
        "liquidez": "verde",
    }
    for bid, st in esperado.items():
        assert status[bid] == st, (bid, status[bid], st)
