# -*- coding: utf-8 -*-
"""Lista única das séries do painel (escopo por lista, critério escrito).

Cada série tem id próprio prefixado `painel_` na tabela `observacao` do
Stratum. Critério de inclusão: série necessária a um bloco do núcleo
(Fase 1) com fonte pública gratuita e histórico baixável. Série nova só
entra com bloco que a consuma e entrada no selo de frescor.
"""
import datetime as dt

DESDE_PADRAO = dt.date(1990, 1, 1)


def _cboe(sid, indice, nome):
    return {"id": f"painel_{sid}", "chave": sid, "nome": nome,
            "fonte": "cboe", "simbolo": indice, "frequencia": "diaria"}


def _yahoo(sid, simbolo, nome, desde=DESDE_PADRAO):
    return {"id": f"painel_{sid}", "chave": sid, "nome": nome,
            "fonte": "yahoo", "simbolo": simbolo, "frequencia": "diaria",
            "desde": desde}


def _fred(sid, fred_id, nome, frequencia="diaria", desde=dt.date(1986, 1, 1)):
    return {"id": f"painel_{sid}", "chave": sid, "nome": nome,
            "fonte": "fred", "simbolo": fred_id, "frequencia": frequencia,
            "desde": desde}


SERIES = [
    # Yahoo — VIX, VIX3M e VVIX (histórico mais longo que o CSV da CBOE:
    # VIX3M desde 2006 e VVIX desde 2007; é a rota do painel atual)
    _yahoo("vix", "^VIX", "VIX (S&P 500)"),
    _yahoo("vix3m", "^VIX3M", "VIX 3 meses"),
    _yahoo("vvix", "^VVIX", "VVIX (vol do VIX)"),
    # CBOE — demais índices de volatilidade (CSV público, histórico completo)
    _cboe("vix6m", "VIX6M", "VIX 6 meses"),
    _cboe("vix9d", "VIX9D", "VIX 9 dias"),
    _cboe("vix1d", "VIX1D", "VIX 1 dia"),
    _cboe("vix1y", "VIX1Y", "VIX 1 ano"),
    _cboe("cor3m", "COR3M", "Correlação implícita 3m"),
    _cboe("rvx", "RVX", "RVX (Russell 2000)"),
    _cboe("vxn", "VXN", "VXN (Nasdaq-100)"),
    _cboe("vxd", "VXD", "VXD (Dow Jones)"),
    _cboe("skew", "SKEW", "SKEW (cauda)"),
    _cboe("vixeq", "VIXEQ", "VIXEQ (ações do S&P 500)"),
    # Yahoo — preços e futuros
    _yahoo("spx", "^GSPC", "S&P 500"),
    _yahoo("move", "^MOVE", "MOVE (vol de bonds)"),
    _yahoo("dxy", "DX-Y.NYB", "DXY (dólar)"),
    _yahoo("hyg", "HYG", "HYG (ETF high yield)"),
    _yahoo("tlt", "TLT", "TLT (ETF Treasuries longos)"),
    _yahoo("nvda", "NVDA", "NVDA"),
    _yahoo("eurusd", "EURUSD=X", "EUR/USD"),
    _yahoo("usdjpy", "USDJPY=X", "USD/JPY"),
    _yahoo("gbpusd", "GBPUSD=X", "GBP/USD"),
    _yahoo("tnx", "^TNX", "Tesouro 10 anos (Yahoo)"),
    _yahoo("fvx", "^FVX", "Tesouro 5 anos (Yahoo)"),
    _yahoo("tyx", "^TYX", "Tesouro 30 anos (Yahoo)"),
    _yahoo("irx", "^IRX", "Tesouro 3 meses (Yahoo)"),
    # FRED — juros, crédito, macro
    _fred("baa10y", "BAA10Y", "Spread Baa − 10a"),
    _fred("premio_prazo_10y", "THREEFYTP10", "Prêmio de prazo 10a (Kim-Wright)"),
    _fred("real10y", "DFII10", "Juro real 10a (TIPS)"),
    _fred("hy_oas", "BAMLH0A0HYM2", "HY OAS (ICE BofA)"),
    _fred("ccc_oas", "BAMLH0A3HYC", "CCC OAS (ICE BofA)"),
    _fred("ig_oas", "BAMLC0A0CM", "IG OAS (ICE BofA)"),
    _fred("effr", "EFFR", "Fed funds efetivo"),
    _fred("sofr", "SOFR", "SOFR"),
    _fred("iorb", "IORB", "IORB"),
    _fred("dgs3mo", "DGS3MO", "Tesouro 3 meses"),
    _fred("dgs2", "DGS2", "Tesouro 2 anos"),
    _fred("dgs5", "DGS5", "Tesouro 5 anos"),
    _fred("dgs10", "DGS10", "Tesouro 10 anos"),
    _fred("dgs30", "DGS30", "Tesouro 30 anos"),
    _fred("t10yie", "T10YIE", "Breakeven 10a"),
    _fred("t5yie", "T5YIE", "Breakeven 5a"),
    _fred("t5yifr", "T5YIFR", "Breakeven 5a5a"),
    _fred("dfedtaru", "DFEDTARU", "Teto da faixa do Fed funds"),
    _fred("dfedtarl", "DFEDTARL", "Piso da faixa do Fed funds"),
    _fred("nfci", "NFCI", "Condições financeiras (Chicago Fed)", "semanal",
          desde=dt.date(1971, 1, 1)),
    _fred("cpi", "CPIAUCSL", "CPI", "mensal"),
    _fred("cpi_core", "CPILFESL", "CPI núcleo", "mensal"),
    _fred("pce", "PCEPI", "PCE", "mensal"),
    _fred("pce_core", "PCEPILFE", "PCE núcleo", "mensal"),
    _fred("ppi", "PPIFIS", "PPI demanda final", "mensal"),
    _fred("ppi_commodities", "PPIACO", "PPI commodities", "mensal"),
    _fred("ppi_core", "WPSFD49116", "PPI núcleo", "mensal"),
    _fred("icsa", "ICSA", "Claims iniciais", "semanal"),
    _fred("ccsa", "CCSA", "Claims continuados", "semanal"),
    _fred("payems", "PAYEMS", "Payroll (mil)", "mensal"),
    _fred("unrate", "UNRATE", "Desemprego", "mensal"),
    _fred("u6rate", "U6RATE", "Desemprego amplo (U6)", "mensal"),
    _fred("sahm", "SAHMREALTIME", "Regra de Sahm", "mensal"),
    _fred("inadimplencia", "DRALACBS", "Inadimplência de empréstimos", "trimestral"),
    _fred("cpatax", "CPATAX", "Lucros corporativos BEA", "trimestral",
          desde=dt.date(1947, 1, 1)),
    _fred("gdp", "GDP", "PIB nominal", "trimestral",
          desde=dt.date(1947, 1, 1)),
]

# Registro Shiller: gravado como 5 séries mensais na mesma tabela.
SERIES_SHILLER = [
    {"id": "painel_shiller_preco", "chave": "shiller_preco", "coluna": 1,
     "nome": "Shiller — preço médio do mês", "fonte": "shiller",
     "frequencia": "mensal"},
    {"id": "painel_shiller_dividendo", "chave": "shiller_dividendo", "coluna": 2,
     "nome": "Shiller — dividendo", "fonte": "shiller", "frequencia": "mensal"},
    {"id": "painel_shiller_lucro", "chave": "shiller_lucro", "coluna": 3,
     "nome": "Shiller — lucro TTM", "fonte": "shiller", "frequencia": "mensal"},
    {"id": "painel_shiller_cpi", "chave": "shiller_cpi", "coluna": 4,
     "nome": "Shiller — CPI", "fonte": "shiller", "frequencia": "mensal"},
    {"id": "painel_shiller_cape", "chave": "shiller_cape", "coluna": 5,
     "nome": "Shiller — CAPE oficial (conferência)", "fonte": "shiller",
     "frequencia": "mensal"},
]

# Strip ZQ: um id por vencimento (painel_zq_2026_11 etc.), montado na rodada.
def id_zq(ano, mes):
    return f"painel_zq_{ano:04d}_{mes:02d}"


def por_chave():
    return {s["chave"]: s for s in SERIES + SERIES_SHILLER}
