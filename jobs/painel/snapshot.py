# -*- coding: utf-8 -*-
"""Monta o snapshot JSON do painel a partir das séries coletadas.

Espelha as chaves do payload atual onde prático. Blocos da Fase 2 entram
explicitamente como pendentes (nunca fingidos). O site só mostra este
JSON — nenhum cálculo no navegador.
"""
import copy
import datetime as dt

from .domain import (atribuicao as ATR, calendario as CAL, credito as CRED,
                     fedwatch as FW, frescor as FRE, macro as MAC,
                     niveis as NIV, placar as PLA, series as S,
                     termometros as TER, valuation as VAL, volatilidade as VOL)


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
                    anterior=None, diagnostico_shiller=None):
    """series_por_chave: {chave: [(data, valor)]}; strip_zq: {(ano,mes): {...}}.

    `anterior` é o payload do snapshot anterior (preservação do
    valuation quando o arquivo do Shiller está velho) e
    `diagnostico_shiller` a lista de tentativas do coletor (avisos).
    """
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
        "pib": _ultima_data(series.get("gdp", [])),
        "sahm": _ultima_data(series.get("sahm", [])),
        "trabalho": _ultima_data(series.get("payems", [])),
        "claims": _ultima_data(series.get("icsa", [])),
        "niveis": _ultima_data(series.get("spx", [])),
    }
    selo = FRE.selo(datas_blocos, hoje)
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
    if shiller_defasado and valuacao and anterior:
        # valuation preservado: o gráfico acompanha os valores exibidos
        pe_ant = (anterior.get("graficos") or {}).get("pe_mensal")
        if pe_ant:
            graficos["pe_mensal"] = pe_ant

    pendentes = [b["id"] for b in selo if b["status"] == "pendente"]
    return {
        "meta": {
            "refDate": ref.isoformat(),
            "gerado_em": data_coleta.isoformat(),
            "pregao": CAL.info_pregao(ref, hoje),
            "referencia": f"fechamento {ref.isoformat()}",
            "atualizacao": "fechamento",
            "fontes": ("Yahoo Finance + FRED + CBOE (CSVs públicos) + registro "
                       "Shiller (cálculo próprio de valuation)"),
            "aviso": "Conteúdo educacional. Não é recomendação de investimento.",
            "fase": "Fase 1 — núcleo diário (blocos da Fase 2 marcados como pendentes)",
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
        "curva_juros": curva,
        "funding": MAC.funding(series, ref),
        "inflacao": inflacao,
        "trabalho": trabalho,
        "valuacao": valuacao,
        "valuacao2": valuacao2,
        "curva_vol": VOL.curva_vol(series, ref),
        "credito": credito,
        "niveis": NIV.bloco_niveis(series, ref),
        "fed_probs": fed_probs,
        "juros": juros,
        "volatilidade": volatilidade,
        "fx_vol_composto": fx_composto,
        "valores": valores,
        "graficos": graficos,
        "avisos": avisos,
        "sondas": sondas or [],
        "pendentes_fase2": pendentes,
    }
