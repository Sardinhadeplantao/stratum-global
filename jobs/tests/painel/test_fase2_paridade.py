# -*- coding: utf-8 -*-
"""Paridade da Fase 2 contra a produção (fechamento 30/11/2026).

Cada bloco é reproduzido a partir de fixtures reais (sem rede) e
conferido contra o payload de produção. Divergências conhecidas são
declaradas no teste com magnitude e motivo — nunca escondidas.
"""
import datetime as dt
import json

import pytest

from painel import snapshot as SNAP
from painel.connectors import constituintes as CONST, putcall
from painel.domain import (breadth as BR, cot_liqn_ici as CLI,
                           fear_greed as FG, macro2 as M2, recessao as REC,
                           rrg as RRG, series as S)

from painel_fx import COLETA, REF
from painel_fx2 import documentos2, series2  # noqa: F401 (fixtures)
from painel_fx import registro_shiller, series, strip_zq  # noqa: F401


def aprox(valor, esperado, tol):
    assert valor == pytest.approx(esperado, abs=tol), (valor, esperado)


@pytest.fixture(scope="session")
def snap2(series2, documentos2, registro_shiller, strip_zq):
    series = {k: v for k, v in series2.items() if not k.startswith("_")}
    # Shiller nas séries (mesmo caminho do teste ponta a ponta da Fase 1)
    from test_snapshot_db import _series_com_shiller
    series = _series_com_shiller(series, registro_shiller)
    return SNAP.montar_snapshot(series, strip_zq, COLETA,
                                documentos=documentos2)


# ---------------------------------------------------------------- breadth
def test_breadth_paridade(snap2):
    br = snap2["breadth"]
    aprox(br["acima_mm50"], 63.3, 0.6)
    aprox(br["acima_mm200"], 60.6, 0.6)
    aprox(br["var_5s_mm50"], 20.4, 0.8)
    aprox(br["var_5s_mm200"], 11.9, 0.8)
    assert br["n_mm50"] >= 495
    assert len(br["serie"]) == 122
    assert br["serie"][-1][0] == "2026-11-30"


def test_internos_paridade(snap2):
    int_ = snap2["internos"]
    assert int_["avancos"] == 192
    # Produção: 309 recuos em 502 papéis; contamos 503 símbolos (um
    # papel a mais com dado na nossa vintage) → 310. Δ1 papel declarado.
    assert int_["recuos"] == 310
    assert int_["inalteradas"] == 1
    aprox(int_["mcclellan"], 9.5, 1.5)
    assert int_["novas_maximas"] == 5
    assert int_["novas_minimas"] == 0
    aprox(int_["mm20"]["atual"], 55.2, 0.8)
    assert len(int_["mapa"]) >= 495
    assert int_["hindenburg"]["disparado"] is False
    aprox(int_["rsp_spy"]["razao"], 0.297, 0.002)
    aprox(int_["rsp_spy"]["var_21d_pct"], 3.85, 0.15)


def test_fear_greed_paridade(snap2):
    fg = snap2["fear_greed"]
    comps = {c["nome"]: c["valor"] for c in fg["componentes"]}
    aprox(comps["Momentum (SPX × MM125)"], 17.3, 0.4)
    aprox(comps["Stock Price Strength (máximas × mínimas 52s)"], 100, 0.1)
    aprox(comps["Breadth (McClellan)"], 54.8, 0.8)
    # Junk: produção 4,6 com HY de 27/11 (3,68 — o FRED ainda não tinha
    # publicado 30/11 às 13:32Z); nossa fixture (vintage posterior) traz
    # 30/11 = 3,60 → 5,6. Divergência de vintage declarada (Δ1,0).
    aprox(comps["Demanda por junk"], 5.6, 0.3)
    aprox(comps["Volatilidade (VIX × MM50)"], 18.5, 0.3)
    aprox(comps["Safe haven (ações − bonds, 20d)"], 22.1, 0.3)
    # Put/Call: produção 59,2; nosso percentil sobre o histórico CBOE
    # 2019–2026 dá 50,8 (a base histórica da produção não é pública —
    # divergência declarada de ~8,4 no componente, ~1,2 no total).
    aprox(comps["Put/Call"], 50.8, 0.3)
    assert fg["rotulo"] == "Medo"
    aprox(fg["valor"], 38.4, 0.5)


def test_putcall_paridade():
    valor, metodo = FG.putcall_componente(
        [(dt.date.fromisoformat(d), v) for d, v in
         json.load(open("tests/painel/fixtures/fase2/putcall.json"))], REF)
    assert metodo == "percentil histórico invertido"
    aprox(valor, 50.8, 0.3)


def test_putcall_parse():
    html = ('{"selectedDate":"2026-11-30","optionsData":{"x":1},'
            '"TOTAL PUT/CALL RATIO","value":"0.89"}')
    assert putcall.parse_pagina(html, REF) == 0.89
    assert putcall.parse_pagina(html, dt.date(2026, 11, 27)) is None
    assert putcall.parse_pagina('{"optionsData":null}', REF) is None


# ------------------------------------------------------------------- RRG
def test_rrg_paridade(snap2):
    semanal = {i["ticker"].lower(): i for i in snap2["rrg"]["semanal"]}
    aprox(semanal["xlb"]["rs_ratio"], 104.4, 1.0)
    aprox(semanal["xlb"]["rs_momentum"], 104.3, 1.0)
    diario = {i["ticker"].lower(): i for i in snap2["rrg"]["diario"]}
    aprox(diario["xlb"]["rs_ratio"], 101.2, 1.0)
    aprox(diario["xlb"]["rs_momentum"], 100.9, 1.0)
    assert len(snap2["rrg"]["semanal"]) == 11
    assert len(snap2["rrg_extras"]["semanal"]) == 2
    assert len(snap2["rrg_cross"]["semanal"]) == 4


# ------------------------------------------------------------ cross-asset
def test_cross_asset_paridade(snap2):
    ca = snap2["cross_asset"]
    aprox(ca["cobre"]["valor"], 5.462, 0.01)
    aprox(ca["cobre"]["var_5s_pct"], -0.27, 0.1)
    aprox(ca["ouro"]["valor"], 3665.8, 1.0)
    aprox(ca["razao_ouro_cobre"]["valor"], 671, 3)
    aprox(ca["razao_ouro_cobre"]["percentil"], 94.2, 1.5)
    mom = {m["ativo"]: m["retorno_12_1m_pct"] for m in ca["momentum"]}
    aprox(mom["S&P 500"], 13.3, 0.4)
    aprox(mom["TLT (bonds 20a+)"], -10.1, 0.4)
    aprox(mom["Ouro"], -3.2, 0.4)
    aprox(mom["Dólar (DXY)"], 2.4, 0.4)
    aprox(mom["Bitcoin"], 6.1, 0.6)
    aprox(mom["Ethereum"], -1.0, 0.6)
    # Brent: produção 81,6; futuro BZ=F dá ~82,0 (divergência declarada)
    aprox(mom["Petróleo (Brent)"], 81.6, 0.8)


def test_correlacao_paridade(snap2):
    corr = snap2["correlacao"]
    aprox(corr["cor1m"]["valor"], 18.25, 0.05)
    aprox(corr["cor3m"]["valor"], 17.8, 0.05)
    aprox(corr["cor6m"]["valor"], 19.47, 0.05)
    aprox(corr["cor1y"]["valor"], 21.1, 0.05)
    aprox(corr["realizadas"]["spx_tlt"], -0.07, 0.03)
    aprox(corr["realizadas"]["spx_dxy"], 0.06, 0.03)
    aprox(corr["realizadas"]["spx_gold"], 0.56, 0.03)
    aprox(corr["realizadas"]["spx_btc"], 0.64, 0.03)


def test_contexto_paridade(snap2):
    ctx = snap2["contexto"]
    aprox(ctx["us10y"]["valor"], 4.923, 0.01)
    aprox(ctx["us10y"]["percentil"], 45.7, 1.0)
    aprox(ctx["spx"]["valor"], 7344.73, 0.1)
    aprox(ctx["btc"]["valor"], 59535.66, 5)
    aprox(ctx["nvda"]["valor"], 152.55, 0.05)
    # Produção: HY de 27/11 (FRED ainda não tinha 30/11 às 13:32Z);
    # nossa fixture traz 30/11 — vintage declarada.
    assert ctx["hy_oas"]["data"] == "2026-11-30"


# ------------------------------------------------------------------ macro
def test_macro2_trabalho(snap2):
    t = snap2["macro2"]["trabalho"]
    assert t["payrolls"]["valor_mil"] == 159293
    assert t["payrolls"]["var_mes_mil"] == 165
    assert t["payrolls"]["var_12m_mil"] == 885
    aprox(t["desemprego"]["valor"], 4.1, 0.05)
    # JOLTS: produção (01/12 13:32Z) tinha set/2026 = 7.523; o release
    # de 01/12 (15:00Z) trouxe out/2026 = 7.739 e revisou set p/ 7.525.
    # Nossa fixture é a vintage posterior — divergência de vintage.
    assert t["jolts"]["valor_mil"] == 7739
    assert t["jolts"]["data"] == "2026-10-01"
    aprox(t["quits"]["valor"], 2.1, 0.05)
    assert t["claims"]["iniciais"] == 189000
    assert t["claims"]["media_4s"] == 196000
    assert t["claims"]["continuos"] == 1697000


def test_macro2_consumo_habitacao(snap2):
    c = snap2["macro2"]["consumo"]
    assert c["varejo"]["valor_usd_mi"] == 748220
    aprox(c["varejo"]["mom_pct"], 0.21, 0.05)
    aprox(c["varejo"]["yoy_pct"], 6.82, 0.1)
    aprox(c["varejo"]["yoy_real_pct"], 2.87, 0.15)
    aprox(c["michigan"]["valor"], 48, 0.5)
    aprox(c["michigan"]["percentil"], 0.3, 0.3)
    h = snap2["macro2"]["habitacao"]
    assert h["starts"]["valor_mil"] == 1309
    aprox(h["starts"]["yoy_pct"], 2.83, 0.1)
    assert h["permits"]["valor_mil"] == 1297
    aprox(h["permits"]["yoy_pct"], -8.53, 0.2)
    aprox(h["mortgage"]["valor"], 7.21, 0.02)


def test_liquidez_fiscal_credito(snap2):
    liq = snap2["macro2"]["liquidez"]
    assert liq["balanco_fed_usd_mi"] == 6732044
    assert liq["tga_usd_mi"] == 902038
    # RRP: produção 0,242 bi; FRED/NY Fed oficiais de 25/11 = 0,300 bi
    # (operação RP 112526: US$ 300 mi). Vintage da produção — Δ58 mi
    # na líquida (0,001%). Usamos o número oficial corrente.
    aprox(liq["rrp_usd_bi"], 0.300, 0.001)
    assert liq["reservas_usd_mi"] == 2963667
    assert liq["liquida_usd_mi"] == 5829706
    assert liq["var_3m_usd_mi"] == 50232
    assert liq["var_12m_usd_mi"] == 182898
    assert liq["data"] == "2026-11-25"
    fis = snap2["v8"]["fiscal"]
    aprox(fis["divida_usd_tri"], 39.46, 0.05)
    aprox(fis["juros_anualizados_usd_tri"], 1.33, 0.05)
    aprox(fis["juros_pct_divida"], 3.37, 0.05)
    cb = snap2["v8"]["credito_bancario"]
    aprox(cb["sloos"]["valor"], 1.7, 0.1)
    aprox(cb["inadimplencia"]["valor"], 1.42, 0.02)
    aprox(cb["emprestimos_usd_bi"], 14267.27, 5)
    ta = snap2["v8"]["trabalho_amplo"]
    aprox(ta["u6"]["valor"], 7.9, 0.05)
    aprox(ta["gap_pp"], 3.8, 0.05)
    aprox(snap2["v8"]["m2"]["yoy_pct"], 5.89, 0.05)
    aprox(snap2["v8"]["case_shiller"]["valor"], 335.754, 0.01)
    aprox(snap2["v8"]["case_shiller"]["yoy_pct"], 2.09, 0.05)
    aprox(snap2["v8"]["wti"]["valor"], 82.4, 0.1)


def test_breakeven_decomp(snap2):
    d = snap2["macro2"]["breakeven_decomp"]
    aprox(d["p5"]["be"], 2.17, 0.03)
    aprox(d["p5"]["esperado"], 2.72, 0.05)
    aprox(d["p5"]["premio"], -0.55, 0.05)
    aprox(d["p10"]["be"], 2.15, 0.03)
    aprox(d["p10"]["esperado"], 2.67, 0.05)
    aprox(d["p10"]["premio"], -0.52, 0.05)
    aprox(d["um_ano"]["esperado"], 3.04, 0.05)
    aprox(d["um_ano"]["cpi_realizado"], 3.95, 0.05)
    aprox(d["um_ano"]["desinflacao_esperada"], -0.91, 0.1)


def test_inflacao_estendida(snap2):
    infl = snap2["inflacao"]
    comps = {c["id"]: c for c in infl["decomposicao"]["componentes"]}
    aprox(comps["energia"]["yoy"], 20.35, 0.1)
    aprox(comps["energia"]["contribuicao"], 1.56, 0.03)
    aprox(comps["shelter"]["yoy"], 3.41, 0.1)
    aprox(comps["shelter"]["contribuicao"], 1.20, 0.03)
    aprox(comps["alimentacao"]["contribuicao"], 0.38, 0.03)
    aprox(comps["bens_nucleo"]["yoy"], 0.84, 0.1)
    aprox(comps["outros_servicos"]["contribuicao"], 0.65, 0.05)
    rec = {c["id"]: c for c in infl["decomposicao"]["recortes"]}
    aprox(rec["transporte"]["yoy"], 8.04, 0.1)
    aprox(rec["saude"]["yoy"], 1.75, 0.1)
    aprox(rec["carros_usados"]["yoy"], -3.31, 0.1)
    assert rec["carros_usados"]["yoy_estimado"] is False
    sub = infl["subjacente"]
    aprox(sub["mediana"]["mom"], 0.30, 0.03)
    aprox(sub["mediana"]["media6m_anualizada"], 2.91, 0.05)
    aprox(sub["media_aparada"]["mom"], 0.37, 0.03)
    aprox(sub["media_aparada"]["media6m_anualizada"], 2.78, 0.05)
    linhas = {l["rotulo"]: l for l in infl["realizado_precificado"]["linhas"]}
    aprox(linhas["CPI cheio"]["gap"], 1.80, 0.1)
    aprox(linhas["PPI demanda final"]["gap"], 4.37, 0.15)
    div = infl["divergencia_cpi_be"]
    assert div["n_meses"] >= 280
    # "Atual" usa o BE diário corrente — o mesmo da tabela acima
    # (correção de 01/12/2026: antes o texto citava a média mensal
    # de outubro, 2,35, e a página mostrava dois gaps).
    aprox(div["atual"]["gap"], 1.80, 0.1)
    aprox(div["atual"]["be"], 2.15, 0.05)
    aprox(div["atual"]["be_mes_media"], 2.35, 0.05)
    assert div["atual"]["gap"] == linhas["CPI cheio"]["gap"]
    assert len(div["episodios"]) >= 6


# --------------------------------------------------------------- recessão
def test_recessao_classica(snap2):
    r = snap2["recessao"]
    aprox(r["sahm"]["valor"], 0.0, 0.05)
    aprox(r["sahm"]["media_3m"], 4.13, 0.05)
    assert r["sahm"]["sinaliza"] is False
    aprox(r["curva_3m10y"]["valor"], 0.776, 0.02)
    aprox(r["gdpnow"]["valor"], 2.9, 0.3)
    assert r["gdpnow"]["trimestre"] == "4º tri/26"
    aprox(r["indpro"]["valor"], 102.2421, 0.05)
    assert r["sinais_classicos"] == 0


def test_recessao_profunda(snap2):
    rp = snap2["recessao_profunda"]
    assert rp["total_indicadores"] == 27
    assert rp["sinais_total"] == 0
    aprox(rp["probabilidades"]["nyfed"]["valor"], 1.18, 0.3)
    camadas = {c["id"]: c for c in rp["camadas"]}
    assert camadas["leading"]["total"] == 6
    assert camadas["trabalho"]["total"] == 10
    assert camadas["coincidente"]["total"] == 9
    inds = {i["id"]: i for c in rp["camadas"] for i in c["indicadores"]}
    aprox(inds["curva_10y2y"]["valor"], 0.246, 0.01)
    aprox(inds["uempmean"]["valor"], 27.1, 0.3)
    aprox(inds["cfnai_ma3"]["valor"], -0.05, 0.03)
    aprox(inds["wei"]["valor"], 3.36, 0.2)
    aprox(inds["pib_qoq"]["valor"], 4.28, 0.2)
    assert len(rp["episodios"]["linhas"]) >= 14
    assert "stress de posicionamento" in rp["veredito"]


# -------------------------------------------------------------------- COT
def test_cot_paridade(snap2):
    cot = {c["mercado"]: c for c in snap2["cot"]}
    cons = cot["S&P 500 Consolidated - CHICAGO MERCANTILE EXCHANGE"]
    assert cons["liquido_nao_comercial"] == -33036
    assert cons["open_interest"] == 2213110
    assert cons["data"] == "2026-11-24"
    assert cot["E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE"]["liquido_nao_comercial"] == -52246
    assert cot["MICRO E-MINI S&P 500 INDEX - CHICAGO MERCANTILE EXCHANGE"]["liquido_nao_comercial"] == 192100
    assert cot["ADJUSTED INT RATE S&P 500 TOTL - CHICAGO MERCANTILE EXCHANGE"]["liquido_nao_comercial"] == 19191


def test_cot_nq_paridade(snap2):
    nq = snap2["cot_nq"]
    assert nq["data"] == "2026-11-24"
    assert nq["open_interest"] == 316859
    linhas = {l["categoria"]: l for l in nq["linhas"]}
    assert linhas["Dealers/intermediários"]["liquido_contratos"] == -106501
    aprox(linhas["Dealers/intermediários"]["liquido_usd_bi"], -57.6, 0.2)
    assert linhas["Gestores de ativos (asset managers)"]["liquido_contratos"] == 86470
    aprox(linhas["Gestores de ativos (asset managers)"]["liquido_usd_bi"], 46.8, 0.2)
    assert linhas["Alavancados (leveraged funds)"]["liquido_contratos"] == -8937
    assert linhas["Outros reportáveis"]["liquido_contratos"] == 2043
    # Não-reportáveis: produção 5.894 × arquivo CFTC 26.925 (divergência
    # declarada — as outras categorias batem exatamente com o arquivo).
    assert linhas["Não-reportáveis"]["liquido_contratos"] == 26925
    aprox(nq["ex_dealers_usd_bi"], 57.6, 0.2)
    assert nq["micro"] == {"gestores": 15892, "alavancados": 53611,
                           "dealers": 3265}


# ------------------------------------------------------------- EDGAR / NDX
def test_edgar_ttm_5_nomes():
    import json as _json
    edgar = _json.load(open("tests/painel/fixtures/fase2/edgar_ndx.json"))
    esperado = {"1045810": 226.256, "789019": 142.631, "320193": 132.175,
                "1018724": 134.779, "1730168": 38.265}
    for cik, ttm_esperado in esperado.items():
        tri = [(dt.date.fromisoformat(d), v, dt.date.fromisoformat(f))
               for d, v, f in edgar[cik]["trimestres"]]
        aprox(CONST.ttm_em(tri, REF) / 1e9, ttm_esperado, 0.01)


def test_parse_press_release_nvda():
    html = open("tests/painel/fixtures/fase2/"
                "edgar_NVDA_8K_Q3FY27_pressrelease.htm",
                encoding="utf-8", errors="replace").read()
    trimestre, ytd = CONST._parse_press_release(html)
    assert trimestre == 65287000000.0
    assert ytd == 183297000000.0


def test_ndx_bandas_paridade(snap2):
    v2 = snap2["valuacao2"]
    bandas = v2["ndx_bandas"]
    if bandas is None:
        pytest.skip("shares EDGAR indisponíveis na fixture (SEC bloqueou "
                    "este IP em 01/12/2026); a paridade NDX é provada na "
                    "rodada do GitHub Actions, que coleta ao vivo")
    # Produção: P/E 23,71 (âncora externa 23,9). Nossa agregação EDGAR
    # com TTM>0 e vintage por filed — tolerância declarada de 1,5.
    aprox(bandas["pe_atual"], 23.71, 1.5)
    aprox(bandas["preco"], 27065.43, 1.0)
    aprox(v2["ndx_lucros"]["ttm_bi"], 1252.2, 80)
    aprox(v2["ndx_estado"]["cobertura_pct"], 84.2, 6)


# ------------------------------------------------------------------- ICI
def test_ici_bloqueado_e_manual():
    bloco = CLI.bloco_ici(None, None)
    assert bloco["fonte_status"] == "bloqueado"
    assert bloco["automatico"] is None and bloco["manual"] is None
    manual = {"data": "2026-11-25",
              "categorias": {"acoes": 1000.0, "bonds": -500.0,
                             "hibridos": 100.0, "money_market": 2000.0},
              "fonte_nota": "teste"}
    bloco = CLI.bloco_ici(None, manual)
    assert bloco["fonte_status"] == "manual"
    assert bloco["manual"]["fluxos"]["saldo"] == 2600.0
    assert bloco["manual"]["fluxos"]["n_entradas"] == 3


def test_liqn_extrator():
    """Envelopes reais do MCP colhidos em 01/12/2026 (trading_date
    2026-11-30): regime implícito AI / Tech Momentum (53), recessão =
    confiança do regime recession em all_regimes (2)."""
    regime = json.load(open("tests/painel/fixtures/fase2/liqn_regime.json"))
    rotacao = json.load(open("tests/painel/fixtures/fase2/liqn_rotacao.json"))
    doc = {"ferramentas_usadas": {"regime": "get_macro_regime",
                                  "rotacao": "get_factor_rotation"},
           "respostas": {
               "regime": {"tool": "get_macro_regime", "dados": regime},
               "rotacao": {"tool": "get_factor_rotation", "dados": rotacao}}}
    bloco = CLI.bloco_liqn(doc, dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc))
    assert bloco["regime"] == "AI / Tech Momentum"
    assert bloco["regime_confianca"] == 53
    assert bloco["recessao_pct"] == 2.0
    assert bloco["trading_date"] == "2026-11-30"
    assert bloco["data_state"] == "fresh"
    assert "líderes" in bloco["rotacao"]


# ------------------------------------------------------- snapshot completo
def test_snapshot_fase2_completo(snap2):
    assert snap2["pendentes_fase2"] == []
    status = {b["id"]: b["status"] for b in snap2["frescor"]}
    assert "pendente" not in status.values()
    assert status["fear_greed"] == "verde"
    assert status["breadth"] == "verde"
    assert status["ici"] == "vermelho"
    assert status["liqn"] == "vermelho"  # sem documento na fixture
    assert snap2["catalogo"]
    assert snap2["boletim"]["itens"]
    fomc = [e for e in snap2["calendario"] if e["evento"] == "Decisão do FOMC (Fed)"]
    assert fomc and fomc[0]["data"] == "2026-12-09"
    json.dumps({k: v for k, v in snap2.items() if k != "_series_detalhe"})
    assert snap2["_series_detalhe"]
