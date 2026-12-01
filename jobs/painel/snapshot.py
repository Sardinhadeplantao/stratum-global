# -*- coding: utf-8 -*-
"""Monta o snapshot JSON do painel a partir das séries coletadas.

Espelha as chaves do payload atual onde prático. Blocos da Fase 2 entram
explicitamente como pendentes (nunca fingidos). O site só mostra este
JSON — nenhum cálculo no navegador.
"""
import copy
import datetime as dt

from . import fontes as FNT
from .domain import (atribuicao as ATR, breadth as BR, calendario as CAL,
                     calendario_eventos as CEV, catalogo as CAT,
                     cot_liqn_ici as CLI, credito as CRED,
                     cross_asset as CA, fear_greed as FG, fedwatch as FW,
                     frescor as FRE, macro as MAC, macro2 as M2,
                     niveis as NIV, placar as PLA, recessao as REC,
                     rrg as RRG, series as S, termometros as TER,
                     valuation as VAL, volatilidade as VOL)


def _registro_shiller(series_por_chave):
    """Reconstrói o registro Shiller das 5 séries mensais gravadas."""
    mapas = {}
    for chave in ("shiller_preco", "shiller_dividendo", "shiller_lucro",
                  "shiller_cpi", "shiller_cape"):
        mapas[chave] = dict(series_por_chave.get(chave, []))
    datas = sorted(set().union(*[set(m) for m in mapas.values()])) if mapas else []
    registro = []
    for d in datas:
        registro.append((d, mapas["shiller_preco"].get(d),
                         mapas["shiller_dividendo"].get(d),
                         mapas["shiller_lucro"].get(d),
                         mapas["shiller_cpi"].get(d),
                         mapas["shiller_cape"].get(d)))
    return registro


def _ultima_data(serie):
    return serie[-1][0] if serie else None


def _max_data(series_por_chave, chaves):
    datas = [_ultima_data(series_por_chave.get(c, [])) for c in chaves]
    datas = [d for d in datas if d]
    return max(datas) if datas else None


def _faixa(series_por_chave, ref):
    def item(chave, absoluto=False):
        s = S.ate(series_por_chave.get(chave, []), ref)
        if not s:
            return {"valor": None, "delta_pct": None, "delta": None}
        return {
            "valor": S.arred(s[-1][1], 3 if absoluto else 2),
            "delta_pct": None if absoluto else S.arred(S.variacao_pct(s, 1), 2),
            "delta": S.arred(S.variacao_abs(s, 1), 3) if absoluto else None,
        }
    return {
        "vix": item("vix"),
        "spx": item("spx"),
        "us10y": item("us10y", absoluto=True),
        "hy_oas": item("hy_oas", absoluto=True),
    }


def _historico_termometros(series_por_chave, ref, dias=504):
    """Histórico diário (2a) dos termômetros v1/v2/v3 na janela comum.

    Percentil expansivo de cada componente sobre as próprias datas dentro
    da janela (mesma definição do cálculo do dia); o termômetro de uma
    data usa o percentil mais recente de cada componente até ela.
    """
    def percentis_por_data(ids):
        series = [S.ate(series_por_chave.get(c, []), ref) for c in ids]
        if any(not s for s in series):
            return {}, None
        inicio = max(s[0][0] for s in series)
        saida = {}
        for sid, s in zip(ids, series):
            ordenados = []
            pontos = []
            for d, v in s:
                if d < inicio:
                    continue
                lo, hi = 0, len(ordenados)
                while lo < hi:
                    mid = (lo + hi) // 2
                    if ordenados[mid] <= v:
                        lo = mid + 1
                    else:
                        hi = mid
                ordenados.insert(lo, v)
                n = len(ordenados)
                if n >= S.MIN_OBS_PERCENTIL:
                    # percentil inclui a observação atual: (lo + 1) / n
                    pontos.append((d, 100.0 * (lo + 1) / n))
            saida[sid] = pontos
        return saida, inicio

    def montar(ids, agregador):
        pcts, _ = percentis_por_data(ids)
        if not pcts:
            return []
        datas = sorted({d for pts in pcts.values() for d, _ in pts})
        ultimos = {}
        indices = {sid: 0 for sid in ids}
        pontos = []
        for d in datas:
            for sid in ids:
                pts = pcts[sid]
                while indices[sid] < len(pts) and pts[indices[sid]][0] <= d:
                    ultimos[sid] = pts[indices[sid]][1]
                    indices[sid] += 1
            if len(ultimos) == len(ids):
                pontos.append([d.isoformat(), S.arred(agregador(ultimos), 1)])
        return pontos[-dias:]

    v1 = montar(TER.COMPONENTES_V2,
                lambda v: sum(v[c] for c in TER.COMPONENTES_V1) / 5)
    v2 = montar(TER.COMPONENTES_V2,
                lambda v: sum(v[c] for c in TER.COMPONENTES_V2) / 7)
    v3 = montar(["vix", "vxn", "rvx", "vxd", "vvix", "move", "cor3m", "skew",
                 "baa10y", "vix_vix3m"],
                lambda v: (sum(v[c] for c in ("vix", "vxn", "rvx", "vxd")) / 4
                           + v["vvix"] + v["move"] + v["cor3m"] + v["skew"]
                           + v["baa10y"] + v["vix_vix3m"]) / 7)
    return {"termometro_v1": v1, "termometro_v2": v2, "termometro_v3": v3}


def _preservar_valuation(anterior, ref):
    """Valuation do snapshot anterior, se ele ainda for "bom".

    Bom = lucro do Shiller dentro do limite de atraso em relação ao
    refDate de hoje. Devolve (valuacao, valuacao2) com fonte_status
    marcado como preservado, ou (None, None) sem anterior bom.
    """
    if not anterior:
        return None, None
    val_ant = anterior.get("valuacao")
    val2_ant = anterior.get("valuacao2")
    if not val_ant or not val2_ant:
        return None, None
    lucro_mes = (val_ant.get("fonte_status") or {}).get("lucro_mes") or ""
    try:
        ano, mes = (int(x) for x in lucro_mes.split("-"))
    except (ValueError, AttributeError):
        return None, None
    atraso = (ref.year - ano) * 12 + (ref.month - mes)
    if atraso > VAL.LIMITE_ATRASO_LUCRO_MESES:
        return None, None
    valuacao = copy.deepcopy(val_ant)
    valuacao2 = copy.deepcopy(val2_ant)
    fs = valuacao.setdefault("fonte_status", {})
    preco_data = fs.get("preco_data") or anterior.get("meta", {}).get("refDate")
    aviso = ("Arquivo do Shiller indisponível ou atrasado — valores de "
             f"{preco_data} preservados, sem recálculo.")
    fs["preservado"] = True
    fs["preservado_em"] = ref.isoformat()
    fs["aviso"] = aviso
    fs["rotulo"] = f"{fs.get('rotulo', '')} — preservado em {ref.isoformat()}"
    return valuacao, valuacao2


def montar_snapshot(series_por_chave, strip_zq, data_coleta, sondas=None,
                    anterior=None, diagnostico_shiller=None,
                    documentos=None):
    """series_por_chave: {chave: [(data, valor)]}; strip_zq: {(ano,mes): {...}}.

    `anterior` é o payload do snapshot anterior (preservação do
    valuation quando o arquivo do Shiller está velho) e
    `diagnostico_shiller` a lista de tentativas do coletor (avisos).
    `documentos` traz as coletas brutas da Fase 2: {cftc, liqn,
    liqn_coletado_em, ici_auto, ici_manual, lista_sp, lista_ndx,
    acoes_por_ticker, edgar_coberturas, cripto}.
    """
    documentos = documentos or {}
    series = {c: S.ordenar(s) for c, s in series_por_chave.items()}

    # refDate = último pregão ENCERRADO: a barra parcial da sessão
    # corrente (Yahoo intradiário) não avança a referência nem entra
    # nos cálculos de fechamento (correção de 01/12/2026). O strip ZQ
    # do FedWatch é intradiário por natureza e fica como está, datado.
    agora = CAL._com_fuso(data_coleta)
    hoje = agora.astimezone(CAL.FUSO_NY).date()
    ultima_com_dado = _max_data(series, ["spx", "vix"])
    ref = CAL.ref_date(hoje, ultima_com_dado, agora=agora)
    series = {c: S.ate(s, ref) for c, s in series.items()}

    # séries derivadas usadas por vários blocos
    series["vix_vix3m"] = S.razao(series.get("vix", []), series.get("vix3m", []))
    series["us10y"] = MAC.mesclar_yield(series.get("dgs10", []), series.get("tnx", []))
    series["us5y"] = MAC.mesclar_yield(series.get("dgs5", []), series.get("fvx", []))
    series["us30y"] = MAC.mesclar_yield(series.get("dgs30", []), series.get("tyx", []))
    series["us3m"] = MAC.mesclar_yield(series.get("dgs3mo", []), series.get("irx", []))
    series["curva_10y2y"] = S.diferenca(series["us10y"], series.get("dgs2", []))
    series["curva_10y3m"] = S.diferenca(series["us10y"], series["us3m"])

    v1, v2, v2_detalhe = TER.termometro_v1_v2(series, ref)
    v3 = TER.termometro_v3(series, ref)
    credito = CRED.bloco_credito(series, ref)
    atr = ATR.atribuicao(
        series,
        CRED.percentis_atribuicao(credito, credito["hy_oas"]["janela"]),
        ref)
    placar = PLA.placar(series, ref)

    familia = VOL.familia(series, ref)
    spreads_simples, spreads_detalhe = VOL.spreads(series, ref)
    vrp = VOL.vrp(series.get("spx", []), series.get("vix", []), ref)
    fx_composto, fx_pares = VOL.fx_vol(
        {"eurusd": series.get("eurusd", []), "usdjpy": series.get("usdjpy", []),
         "gbpusd": series.get("gbpusd", [])}, ref)

    volatilidade = {
        "vix": {**VOL.resumo_indice(series.get("vix", []), ref), "indice": "S&P 500"},
        "vix1d": {**VOL.resumo_indice(series.get("vix1d", []), ref),
                  "leitura": "Ponta de 1 dia da curva (CBOE, desde 2022)"},
        "vix9d": {**VOL.resumo_indice(series.get("vix9d", []), ref),
                  "leitura": "Ponta curta da curva de vol (CBOE, desde 2011)"},
        "vix1y": {**VOL.resumo_indice(series.get("vix1y", []), ref),
                  "leitura": "Ponta longa da curva de vol (CBOE, desde 2007)"},
        "vxn": {**VOL.resumo_indice(series.get("vxn", []), ref), "indice": "Nasdaq-100"},
        "rvx": {**VOL.resumo_indice(series.get("rvx", []), ref), "indice": "Russell 2000"},
        "vxd": {**VOL.resumo_indice(series.get("vxd", []), ref), "indice": "Dow Jones"},
        "vix3m": VOL.resumo_indice(series.get("vix3m", []), ref),
        "vix6m": VOL.resumo_indice(series.get("vix6m", []), ref),
        "vvix": VOL.resumo_indice(series.get("vvix", []), ref),
        "skew": {**VOL.resumo_indice(series.get("skew", []), ref),
                 "leitura": "Acima de 130 = mercado pagando caro por proteção de cauda"},
        "vixeq": {**VOL.resumo_indice(series.get("vixeq", []), ref),
                  "leitura": "Vol média das ações do S&P 500 (desde 2014)"},
        "spreads": spreads_simples,
        "spreads_detalhe": spreads_detalhe,
        "familia": familia,
        "dispersao": VOL.dispersao(familia),
        "fx_vol": {
            "rotulo": ("Volatilidade REALIZADA de 21 sessões — NÃO é vol "
                       "implícita: os índices de vol implícita de câmbio "
                       "(CVIX, do Deutsche Bank, e VXY, do JPMorgan) são "
                       "distribuídos só via Bloomberg, e o EVZ da CBOE foi "
                       "descontinuado em jan/2025."),
            "metodo": ("Desvio-padrão dos log-retornos diários das últimas "
                       "21 sessões × √252, anualizado, sobre os spots do "
                       "Yahoo (EURUSD=X, USDJPY=X, GBPUSD=X); composto = "
                       "média simples dos 3 pares."),
            "composto": fx_composto,
            "pares": fx_pares,
        },
        "vrp": vrp,
    }

    registro = _registro_shiller(series)
    cpi_fred = None
    cpi_s = S.ate(series.get("cpi", []), ref)
    if cpi_s:
        cpi_fred = cpi_s[-1][1]

    # Trava de sanidade do valuation (correção de 01/12/2026): arquivo
    # do Shiller com lucro velho demais não gera número corrente —
    # preserva os últimos valores bons ou suspende o bloco, sempre com
    # o selo sinalizando. Número errado nunca sai como corrente.
    avisos = []
    for t in diagnostico_shiller or []:
        avisos.append(f"Shiller — {t['fonte']}: {t['resultado']} "
                      f"({t['detalhe']})")
    mes_lucro, atraso_lucro = VAL.mes_lucro_e_atraso(registro, ref)
    shiller_defasado = VAL.lucro_defasado(registro, ref)
    valuacao = None
    valuacao2 = None
    if shiller_defasado:
        mes_txt = (f"{mes_lucro.year:04d}-{mes_lucro.month:02d}"
                   if mes_lucro else "nenhum")
        aviso = (f"Arquivo do Shiller indisponível ou atrasado (lucro "
                 f"mais fresco: {mes_txt}"
                 + (f", {atraso_lucro} meses" if atraso_lucro is not None
                    else "")
                 + ") — valuation não recalculado.")
        valuacao, valuacao2 = _preservar_valuation(anterior, ref)
        if valuacao:
            aviso += " " + valuacao["fonte_status"]["aviso"]
        else:
            aviso += (" Sem valores bons anteriores — valuation suspenso "
                      "até a fonte voltar.")
        avisos.append(aviso)
    else:
        valuacao = VAL.bloco_valuation(registro, series.get("spx", []),
                                       series.get("real10y", []), cpi_fred,
                                       ref)
        if valuacao:
            lucro = valuacao.pop("_lucro_ttm")
            valuacao.pop("_mes_lucro", None)
            spx_r = S.ate(series.get("spx", []), ref)
            valuacao2 = {
                "sp_bandas": VAL.bandas_sp(registro, lucro, spx_r[-1][1], ref),
                "sp_bandas_desde": "1960-02-01",
                "ndx_bandas": None,
                "ndx_estado": {"estado": "pendente_fase2",
                               "detalhe": "Bandas do Nasdaq-100 entram na Fase 2 (agregação dos constituintes)."},
                "decomposicao": VAL.decomposicao(registro, series.get("spx", []), ref),
                "lucros": VAL.lucros(registro, series.get("cpatax", []),
                                     series.get("gdp", []), ref),
                "divergencia": None,
                "leitura": None,
            }

    faixa_fed = (None, None)
    sup = S.ate(series.get("dfedtaru", []), ref)
    inf = S.ate(series.get("dfedtarl", []), ref)
    if sup and inf:
        faixa_fed = (inf[-1][1], sup[-1][1])
    effr_s = S.ate(series.get("effr", []), ref)
    effr = effr_s[-1][1] if effr_s else None
    cme = None
    if faixa_fed[0] is not None and strip_zq:
        cme = FW.fedwatch(strip_zq, faixa_fed[0], faixa_fed[1], effr, hoje)
    fed_probs = {
        "reuniao_data": cme["reuniao_data"] if cme else None,
        "faixa_atual_superior": faixa_fed[1],
        "cme_derivado": cme["p_alta_25"] if cme else None,
        "cme": cme,
        "kalshi": None,
        "polymarket": None,
        "mediana_alta_25": None,
        "coletado_em": data_coleta.isoformat(),
        "nota": ("Kalshi/Polymarket entram na Fase 2; nesta fase só o CME "
                 "derivado dos futuros ZQ."),
    }
    juros = {
        "data_referencia": hoje.isoformat(),
        "fonte": "Yahoo Finance (ZQ*.CBT) — coleta automática do robô",
        "zq_strip": [
            {"contrato": FW.codigo_contrato(a, m), "vencimento": f"{a:04d}-{m:02d}",
             "preco": d["preco"], "taxa_implicita": round(100 - d["preco"], 3),
             "data": d["data"].isoformat()}
            for (a, m), d in sorted(strip_zq.items())],
        **(FW.taxa_terminal(strip_zq) or {}),
    }

    macro = MAC.bloco_macro(series, ref)
    curva = MAC.curva_juros(series, ref)
    inflacao = MAC.bloco_inflacao(series, ref)
    trabalho = MAC.trabalho(series, ref)

    # ---------- Fase 2 ----------
    def _chave_acao(ticker):
        return "acao_" + ticker.replace(".", "-").lower()

    def _chave_preco(ticker):
        return "preco_" + ticker.replace(".", "-").lower()

    lista_sp = documentos.get("lista_sp") or []
    lista_ndx = documentos.get("lista_ndx") or []
    closes_sp = {c["ticker"]: series.get(_chave_acao(c["ticker"]), [])
                 for c in lista_sp}
    closes_sp = {t: s for t, s in closes_sp.items() if s}
    resultado_breadth = (BR.bloco_breadth(closes_sp, lista_sp, ref,
                                          series.get("spx", []))
                         if closes_sp else None)
    breadth, internos = resultado_breadth or (None, None)
    if internos:
        if breadth:
            series["breadth_mm50"] = [
                (dt.date.fromisoformat(p[0]), p[1])
                for p in breadth.get("serie") or []]
            series["breadth_mm200"] = [
                (dt.date.fromisoformat(p[0]), p[2])
                for p in breadth.get("serie") or []]
        series["mcclellan"] = [
            (dt.date.fromisoformat(p[0]), p[2])
            for p in internos.get("serie") or []]
        internos["rsp_spy"] = BR.rsp_spy(series, ref)
        acoes_hist = documentos.get("acoes_por_ticker") or {}
        if acoes_hist:
            precos_crus_sp = {c["ticker"]: series.get(_chave_preco(c["ticker"]), [])
                              for c in lista_sp}
            acoes_em_ref = {}
            ciks_vistos = set()
            for c in lista_sp:
                t = c["ticker"]
                cik = c.get("cik")
                if cik and cik in ciks_vistos:
                    continue  # multi-classe: shares do CIK contam uma vez
                if cik:
                    ciks_vistos.add(cik)
                valor = None
                for d_acao, v in acoes_hist.get(t, []):
                    if dt.date.fromisoformat(d_acao) <= ref:
                        valor = v
                if valor:
                    acoes_em_ref[t] = valor
            internos["peso_tech"] = BR.peso_tech(
                lista_sp, precos_crus_sp, acoes_em_ref, ref)
            caps = {}
            for c in lista_sp:
                t = c["ticker"]
                precos = [v for d, v in precos_crus_sp.get(t, []) if d <= ref]
                if precos and acoes_em_ref.get(t):
                    caps[t] = round(precos[-1] * acoes_em_ref[t] / 1e9, 2)
            for item in internos.get("mapa") or []:
                item["mktcap_bi"] = caps.get(item["t"])
        # Pesos do treemap: EDGAR (preço × ações) quando chega; senão o
        # valor de mercado do Yahoo (a SEC responde 403 aos runners e o
        # mapa saía com áreas iguais prometendo proporcionalidade —
        # defeito de 01/12/2026). Fonte, data e cobertura declaradas.
        mapa = internos.get("mapa") or []
        fonte_pesos = None
        data_pesos = None
        if any(item.get("mktcap_bi") for item in mapa):
            fonte_pesos = ("preço de fechamento × ações em circulação "
                           "(EDGAR)")
            data_pesos = ref.isoformat()
        caps_yahoo = documentos.get("mktcap_por_ticker") or {}
        if caps_yahoo:
            # Multi-classe (GOOG/GOOGL etc.): o marketCap do Yahoo é o
            # da companhia inteira em cada classe — ratear pelo CIK
            # para não contar a companhia duas vezes.
            por_cik = {}
            for c in lista_sp:
                if c.get("cik"):
                    por_cik.setdefault(str(c["cik"]), []).append(c["ticker"])
            caps_ajustados = dict(caps_yahoo)
            for tickers_cik in por_cik.values():
                com_cap = [t for t in tickers_cik if caps_yahoo.get(t)]
                if len(com_cap) > 1:
                    companhia = max(caps_yahoo[t] for t in com_cap)
                    for t in com_cap:
                        caps_ajustados[t] = companhia / len(com_cap)
            caps_yahoo = caps_ajustados
            for item in mapa:
                if item.get("mktcap_bi") is None and caps_yahoo.get(item["t"]):
                    item["mktcap_bi"] = round(caps_yahoo[item["t"]] / 1e9, 2)
            if fonte_pesos is None and any(
                    item.get("mktcap_bi") for item in mapa):
                fonte_pesos = "valor de mercado (Yahoo Finance)"
                data_pesos = documentos.get("mktcap_data")
        internos["mapa_pesos"] = {
            "fonte": fonte_pesos, "data": data_pesos,
            "n_com_peso": sum(1 for item in mapa if item.get("mktcap_bi")),
            "n_total": len(mapa),
        }
        if internos.get("peso_tech") is None and caps_yahoo:
            internos["peso_tech"] = BR.peso_tech_por_caps(
                lista_sp, caps_yahoo, ref)

    fear_greed = FG.bloco_fear_greed(series, internos, ref)
    rrg, rrg_extras, rrg_cross = RRG.bloco_rrg(series, ref)
    cross_asset = CA.bloco_cross_asset(series, ref)
    contexto = CA.bloco_contexto(series, ref)
    correlacao = CA.bloco_correlacao(series, ref)

    cpi_bloco = inflacao.get("cpi") or {}
    cpi_yoy = cpi_bloco.get("yoy")
    cpi_data = cpi_bloco.get("data")
    macro2 = {
        "trabalho": M2.trabalho_detalhado(series, ref),
        "consumo": M2.consumo(series, ref, cpi_yoy),
        "habitacao": M2.habitacao(series, ref),
        "liquidez": M2.liquidez(series, ref),
        "breakeven_decomp": M2.breakeven_decomp(
            series, ref, cpi_yoy,
            dt.date.fromisoformat(cpi_data) if cpi_data else None),
    }
    v8_bruto = M2.bloco_v8(series, ref)
    v8 = {
        "curva": curva,
        "funding": MAC.funding(series, ref),
        "trabalho_amplo": M2.trabalho_amplo(series, ref),
        "fiscal": M2.fiscal(series, ref),
        "credito_bancario": M2.credito_bancario(series, ref),
        "m2": v8_bruto.get("m2"),
        "case_shiller": v8_bruto.get("case_shiller"),
        "wti": v8_bruto.get("wti"),
    }
    inflacao["decomposicao"] = M2.decomposicao_cpi(series, ref, cpi_yoy)
    inflacao["subjacente"] = M2.subjacente(series, ref)
    inflacao["realizado_precificado"] = M2.realizado_precificado(
        series, ref, inflacao)
    inflacao["divergencia_cpi_be"] = M2.divergencia_cpi_be(series, ref)

    cot, cot_nq = CLI.bloco_cot(documentos.get("cftc"),
                                series.get("ndx", []), ref)
    liqn = CLI.bloco_liqn(documentos.get("liqn"),
                          documentos.get("liqn_coletado_em"))
    ici = CLI.bloco_ici(documentos.get("ici_auto"),
                        documentos.get("ici_manual"))
    liqn_recessao = liqn.get("recessao_pct") if liqn else None
    recessao = REC.bloco_recessao(series, ref, hoje, liqn_recessao)
    recessao_profunda = REC.bloco_recessao_profunda(
        series, ref, hoje, liqn_recessao,
        liqn.get("trading_date") if liqn else None)

    ndx_pe_mensal = VAL.serie_pe_ndx_mensal(
        series.get("ndx_lucro_ttm", []), series.get("ndx_mktcap", []))
    series["ndx_pe"] = ndx_pe_mensal
    ndx_bandas = VAL.bandas_ndx(series.get("ndx_lucro_ttm", []),
                                series.get("ndx_mktcap", []),
                                series.get("ndx", []), ref)
    coberturas = documentos.get("edgar_coberturas") or []
    ndx_estado = {
        "estado": "ok" if ndx_bandas else "sem_dados",
        "cobertura_pct": (coberturas[-1].get("cobertura_pct")
                          if coberturas else None),
        "n_cobertos": (coberturas[-1].get("n_cobertos")
                       if coberturas else None),
        "serie_desde": (ndx_pe_mensal[0][0].isoformat()
                        if ndx_pe_mensal else None),
        "fonte": ("SEC EDGAR (NetIncomeLoss TTM + ações em circulação) "
                  "× preços crus do Yahoo — agregação própria"),
        "detalhe": ("P/E = Σ valor de mercado / Σ lucro TTM das empresas "
                    "com dado EDGAR fresco; cobertura declarada. A âncora "
                    "externa da produção (P/E oficial do índice) não é "
                    "replicada — a cobertura faz esse papel."
                    + (f" Coleta EDGAR desta rodada: "
                       f"{documentos.get('edgar_falhas', 0)} falhas"
                       + (f" (primeira: {documentos.get('edgar_primeiro_erro')})"
                          if documentos.get("edgar_primeiro_erro") else "")
                       + "."
                       if documentos.get("edgar_falhas") else "")),
    }
    lucro_ndx = S.ate(series.get("ndx_lucro_ttm", []), ref)
    lucros_ndx = None
    if lucro_ndx:
        yoy_ndx = S.variacao_pct(lucro_ndx, 12)
        lucros_ndx = {"ttm_bi": S.arred(lucro_ndx[-1][1], 1),
                      "yoy_pct": S.arred(yoy_ndx, 2),
                      "data": lucro_ndx[-1][0].isoformat()}
    cape_atual = (valuacao or {}).get("cape")
    cape_pctl = (valuacao or {}).get("cape_percentil")
    if cape_pctl is None and cape_atual is not None:
        cape_serie = S.ate(series.get("shiller_cape", []), ref)
        cape_pctl = S.percentil_serie(cape_serie)
    divergencia_ndx = VAL.divergencia_ndx_cape(ndx_bandas, cape_atual,
                                               cape_pctl)
    if valuacao2 is not None:
        valuacao2["ndx_bandas"] = ndx_bandas
        valuacao2["ndx_estado"] = ndx_estado
        valuacao2["ndx_lucros"] = lucros_ndx
        valuacao2["divergencia"] = divergencia_ndx
        valuacao2["leitura"] = divergencia_ndx
    elif not shiller_defasado:
        valuacao2 = {"ndx_bandas": ndx_bandas, "ndx_estado": ndx_estado,
                     "ndx_lucros": lucros_ndx,
                     "divergencia": divergencia_ndx,
                     "leitura": divergencia_ndx}

    cripto = documentos.get("cripto")
    calendario_eventos = CEV.calendario(series, ref, hoje)

    metadados_catalogo = {
        s["chave"]: {"nome": s["nome"], "fonte": s["fonte"],
                     "frequencia": s["frequencia"]}
        for s in FNT.SERIES + FNT.SERIES_SHILLER}
    metadados_catalogo.update({
        "vix_vix3m": {"nome": "VIX/VIX3M (razão)", "fonte": "CBOE (derivado)",
                      "frequencia": "diaria"},
        "us10y": {"nome": "Juro 10 anos (mesclado)", "fonte": "FRED+Yahoo",
                  "frequencia": "diaria"},
        "us5y": {"nome": "Juro 5 anos (mesclado)", "fonte": "FRED+Yahoo",
                 "frequencia": "diaria"},
        "us30y": {"nome": "Juro 30 anos (mesclado)", "fonte": "FRED+Yahoo",
                  "frequencia": "diaria"},
        "us3m": {"nome": "Juro 3 meses (mesclado)", "fonte": "FRED+Yahoo",
                 "frequencia": "diaria"},
        "curva_10y2y": {"nome": "Curva 10a−2a", "fonte": "FRED+Yahoo (derivado)",
                        "frequencia": "diaria"},
        "curva_10y3m": {"nome": "Curva 10a−3m", "fonte": "FRED+Yahoo (derivado)",
                        "frequencia": "diaria"},
        "breadth_mm50": {"nome": "% do S&P 500 acima da MM50",
                         "fonte": "Yahoo (constituintes, derivado)",
                         "frequencia": "diaria"},
        "breadth_mm200": {"nome": "% do S&P 500 acima da MM200",
                          "fonte": "Yahoo (constituintes, derivado)",
                          "frequencia": "diaria"},
        "mcclellan": {"nome": "Oscilador McClellan (S&P 500)",
                      "fonte": "Yahoo (constituintes, derivado)",
                      "frequencia": "diaria"},
        "ndx_pe": {"nome": "P/E do Nasdaq-100 (agregação EDGAR)",
                   "fonte": "SEC EDGAR + Yahoo (derivado)",
                   "frequencia": "mensal"},
    })
    catalogo = CAT.catalogo(series, metadados_catalogo, ref)
    series_detalhe = {}
    for entrada in catalogo:
        detalhe = CAT.serie_detalhe(series.get(entrada["key"], []), ref)
        if detalhe:
            series_detalhe[entrada["key"]] = {
                **detalhe, "nome": entrada["nome"],
                "fonte": entrada["fonte"], "freq": entrada["freq"],
                "categoria": entrada["categoria"],
                "valor": entrada["valor"], "data": entrada["data"]}
    # ---------- fim Fase 2 ----------

    spx_r = S.ate(series.get("spx", []), ref)
    mm200 = S.media_movel(spx_r, 200) if spx_r else None
    valores = {
        "vix": volatilidade["vix"]["valor"],
        "vix_vix3m": S.arred(series["vix_vix3m"][-1][1], 4) if series["vix_vix3m"] else None,
        "move": VOL.resumo_indice(series.get("move", []), ref)["valor"],
        "cor3m": volatilidade["familia"] and next(
            (f["valor"] for f in familia if f["id"] == "cor3m"), None),
        "hy_oas": credito["hy_oas"]["valor"],
        "ccc_oas": credito["ccc_oas"]["valor"],
        "us10y": curva["spread_10y_2y"] and next(
            (p["valor"] for p in curva["pontos"] if p["tenor"] == "10y"), None),
        "curva_10y2y": curva["spread_10y_2y"]["valor"],
        "spx": S.arred(spx_r[-1][1], 2) if spx_r else None,
        "spx_mm200": S.arred(mm200, 2),
    }

    datas_blocos = {
        "termometro": ref,
        "fear_greed": ref if fear_greed else None,
        "volatilidade": _max_data(series, ["vix", "vxn", "rvx", "vxd", "vvix", "move", "skew", "cor3m", "vixeq"]),
        "curva_vol": _max_data(series, ["vix1d", "vix9d", "vix", "vix3m", "vix6m", "vix1y"]),
        "fx_vol": _max_data(series, ["eurusd", "usdjpy", "gbpusd"]),
        "vrp": _max_data(series, ["spx", "vix"]),
        "credito": _max_data(series, ["hy_oas", "ig_oas", "ccc_oas"]),
        "fed_probs": hoje,
        "juros_curva": _ultima_data(series.get("us10y", [])),
        "funding": _ultima_data(series.get("effr", [])),
        "premio_prazo": _ultima_data(series.get("premio_prazo_10y", [])),
        "valuacao": _ultima_data(series.get("spx", [])),
        "valuacao_ps": dt.date(2026, 11, 20),
        "bandas_sp": _ultima_data(series.get("spx", [])),
        "inflacao": _ultima_data(series.get("cpi", [])),
        "breakevens": _ultima_data(series.get("t10yie", [])),
        "expectativas": _ultima_data(series.get("expinf10", [])),
        "recessao_profunda": _ultima_data(series.get("unrate", [])),
        "pib": _ultima_data(series.get("gdp", [])),
        "sahm": _ultima_data(series.get("sahm", [])),
        "gdpnow": hoje if series.get("gdpnow") else None,
        "trabalho": _ultima_data(series.get("payems", [])),
        "trabalho_amplo": _ultima_data(series.get("unrate", [])),
        "claims": _ultima_data(series.get("icsa", [])),
        "consumo": _ultima_data(series.get("rsafs", [])),
        "habitacao": _ultima_data(series.get("houst", [])),
        "liquidez": _ultima_data(series.get("walcl", [])),
        "fiscal": _ultima_data(series.get("divida", [])),
        "credito_bancario": _ultima_data(series.get("totll", [])),
        "m2": _ultima_data(series.get("m2", [])),
        "case_shiller": _ultima_data(series.get("case_shiller", [])),
        "liqn": (dt.date.fromisoformat(liqn["trading_date"])
                 if liqn and liqn.get("trading_date") else None),
        "rrg": ref if rrg else None,
        "internos": ref if internos else None,
        "breadth": ref if breadth else None,
        "cross_asset": ref if cross_asset else None,
        "niveis": _ultima_data(series.get("spx", [])),
        "ici": (dt.date.fromisoformat(ici["manual"]["data"])
                if ici and ici.get("manual") else
                dt.date.fromisoformat(ici["automatico"]["data"])
                if ici and ici.get("automatico") else None),
    }
    selo = FRE.selo(datas_blocos, hoje)
    for bloco in selo:
        if bloco["id"] == "ici":
            bloco["detalhe"] = ici["fonte_detalhe"]
            if ici.get("manual"):
                bloco["status"] = ("verde" if (bloco["lag_real_dias"] or 99) <= 5
                                   else bloco["status"])
        if bloco["id"] == "liqn" and liqn and liqn.get("data_state"):
            bloco["detalhe"] += (f" Envelope da fonte: {liqn['data_state']} "
                                 f"(trading_date {liqn.get('trading_date')}).")
        if bloco["id"] == "gdpnow":
            bloco["detalhe"] = ("Valor de hoje. Nowcast: a data é a da "
                                "leitura nesta coleta; o valor é a estimativa "
                                "corrente do modelo.")
    # O selo do valuation reflete o lucro do Shiller, não só o preço:
    # arquivo defasado → vermelho com o aviso; atraso no limite → âmbar.
    if shiller_defasado:
        for bloco in selo:
            if bloco["id"] in ("valuacao", "bandas_sp"):
                bloco["status"] = "vermelho"
                bloco["detalhe"] = avisos[-1]
    elif atraso_lucro is not None and atraso_lucro >= VAL.LIMITE_ATRASO_LUCRO_MESES:
        for bloco in selo:
            if bloco["id"] in ("valuacao", "bandas_sp") \
                    and bloco["status"] == "verde":
                bloco["status"] = "ambar"
                bloco["detalhe"] = (
                    f"Lucro do Shiller com {atraso_lucro} meses "
                    f"({mes_lucro.year:04d}-{mes_lucro.month:02d}) — no "
                    f"limite do esperado (publicação com ~2 meses).")

    graficos = _historico_termometros(series, ref)
    graficos["spx"] = [[d.isoformat(), S.arred(v, 2)] for d, v in spx_r[-504:]]
    graficos["spx_mm200"] = [
        [spx_r[i][0].isoformat(),
         S.arred(sum(v for _, v in spx_r[i - 199:i + 1]) / 200, 2)]
        for i in range(199, len(spx_r))][-504:]
    graficos["vix"] = [[d.isoformat(), S.arred(v, 2)]
                       for d, v in S.ate(series.get("vix", []), ref)[-504:]]
    graficos["hy_oas"] = [[d.isoformat(), S.arred(v, 2)]
                          for d, v in S.ate(series.get("hy_oas", []), ref)[-756:]]
    graficos["pe_mensal"] = [[d.isoformat(), S.arred(v, 2)]
                             for d, v in VAL.serie_pe_mensal(registro)[-240:]]
    graficos["breadth_mm50"] = [[d.isoformat(), S.arred(v, 1)]
                                for d, v in series.get("breadth_mm50", [])]
    graficos["breadth_mm200"] = [[d.isoformat(), S.arred(v, 1)]
                                 for d, v in series.get("breadth_mm200", [])]
    graficos["mcclellan"] = [[d.isoformat(), S.arred(v, 1)]
                             for d, v in series.get("mcclellan", [])]
    graficos["put_call"] = [[d.isoformat(), S.arred(v, 2)]
                            for d, v in S.ate(series.get("put_call", []),
                                              ref)[-504:]]
    graficos["ndx_pe_mensal"] = [[d.isoformat(), S.arred(v, 2)]
                                 for d, v in ndx_pe_mensal[-240:]]
    graficos["fear_greed"] = FG.serie_fear_greed(
        series, internos, series.get("put_call", []), ref)
    if shiller_defasado and valuacao and anterior:
        # valuation preservado: o gráfico acompanha os valores exibidos
        pe_ant = (anterior.get("graficos") or {}).get("pe_mensal")
        if pe_ant:
            graficos["pe_mensal"] = pe_ant

    pendentes = [b["id"] for b in selo if b["status"] == "pendente"]
    resultado = {
        "meta": {
            "refDate": ref.isoformat(),
            "gerado_em": data_coleta.isoformat(),
            "pregao": CAL.info_pregao(ref, hoje),
            "referencia": f"fechamento {ref.isoformat()}",
            "atualizacao": "fechamento",
            "fontes": ("Yahoo Finance + FRED + CBOE (CSVs públicos e página "
                       "de estatísticas) + CFTC + SEC EDGAR + LIQN (MCP) + "
                       "registro Shiller (cálculo próprio de valuation)"),
            "aviso": "Conteúdo educacional. Não é recomendação de investimento.",
            "fase": "Fase 2 — paridade completa dos 38 blocos do selo",
        },
        "frescor": selo,
        "frescor_resumo": FRE.resumo_selo(selo),
        "painel": placar,
        "termometro": v1,
        "termometro_v2": v2,
        "termometro_v2_detalhe": v2_detalhe,
        "termometro_v3": v3,
        "atribuicao": atr,
        "faixa": _faixa(series, ref),
        "macro": macro,
        "macro2": macro2,
        "curva_juros": curva,
        "funding": MAC.funding(series, ref),
        "inflacao": inflacao,
        "trabalho": trabalho,
        "recessao": recessao,
        "recessao_profunda": recessao_profunda,
        "valuacao": valuacao,
        "valuacao2": valuacao2,
        "curva_vol": VOL.curva_vol(series, ref),
        "credito": credito,
        "cross_asset": cross_asset,
        "contexto": contexto,
        "correlacao": correlacao,
        "internos": internos,
        "breadth": breadth,
        "fear_greed": fear_greed,
        "rrg": rrg,
        "rrg_extras": rrg_extras,
        "rrg_cross": rrg_cross,
        "niveis": NIV.bloco_niveis(series, ref),
        "v8": v8,
        "fed_probs": fed_probs,
        "juros": juros,
        "cot": cot,
        "cot_nq": cot_nq,
        "liqn": liqn,
        "ici": ici,
        "cripto": cripto,
        "calendario": calendario_eventos,
        "catalogo": catalogo,
        "volatilidade": volatilidade,
        "fx_vol_composto": fx_composto,
        "valores": valores,
        "graficos": graficos,
        "avisos": avisos,
        "sondas": sondas or [],
        "pendentes_fase2": pendentes,
        "_series_detalhe": series_detalhe,
    }
    resultado["boletim"] = CEV.boletim(resultado)
    return resultado
