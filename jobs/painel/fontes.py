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
    # Janela longa só para o percentil do cartão de contexto us10y
    # (produção: DGS10 desde 1962 → percentil 45,7 em 30/11/2026).
    _fred("dgs10_longo", "DGS10", "Tesouro 10 anos (histórico longo)",
          desde=dt.date(1962, 1, 1)),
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
    # --- Fase 2: macro, recessão, inflação decomposta, liquidez/fiscal ---
    _fred("t10y2y", "T10Y2Y", "Curva 10a−2a (FRED)"),
    _fred("t10y3m_hist", "T10Y3M", "Curva 10a−3m (FRED, histórico)"),
    _fred("recpro", "RECPROUSM156N", "Prob. de recessão NY Fed", "mensal"),
    _fred("gdpnow", "GDPNOW", "GDPNow (Atlanta Fed)", "trimestral"),
    _fred("gdpc1", "GDPC1", "PIB real (nível)", "trimestral",
          desde=dt.date(1947, 1, 1)),
    _fred("indpro", "INDPRO", "Produção industrial", "mensal"),
    _fred("cfnai", "CFNAI", "CFNAI (Chicago Fed)", "mensal"),
    _fred("cfnai_ma3", "CFNAIMA3", "CFNAI média 3m", "mensal"),
    _fred("wei", "WEI", "Weekly Economic Index", "semanal"),
    _fred("dspic96", "DSPIC96", "Renda real disponível", "mensal"),
    _fred("rrsfs", "RRSFS", "Varejo real", "mensal"),
    _fred("pcec96", "PCEC96", "PCE real", "mensal"),
    _fred("tcu", "TCU", "Utilização de capacidade", "mensal"),
    _fred("uempmean", "UEMPMEAN", "Duração média do desemprego", "mensal"),
    _fred("epop", "LNS12300060", "EPOP 25–54", "mensal"),
    _fred("jtsjol", "JTSJOL", "Vagas abertas (JOLTS)", "mensal"),
    _fred("jtsqur", "JTSQUR", "Quits (JOLTS)", "mensal"),
    _fred("jtshir", "JTSHIR", "Contratações (JOLTS)", "mensal"),
    _fred("rsafs", "RSAFS", "Varejo nominal", "mensal"),
    _fred("umcsent", "UMCSENT", "Confiança Michigan", "mensal"),
    _fred("houst", "HOUST", "Housing starts", "mensal"),
    _fred("permit", "PERMIT", "Alvarás de construção", "mensal"),
    _fred("mortgage30", "MORTGAGE30US", "Hipoteca 30a", "semanal"),
    _fred("walcl", "WALCL", "Balanço do Fed", "semanal"),
    _fred("tga", "WTREGEN", "TGA (conta do Tesouro)", "semanal"),
    _fred("rrp", "RRPONTSYD", "ON RRP", "diaria"),
    _fred("reservas", "WRESBAL", "Reservas bancárias", "semanal"),
    _fred("divida", "GFDEBTN", "Dívida federal bruta", "trimestral"),
    _fred("juros_fed", "A091RC1Q027SBEA", "Juros federais (anualizado)",
          "trimestral"),
    _fred("totll", "TOTLL", "Empréstimos bancários (H.8)", "semanal"),
    _fred("sloos", "DRTSCILM", "SLOOS C&I", "trimestral"),
    _fred("m2", "M2SL", "M2", "mensal"),
    _fred("case_shiller", "CSUSHPINSA", "Case-Shiller nacional (NSA)", "mensal"),
    _fred("expinf1y", "EXPINF1YR", "Inflação esperada 1a (Cleveland)", "mensal"),
    _fred("expinf5y", "EXPINF5YR", "Inflação esperada 5a (Cleveland)", "mensal"),
    _fred("expinf10y", "EXPINF10YR", "Inflação esperada 10a (Cleveland)", "mensal"),
    _fred("medcpi", "MEDCPIM094SFRBCLE", "CPI mediano — nível (Cleveland)", "mensal"),
    _fred("trim_cpi", "TRMMEANCPIM094SFRBCLE", "CPI média aparada 16% — nível (Cleveland)",
          "mensal"),
    # Componentes do CPI (decomposição; NSA/SA conforme o FRED publica)
    _fred("cpi_energia", "CPIENGSL", "CPI energia", "mensal"),
    _fred("cpi_shelter", "CUSR0000SAH1", "CPI shelter", "mensal"),
    _fred("cpi_oer", "CUSR0000SEHC", "CPI OER", "mensal"),
    _fred("cpi_aluguel", "CUSR0000SEHA", "CPI aluguel", "mensal"),
    _fred("cpi_alimentacao", "CPIFABSL", "CPI alimentação e bebidas", "mensal"),
    _fred("cpi_bens_nucleo", "CUSR0000SACL1E", "CPI bens ex-alim/energia",
          "mensal"),
    _fred("cpi_transporte", "CPITRNSL", "CPI transporte", "mensal"),
    _fred("cpi_saude", "CPIMEDSL", "CPI saúde", "mensal"),
    _fred("cpi_carros_novos", "CUSR0000SETA01", "CPI carros novos", "mensal"),
    _fred("cpi_carros_usados", "CUSR0000SETA02", "CPI carros usados", "mensal"),
    _fred("cpi_servicos", "CUSR0000SAS", "CPI serviços", "mensal"),
    _fred("cpi_bens", "CUSR0000SAC", "CPI bens (commodities)", "mensal"),
    # CBOE — correlação por tenor (Fase 2)
    _cboe("cor1m", "COR1M", "Correlação implícita 1m"),
    _cboe("cor6m", "COR6M", "Correlação implícita 6m"),
    _cboe("cor1y", "COR1Y", "Correlação implícita 1a"),
    # Yahoo — índices, setores, cross-asset e contexto (Fase 2)
    _yahoo("spy", "SPY", "SPY (S&P 500 ETF)"),
    _yahoo("rsp", "RSP", "RSP (S&P 500 equiponderado)"),
    _yahoo("qqq", "QQQ", "QQQ (Nasdaq-100 ETF)"),
    _yahoo("ndx", "^NDX", "Nasdaq-100"),
    _yahoo("soxx", "SOXX", "SOXX (semicondutores)"),
    _yahoo("gld", "GLD", "GLD (ouro ETF)"),
    _yahoo("xlb", "XLB", "XLB Materiais"),
    _yahoo("xlc", "XLC", "XLC Comunicação"),
    _yahoo("xle", "XLE", "XLE Energia"),
    _yahoo("xlf", "XLF", "XLF Financeiro"),
    _yahoo("xli", "XLI", "XLI Industrial"),
    _yahoo("xlk", "XLK", "XLK Tecnologia"),
    _yahoo("xlp", "XLP", "XLP Consumo básico"),
    _yahoo("xlre", "XLRE", "XLRE Imobiliário"),
    _yahoo("xlu", "XLU", "XLU Serviços públicos"),
    _yahoo("xlv", "XLV", "XLV Saúde"),
    _yahoo("xly", "XLY", "XLY Consumo discricionário"),
    _yahoo("cobre", "HG=F", "Cobre (futuro)"),
    _yahoo("ouro", "GC=F", "Ouro (futuro)"),
    _yahoo("brent", "BZ=F", "Petróleo Brent (futuro)"),
    _yahoo("wti", "CL=F", "Petróleo WTI (futuro)"),
    _yahoo("btc", "BTC-USD", "Bitcoin"),
    _yahoo("eth", "ETH-USD", "Ethereum"),
    _yahoo("dbmf", "DBMF", "DBMF (CTA)"),
    _yahoo("kmlm", "KMLM", "KMLM (CTA)"),
    # EDGAR — agregados do Nasdaq-100 (Fase 2; calculados pelo coletor)
    {"id": "painel_ndx_lucro_ttm", "chave": "ndx_lucro_ttm",
     "nome": "Nasdaq-100 — lucro TTM agregado (US$ bi)", "fonte": "edgar",
     "simbolo": "agregado", "frequencia": "mensal"},
    {"id": "painel_putcall", "chave": "put_call",
     "nome": "Put/Call total CBOE", "fonte": "cboe", "simbolo": "TOTAL",
     "frequencia": "diaria"},
    {"id": "painel_ndx_mktcap", "chave": "ndx_mktcap",
     "nome": "Nasdaq-100 — valor de mercado agregado (US$ bi)",
     "fonte": "edgar", "simbolo": "agregado", "frequencia": "mensal"},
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


def _ticker_id(ticker):
    return ticker.upper().replace(".", "-").replace("/", "-")


def series_constituintes(tickers):
    """Séries dinâmicas dos constituintes (fechamento ajustado e cru).

    `acao_<ticker>`: fechamento ajustado (breadth/internos/treemap);
    `preco_<ticker>`: fechamento cru (valor de mercado do NDX).
    """
    saida = []
    for t in tickers:
        tid = _ticker_id(t)
        saida.append({"id": f"painel_acao_{tid}", "chave": f"acao_{tid.lower()}",
                      "nome": f"{tid} — fechamento ajustado", "fonte": "yahoo",
                      "simbolo": t, "frequencia": "diaria"})
        saida.append({"id": f"painel_preco_{tid}", "chave": f"preco_{tid.lower()}",
                      "nome": f"{tid} — fechamento", "fonte": "yahoo",
                      "simbolo": t, "frequencia": "diaria"})
    return saida


def por_chave():
    return {s["chave"]: s for s in SERIES + SERIES_SHILLER}
