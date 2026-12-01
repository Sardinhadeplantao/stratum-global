# -*- coding: utf-8 -*-
"""Blocos macro da Fase 2: liquidez, fiscal, consumo, habitação,
trabalho amplo, crédito bancário, M2, Case-Shiller, expectativas
(decomposição do breakeven) e inflação estendida (decomposição do CPI,
subjacente, divergência realizado×precificado).

Pesos da decomposição do CPI: importância relativa do BLS (dez/2025),
conferidos contra a produção em 01/12/2026. Peso é metadado da fonte
(BLS republica a cada dezembro); a contribuição é peso × yoy / 100 e
"outros serviços do núcleo" é o resíduo para fechar o CPI cheio —
mesma construção da produção.
"""
import datetime as dt

from . import series as S
from .macro import _mes_anterior, _resumo, inflacao_serie

PESOS_CPI = {
    "energia": 7.65, "shelter": 35.24, "oer": 26.2, "aluguel": 7.84,
    "alimentacao": 13.7, "bens_nucleo": 18.81, "transporte": 16.32,
    "saude": 8.42, "carros_novos": 3.6, "carros_usados": 1.7,
    "servicos": 63.3, "bens": 36.7,
}
PESOS_FONTE = "BLS — importância relativa dez/2025 (CPI Detailed Report)"


def _ultimo(serie, ref):
    s = S.ate(serie, ref)
    return s[-1] if s else (None, None)


def _yoy(serie, ref):
    s = S.ate(serie, ref)
    if len(s) < 13:
        return None, None
    mapa = dict(s)
    data, atual = s[-1]
    base = mapa.get(_mes_anterior(data, 12))
    if not base:
        return None, data
    return (atual / base - 1) * 100, data


def liquidez(series_por_chave, ref):
    """Liquidez líquida = balanço do Fed − TGA − ON RRP (H.4.1)."""
    balanco = dict(S.ate(series_por_chave.get("walcl", []), ref))
    tga = dict(S.ate(series_por_chave.get("tga", []), ref))
    rrp = dict(S.ate(series_por_chave.get("rrp", []), ref))
    reservas = S.ate(series_por_chave.get("reservas", []), ref)
    datas = sorted(set(balanco) & set(tga))
    if not datas:
        return None
    # ON RRP é diário (US$ bi); usa o valor mais recente até a data do H.4.1
    def rrp_em(data):
        anteriores = [d for d in rrp if d <= data]
        return rrp[max(anteriores)] if anteriores else None
    liquida = []
    for d in datas:
        r = rrp_em(d)
        if r is None:
            continue
        liquida.append((d, balanco[d] - tga[d] - r * 1000.0))
    if not liquida:
        return None
    data, valor = liquida[-1]
    return {
        "balanco_fed_usd_mi": S.arred(balanco[data], 0),
        "tga_usd_mi": S.arred(tga[data], 0),
        "rrp_usd_bi": S.arred(rrp_em(data), 3),
        "reservas_usd_mi": S.arred(reservas[-1][1], 0) if reservas else None,
        "liquida_usd_mi": S.arred(valor, 0),
        "var_3m_usd_mi": S.arred(S.variacao_abs(liquida, 13), 0),
        "var_12m_usd_mi": S.arred(S.variacao_abs(liquida, 52), 0),
        "data": data.isoformat(),
        "leitura": "Liquidez líquida = balanço do Fed − TGA − ON RRP",
    }


def fiscal(series_por_chave, ref):
    d_data, divida = _ultimo(series_por_chave.get("divida", []), ref)
    j_data, juros = _ultimo(series_por_chave.get("juros_fed", []), ref)
    if divida is None:
        return None
    divida_tri = divida / 1e6
    juros_tri = juros / 1000.0 if juros is not None else None
    pct = (100.0 * juros_tri / divida_tri) if juros_tri else None
    return {
        "divida_usd_tri": S.arred(divida_tri, 2),
        "divida_data": d_data.isoformat(),
        "juros_anualizados_usd_tri": S.arred(juros_tri, 2),
        "juros_data": j_data.isoformat() if j_data else None,
        "juros_pct_divida": S.arred(pct, 2),
        "leitura": (f"O Tesouro paga US$ {S.fmt_pt(juros_tri)} tri/ano de "
                    f"juros sobre uma dívida bruta de US$ "
                    f"{S.fmt_pt(divida_tri)} tri — a conta de juros é o pano "
                    "de fundo do juro longo."),
    }


def credito_bancario(series_por_chave, ref):
    sloos = _resumo(series_por_chave.get("sloos", []), ref, casas=1)
    inad = _resumo(series_por_chave.get("inadimplencia", []), ref, casas=2)
    e_data, emprestimos = _ultimo(series_por_chave.get("totll", []), ref)
    return {
        "sloos": sloos, "inadimplencia": inad,
        "emprestimos_usd_bi": S.arred(emprestimos, 2),
        "emprestimos_data": e_data.isoformat() if e_data else None,
        "leitura": (f"Bancos apertando o crédito C&I: {S.fmt_pt(sloos['valor'], 1)}% "
                    "líquidos (SLOOS) — perto de zero, o canal bancário não "
                    "está estrangulando a economia."),
    }


def trabalho_amplo(series_por_chave, ref):
    u6 = _resumo(series_por_chave.get("u6rate", []), ref, casas=1)
    u3 = _resumo(series_por_chave.get("unrate", []), ref, casas=1)
    gap = None
    if u6["valor"] is not None and u3["valor"] is not None:
        gap = S.arred(u6["valor"] - u3["valor"], 1)
    return {
        "u6": u6, "u3": u3, "gap_pp": gap,
        "leitura": (f"U6 em {S.fmt_pt(u6['valor'], 1)}% contra U3 de "
                    f"{S.fmt_pt(u3['valor'], 1)}%: o gap de {S.fmt_pt(gap, 1)}pp "
                    "é a folga que o desemprego oficial não mostra "
                    "(subemprego + desalentados)."),
    }


def bloco_v8(series_por_chave, ref):
    """Espelho do bloco `v8` da produção (curva detalhada fica em
    curva_juros; aqui: trabalho amplo, fiscal, crédito bancário, M2,
    Case-Shiller, WTI)."""
    m2_yoy, _ = _yoy(series_por_chave.get("m2", []), ref)
    cs_yoy, _ = _yoy(series_por_chave.get("case_shiller", []), ref)
    return {
        "trabalho_amplo": trabalho_amplo(series_por_chave, ref),
        "fiscal": fiscal(series_por_chave, ref),
        "credito_bancario": credito_bancario(series_por_chave, ref),
        "m2": {**_resumo(series_por_chave.get("m2", []), ref, casas=1),
               "yoy_pct": S.arred(m2_yoy, 2)},
        "case_shiller": {**_resumo(series_por_chave.get("case_shiller", []),
                                   ref, casas=3),
                         "yoy_pct": S.arred(cs_yoy, 2)},
        "wti": _resumo(series_por_chave.get("wti", []), ref, casas=1),
    }


def consumo(series_por_chave, ref, cpi_yoy=None):
    varejo = S.ate(series_por_chave.get("rsafs", []), ref)
    michigan = S.ate(series_por_chave.get("umcsent", []), ref)
    v = {"valor_usd_mi": None, "mom_pct": None, "yoy_pct": None,
         "yoy_real_pct": None, "data": None}
    if varejo:
        yoy, _ = _yoy(varejo, ref)
        v = {"valor_usd_mi": S.arred(varejo[-1][1], 0),
             "mom_pct": S.arred(S.variacao_pct(varejo, 1), 2),
             "yoy_pct": S.arred(yoy, 2),
             "yoy_real_pct": (S.arred(yoy - cpi_yoy, 2)
                              if yoy is not None and cpi_yoy is not None
                              else None),
             "data": varejo[-1][0].isoformat()}
    m = {"valor": None, "percentil": None, "mediana": None, "minimo": None,
         "minimo_data": None, "data": None}
    if michigan:
        valores = [x for _, x in michigan]
        minimo = min(michigan, key=lambda x: x[1])
        m = {"valor": S.arred(michigan[-1][1], 1),
             "percentil": S.arred(S.percentil_serie(michigan), 1),
             "mediana": S.arred(S.mediana(valores), 1),
             "minimo": S.arred(minimo[1], 1),
             "minimo_data": minimo[0].isoformat(),
             "data": michigan[-1][0].isoformat()}
    leitura = None
    if m["percentil"] is not None and m["percentil"] < 5:
        leitura = ("Divergência soft × hard extrema: o sentimento do "
                   f"consumidor está no percentil {S.fmt_pt(m['percentil'], 1)} "
                   "da história (quase a mínima), enquanto os dados duros — "
                   "payrolls, claims, desemprego — seguem normais. O "
                   "consumidor sente uma economia que os números ainda não "
                   "mostram.")
    return {"varejo": v, "michigan": m, "leitura": leitura}


def habitacao(series_por_chave, ref):
    starts = S.ate(series_por_chave.get("houst", []), ref)
    permits = S.ate(series_por_chave.get("permit", []), ref)
    mortgage = S.ate(series_por_chave.get("mortgage30", []), ref)
    s_yoy, _ = _yoy(starts, ref)
    p_yoy, _ = _yoy(permits, ref)
    return {
        "starts": {"valor_mil": S.arred(starts[-1][1], 0) if starts else None,
                   "yoy_pct": S.arred(s_yoy, 2),
                   "mediana_mil": (S.arred(S.mediana([v for _, v in starts]), 0)
                                   if starts else None),
                   "data": starts[-1][0].isoformat() if starts else None},
        "permits": {"valor_mil": S.arred(permits[-1][1], 0) if permits else None,
                    "yoy_pct": S.arred(p_yoy, 2),
                    "data": permits[-1][0].isoformat() if permits else None},
        "mortgage": {"valor": S.arred(mortgage[-1][1], 2) if mortgage else None,
                     "data": mortgage[-1][0].isoformat() if mortgage else None},
        "leitura": ("Os alvarás (o indicador antecedente da habitação) caem "
                    "no ano enquanto os starts resistem — com a hipoteca de "
                    "30 anos neste nível, a oferta futura de moradias segue "
                    "encolhendo."),
    }


def trabalho_detalhado(series_por_chave, ref):
    """macro2.trabalho: payrolls, desemprego, JOLTS, quits, claims."""
    payems = S.ate(series_por_chave.get("payems", []), ref)
    jolts = S.ate(series_por_chave.get("jtsjol", []), ref)
    quits = S.ate(series_por_chave.get("jtsqur", []), ref)
    icsa = S.ate(series_por_chave.get("icsa", []), ref)
    ccsa = S.ate(series_por_chave.get("ccsa", []), ref)
    unrate = S.ate(series_por_chave.get("unrate", []), ref)
    jolts_yoy = None
    if len(jolts) >= 13:
        jolts_yoy = jolts[-1][1] - jolts[-13][1]
    return {
        "payrolls": {
            "valor_mil": S.arred(payems[-1][1], 0) if payems else None,
            "var_mes_mil": (S.arred(payems[-1][1] - payems[-2][1], 0)
                            if len(payems) >= 2 else None),
            "var_12m_mil": (S.arred(payems[-1][1] - payems[-13][1], 0)
                            if len(payems) >= 13 else None),
            "data": payems[-1][0].isoformat() if payems else None},
        "desemprego": {"valor": S.arred(unrate[-1][1], 1) if unrate else None,
                       "data": unrate[-1][0].isoformat() if unrate else None},
        "jolts": {"valor_mil": S.arred(jolts[-1][1], 0) if jolts else None,
                  "var_12m_mil": S.arred(jolts_yoy, 0),
                  "data": jolts[-1][0].isoformat() if jolts else None},
        "quits": {"valor": S.arred(quits[-1][1], 1) if quits else None,
                  "mediana": (S.arred(S.mediana([v for _, v in quits]), 1)
                              if quits else None),
                  "data": quits[-1][0].isoformat() if quits else None},
        "claims": {
            "iniciais": S.arred(icsa[-1][1], 0) if icsa else None,
            "media_4s": (S.arred(sum(v for _, v in icsa[-4:]) / 4, 0)
                         if len(icsa) >= 4 else None),
            "data": icsa[-1][0].isoformat() if icsa else None,
            "continuos": S.arred(ccsa[-1][1], 0) if ccsa else None,
            "data_continuos": ccsa[-1][0].isoformat() if ccsa else None},
        "leitura": ("O mercado de trabalho esfria sem quebrar: payrolls "
                    "seguem positivos, vagas estáveis e demissões "
                    "voluntárias (quits) perto da mediana histórica."),
    }


def breakeven_decomp(series_por_chave, ref, cpi_yoy=None, cpi_data=None):
    """Decomposição: precificado (BE) × esperado (modelo Cleveland Fed)."""
    def par(be_chave, esp_chave):
        be = _resumo(series_por_chave.get(be_chave, []), ref)
        esp = _resumo(series_por_chave.get(esp_chave, []), ref)
        premio = None
        if be["valor"] is not None and esp["valor"] is not None:
            premio = S.arred(be["valor"] - esp["valor"], 2)
        return {"be": be["valor"], "be_data": be["data"],
                "esperado": esp["valor"], "esperado_data": esp["data"],
                "premio": premio}
    p5 = par("t5yie", "expinf5y")
    p10 = par("t10yie", "expinf10y")
    esp1 = _resumo(series_por_chave.get("expinf1y", []), ref)
    desinflacao = None
    if esp1["valor"] is not None and cpi_yoy is not None:
        desinflacao = S.arred(esp1["valor"] - cpi_yoy, 2)
    leitura = None
    if p10["premio"] is not None and cpi_yoy is not None:
        leitura = (
            f"O mercado precifica menos inflação do que o modelo do próprio "
            f"Fed espera (prêmio implícito de {S.fmt_pt(p10['premio'])}pp em "
            f"10 anos) — três camadas: realizado ({S.fmt_pt(cpi_yoy)}%) > "
            f"esperado pelo modelo ({S.fmt_pt(p10['esperado'])}%) > "
            f"precificado ({S.fmt_pt(p10['be'])}%).")
    return {
        "p5": p5, "p10": p10,
        "um_ano": {"esperado": esp1["valor"],
                   "esperado_data": esp1["data"],
                   "cpi_realizado": S.arred(cpi_yoy, 2),
                   "cpi_data": (cpi_data.isoformat()
                                if hasattr(cpi_data, "isoformat")
                                else cpi_data),
                   "desinflacao_esperada": desinflacao},
        "leitura": leitura,
    }


def _componente_cpi(series_por_chave, chave, ref):
    s = S.ate(series_por_chave.get(chave, []), ref)
    if len(s) < 13:
        return None
    info = inflacao_serie(s, ref)
    return info


def decomposicao_cpi(series_por_chave, ref, cpi_yoy_total):
    """Componentes do CPI com peso × yoy = contribuição (pp)."""
    definicoes = [
        ("energia", "Energia", "cpi_energia", False),
        ("shelter", "Shelter (moradia)", "cpi_shelter", False),
        ("oer", "OER — aluguel imputado do proprietário", "cpi_oer", True),
        ("aluguel", "Aluguel de residência", "cpi_aluguel", True),
        ("alimentacao", "Alimentação e bebidas", "cpi_alimentacao", False),
        ("bens_nucleo", "Bens do núcleo", "cpi_bens_nucleo", False),
    ]
    recortes_def = [
        ("transporte", "Transporte", "cpi_transporte"),
        ("saude", "Saúde", "cpi_saude"),
        ("carros_novos", "Carros novos", "cpi_carros_novos"),
        ("carros_usados", "Carros usados", "cpi_carros_usados"),
        ("servicos", "Serviços (total)", "cpi_servicos"),
        ("bens", "Bens (total)", "cpi_bens"),
    ]

    def montar(defs, com_sub=False):
        saida = []
        for item in defs:
            cid, nome, chave = item[0], item[1], item[2]
            info = _componente_cpi(series_por_chave, chave, ref)
            if not info or info["yoy"] is None:
                continue
            peso = PESOS_CPI[cid]
            entrada = {
                "id": cid, "nome": nome, "peso": peso,
                "yoy": info["yoy"], "yoy_estimado": info["yoy_estimado"],
                "mom": info["mom"],
                "contribuicao": S.arred(peso * info["yoy"] / 100.0, 2),
            }
            if com_sub and item[3]:
                entrada["sub"] = True
            saida.append(entrada)
        return saida

    componentes = montar(definicoes, com_sub=True)
    recortes = montar(recortes_def)
    if cpi_yoy_total is not None and componentes:
        soma = sum(c["contribuicao"] for c in componentes if not c.get("sub"))
        componentes.append({
            "id": "outros_servicos",
            "nome": "Outros serviços do núcleo (residual)",
            "peso": S.arred(100.0 - sum(PESOS_CPI[c] for c in
                                       ("energia", "shelter",
                                        "alimentacao", "bens_nucleo")), 2),
            "yoy": None, "yoy_estimado": False, "mom": None,
            "contribuicao": S.arred(cpi_yoy_total - soma, 2),
            "residual": True,
        })
    cpi = S.ate(series_por_chave.get("cpi", []), ref)
    return {
        "data": cpi[-1][0].isoformat() if cpi else None,
        "componentes": componentes, "recortes": recortes,
        "pesos_fonte": PESOS_FONTE,
    }


def subjacente(series_por_chave, ref):
    """CPI mediano e CPI média aparada 16% (ambos Cleveland Fed).

    Derivados dos níveis (MEDCPIM094SFRBCLE / TRMMEANCPIM094SFRBCLE):
    mom = variação mensal do nível; média 6m anualizada =
    ((nível/nível−6)^2 − 1)×100. Os valores da produção rotulados
    "trimmed-mean PCE" batem exatamente com o trimmed-mean CPI de
    Cleveland (verificado em 01/12/2026) — aqui o rótulo é o correto.
    """
    def bloco(serie):
        s = S.ate(serie, ref)
        if len(s) < 7:
            return {"mom": None, "media6m_anualizada": None, "data": None}
        mom = 100.0 * (s[-1][1] / s[-2][1] - 1)
        media6m = 100.0 * ((s[-1][1] / s[-7][1]) ** 2 - 1)
        return {
            "mom": S.arred(mom, 2),
            "media6m_anualizada": S.arred(media6m, 2),
            "data": s[-1][0].isoformat(),
        }
    return {
        "mediana": bloco(series_por_chave.get("medcpi", [])),
        "media_aparada": bloco(series_por_chave.get("trim_cpi", [])),
        "fonte": ("Cleveland Fed via FRED (MEDCPIM094SFRBCLE e "
                  "TRMMEANCPIM094SFRBCLE, níveis)"),
    }


def realizado_precificado(series_por_chave, ref, inflacao):
    be10 = _resumo(series_por_chave.get("t10yie", []), ref)
    be5 = _resumo(series_por_chave.get("t5yie", []), ref)
    be5y5y = _resumo(series_por_chave.get("t5yifr", []), ref)

    def linha(rotulo, bloco, be_rotulo, be):
        if not bloco or bloco.get("yoy") is None or be["valor"] is None:
            return None
        return {"rotulo": rotulo, "realizado": bloco["yoy"],
                "data": bloco["data"], "be_rotulo": be_rotulo,
                "precificado": be["valor"],
                "gap": S.arred(bloco["yoy"] - be["valor"], 2)}
    linhas = [
        linha("CPI cheio", inflacao.get("cpi"), "BE 10Y", be10),
        linha("PCE núcleo (a meta do Fed)", inflacao.get("pce_nucleo"),
              "BE 10Y", be10),
        linha("CPI núcleo", inflacao.get("cpi_nucleo"), "BE 5Y", be5),
        linha("PPI demanda final", inflacao.get("ppi"), "BE 10Y", be10),
    ]
    return {
        "be_data": be10["data"], "be5y": be5["valor"], "be10y": be10["valor"],
        "be5y5y": be5y5y["valor"],
        "linhas": [l for l in linhas if l],
    }


def divergencia_cpi_be(series_por_chave, ref):
    """Gap CPI yoy − BE10y; episódios de |gap|≥1pp em médias mensais.

    O histórico e os episódios usam o BE médio do mês do CPI (o CPI é
    mensal), mas o "atual" usa o BE diário corrente — o mesmo insumo
    da tabela realizado×precificado. Sem isso a página mostrava dois
    breakevens (média de outubro 2,35 no texto, diário 2,15 na
    tabela) e dois gaps para o mesmo dia (defeito de 01/12/2026).
    """
    cpi = dict(S.ate(series_por_chave.get("cpi", []), ref))
    be = S.ate(series_por_chave.get("t10yie", []), ref)
    if not cpi or not be:
        return None
    be_mes = {}
    for d, v in be:
        be_mes.setdefault(dt.date(d.year, d.month, 1), []).append(v)
    be_media = {k: sum(vs) / len(vs) for k, vs in be_mes.items()}
    pontos = []
    for data in sorted(cpi):
        base = cpi.get(_mes_anterior(data, 12))
        if base is None:
            antes = cpi.get(_mes_anterior(data, 13))
            depois = cpi.get(_mes_anterior(data, 11))
            if antes and depois:
                base = (antes * depois) ** 0.5
        if base is None or data not in be_media:
            continue
        yoy = (cpi[data] / base - 1) * 100
        pontos.append((data, yoy - be_media[data], yoy, be_media[data]))
    if len(pontos) < 24:
        return None
    n = len(pontos)
    divergente = sum(1 for _, g, _, _ in pontos if abs(g) >= 1.0)
    alinhado = sum(1 for _, g, _, _ in pontos if abs(g) < 0.5)

    def resumo(p):
        return {"data": p[0].isoformat(), "gap": S.arred(p[1], 2),
                "cpi": S.arred(p[2], 2), "be": S.arred(p[3], 2)}
    # "Atual": CPI yoy mais recente contra o BE10y diário corrente —
    # o mesmo BE da tabela realizado×precificado (um número, uma
    # fonte). A média mensal do BE fica declarada à parte.
    be_corrente = _resumo(series_por_chave.get("t10yie", []), ref)
    ultimo = pontos[-1]
    if be_corrente["valor"] is not None:
        atual = {"data": ultimo[0].isoformat(),
                 "cpi": S.arred(ultimo[2], 2),
                 "be": be_corrente["valor"],
                 "be_data": be_corrente["data"],
                 "gap": S.arred(ultimo[2] - be_corrente["valor"], 2),
                 "be_mes_media": S.arred(ultimo[3], 2),
                 "gap_mes_media": S.arred(ultimo[1], 2)}
    else:
        atual = {**resumo(ultimo), "be_data": None,
                 "be_mes_media": S.arred(ultimo[3], 2),
                 "gap_mes_media": S.arred(ultimo[1], 2)}
    episodios = []
    atual_ep = []
    for p in pontos:
        if abs(p[1]) >= 1.0:
            atual_ep.append(p)
        else:
            if len(atual_ep) >= 3:
                episodios.append(atual_ep)
            atual_ep = []
    if len(atual_ep) >= 3:
        episodios.append(atual_ep)

    def episodio(ep):
        pico = max(ep, key=lambda p: abs(p[1]))
        aberto = ep[-1][0] == pontos[-1][0]
        if aberto:
            resolucao = "em aberto — o gap segue acima de 1pp"
        else:
            dcpi = abs(ep[-1][2] - ep[0][2])
            dbe = abs(ep[-1][3] - ep[0][3])
            if dcpi >= dbe:
                resolucao = ("o realizado se moveu: o CPI voltou para perto "
                             "do precificado")
            else:
                resolucao = ("o precificado se moveu: o breakeven foi ao "
                             "encontro do realizado")
        return {
            "inicio": ep[0][0].isoformat(), "fim": ep[-1][0].isoformat(),
            "aberto": aberto, "pico_data": pico[0].isoformat(),
            "pico_gap": S.arred(pico[1], 2),
            "cpi_inicio": S.arred(ep[0][2], 2), "cpi_fim": S.arred(ep[-1][2], 2),
            "be_inicio": S.arred(ep[0][3], 2), "be_fim": S.arred(ep[-1][3], 2),
            "resolucao": resolucao,
        }
    return {
        "n_meses": n,
        "pct_divergente": S.arred(100.0 * divergente / n, 0),
        "pct_alinhado": S.arred(100.0 * alinhado / n, 0),
        "atual": atual,
        "maximo": resumo(max(pontos, key=lambda p: p[1])),
        "minimo": resumo(min(pontos, key=lambda p: p[1])),
        "episodios": [episodio(ep) for ep in episodios],
    }
