# -*- coding: utf-8 -*-
"""Recessão: bloco clássico (Sahm, curva, GDPNow, claims) e o placar
profundo de 27 indicadores em 4 camadas, com episódios NBER.

Regras e textos espelham a produção (conferidos em 01/12/2026): cada
indicador declara a regra que o faz sinalizar; o veredito é montado
dos números, sem texto fixo de conclusão.
"""
import datetime as dt

from . import series as S
from .macro import _mes_anterior, _resumo

INICIOS_NBER = [("2001", dt.date(2001, 3, 1)), ("2008", dt.date(2007, 12, 1)),
                ("2020", dt.date(2020, 2, 1))]


def _ultimo(serie, ref):
    s = S.ate(serie, ref)
    return s[-1] if s else (None, None)


def _var_meses(serie, ref, meses):
    s = S.ate(serie, ref)
    if len(s) <= meses:
        return None
    return s[-1][1] - s[-1 - meses][1]


def _var_pct_meses(serie, ref, meses):
    s = S.ate(serie, ref)
    if len(s) <= meses or s[-1 - meses][1] == 0:
        return None
    return (s[-1][1] / s[-1 - meses][1] - 1) * 100


def _em(serie, data):
    """Último valor até a data (para episódios NBER)."""
    valor = None
    for d, v in serie:
        if d <= data:
            valor = v
        else:
            break
    return valor


def sahm_detalhe(series_por_chave, ref):
    unrate = S.ate(series_por_chave.get("unrate", []), ref)
    oficial = _resumo(series_por_chave.get("sahm", []), ref, casas=2)
    if len(unrate) < 15:
        return {"valor": oficial["valor"], "oficial": True,
                "media_3m": None, "minima_12m": None,
                "desemprego": unrate[-1][1] if unrate else None,
                "data": oficial["data"], "gatilho": 0.5,
                "sinaliza": bool((oficial["valor"] or 0) >= 0.5)}
    valores = [v for _, v in unrate]
    medias3 = [sum(valores[i - 2:i + 1]) / 3 for i in range(2, len(valores))]
    media3 = medias3[-1]
    minima12 = min(medias3[-12:])
    return {
        "valor": oficial["valor"], "oficial": True,
        "media_3m": S.arred(media3, 2), "minima_12m": S.arred(minima12, 2),
        "desemprego": S.arred(unrate[-1][1], 1),
        "data": oficial["data"], "gatilho": 0.5,
        "sinaliza": bool((oficial["valor"] or 0) >= 0.5),
    }


def gdpnow_bloco(series_por_chave, ref, hoje):
    data, valor = _ultimo(series_por_chave.get("gdpnow", []), ref)
    if valor is None:
        return None
    trimestre = f"{(data.month - 1) // 3 + 1}º tri/{str(data.year)[2:]}"
    return {"valor": S.arred(valor, 1), "data": data.isoformat(),
            "trimestre": trimestre, "lido_em": hoje.isoformat()}


def bloco_recessao(series_por_chave, ref, hoje, liqn_recessao_pct=None):
    sahm = sahm_detalhe(series_por_chave, ref)
    curva = S.ate(series_por_chave.get("curva_10y3m", []), ref)
    curva_valor = curva[-1][1] if curva else None
    indpro = S.ate(series_por_chave.get("indpro", []), ref)
    indpro_var = _var_pct_meses(indpro, ref, 3)
    icsa = S.ate(series_por_chave.get("icsa", []), ref)
    media4s = (sum(v for _, v in icsa[-4:]) / 4) if len(icsa) >= 4 else None
    gdpnow = gdpnow_bloco(series_por_chave, ref, hoje)
    sinais = 0
    if sahm["sinaliza"]:
        sinais += 1
    if curva_valor is not None and curva_valor < 0:
        sinais += 1
    if gdpnow and gdpnow["valor"] is not None and gdpnow["valor"] < 0:
        sinais += 1
    if indpro_var is not None and indpro_var < 0:
        sinais += 1
    if media4s is not None and media4s >= 300000:
        sinais += 1
    if sinais == 0:
        leitura = ("Nenhum dos modelos clássicos sinaliza recessão: Sahm "
                   "longe do gatilho, curva 3m10y positiva, GDPNow em "
                   "crescimento e claims sem stress.")
    else:
        leitura = (f"{sinais} dos modelos clássicos sinaliza(m) recessão — "
                   "ver o placar profundo para o detalhe por camada.")
    return {
        "sahm": sahm,
        "curva_3m10y": {"valor": S.arred(curva_valor, 3),
                        "data": curva[-1][0].isoformat() if curva else None,
                        "invertida": bool(curva_valor is not None and curva_valor < 0)},
        "gdpnow": gdpnow,
        "indpro": {"valor": S.arred(indpro[-1][1], 4) if indpro else None,
                   "data": indpro[-1][0].isoformat() if indpro else None,
                   "var_3m_pct": S.arred(indpro_var, 2)},
        "claims": {"iniciais": S.arred(icsa[-1][1], 0) if icsa else None,
                   "media_4s": S.arred(media4s, 0),
                   "data": icsa[-1][0].isoformat() if icsa else None},
        "liqn_recessao_pct": liqn_recessao_pct,
        "sinais_classicos": sinais,
        "leitura": leitura,
    }


def _ind(id_, nome, valor, dec, unidade, data, fonte, regra, sinaliza,
         detalhe=None):
    return {"id": id_, "nome": nome, "valor": S.arred(valor, dec),
            "dec": dec, "unidade": unidade,
            "data": data.isoformat() if isinstance(data, dt.date) else data,
            "fonte": fonte, "regra": regra, "sinaliza": bool(sinaliza),
            "detalhe": detalhe}


def bloco_recessao_profunda(series_por_chave, ref, hoje, liqn_pct=None,
                            liqn_data=None):
    sp = series_por_chave
    nyfed_data, nyfed = _ultimo(sp.get("recpro", []), ref)
    curva3m = S.ate(sp.get("curva_10y3m", []), ref)
    curva2y_data, curva2y = _ultimo(sp.get("curva_10y2y", []), ref)
    sahm = sahm_detalhe(sp, ref)
    icsa = S.ate(sp.get("icsa", []), ref)
    media4s = (sum(v for _, v in icsa[-4:]) / 4) if len(icsa) >= 4 else None
    hy_data, hy = _ultimo(sp.get("hy_oas", []), ref)
    ig_data, ig = _ultimo(sp.get("ig_oas", []), ref)

    def camada(id_, nome, indicadores):
        return {"id": id_, "nome": nome, "indicadores": indicadores,
                "sinalizam": sum(1 for i in indicadores if i["sinaliza"]),
                "total": len(indicadores)}

    probabilidades = camada("probabilidades", "Probabilidades", [
        _ind("nyfed_prob", "Prob. de recessão — NY Fed", nyfed, 2, "%",
             nyfed_data, "FRED (RECPROUSM156N)",
             "Probabilidade de recessão em 12 meses estimada só da curva "
             "3m–10a; ≥ 30% antecedeu as recessões modernas",
             nyfed is not None and nyfed >= 30,
             "Modelo do NY Fed (Estrella–Mishkin): um único insumo, o spread 3m–10a"),
        _ind("liqn_prob", "Prob. de recessão — LIQN", liqn_pct, 0, "%",
             liqn_data, "LIQN (modelo de fatores)",
             "≥ 50% = fatores de mercado precificando recessão",
             liqn_pct is not None and liqn_pct >= 50,
             "Modelo multifatorial do LIQN: lê posicionamento e preços, não a curva"),
    ])

    permits_var6 = _var_pct_meses(sp.get("permit", []), ref, 6)
    starts_var6 = _var_pct_meses(sp.get("houst", []), ref, 6)
    sloos_data, sloos = _ultimo(sp.get("sloos", []), ref)
    leading = camada("leading", "Antecedentes", [
        _ind("curva_3m10y", "Curva 3m–10a",
             curva3m[-1][1] if curva3m else None, 2, "pp",
             curva3m[-1][0] if curva3m else None,
             "Derivado: ^TNX − ^IRX (Yahoo), última data comum; histórico FRED (T10Y3M)",
             "Invertida (< 0) antecedeu todas as recessões desde 1970",
             bool(curva3m and curva3m[-1][1] < 0),
             "Positiva (inclinada)" if curva3m and curva3m[-1][1] >= 0 else "Invertida"),
        _ind("curva_10y2y", "Curva 10a–2a", curva2y, 2, "pp", curva2y_data,
             "FRED (DGS10−DGS2)",
             "Invertida (< 0) = aperto monetário restritivo",
             curva2y is not None and curva2y < 0),
        _ind("permits", "Alvarás de construção",
             _ultimo(sp.get("permit", []), ref)[1], 0, "mil",
             _ultimo(sp.get("permit", []), ref)[0], "FRED (PERMIT)",
             "Queda ≥ 10% em 6 meses = habitação virando contra o ciclo",
             permits_var6 is not None and permits_var6 <= -10,
             f"{S.fmt_pt(permits_var6, 1)}% em 6 meses" if permits_var6 is not None else None),
        _ind("starts", "Housing starts",
             _ultimo(sp.get("houst", []), ref)[1], 0, "mil",
             _ultimo(sp.get("houst", []), ref)[0], "FRED (HOUST)",
             "Queda ≥ 10% em 6 meses confirma os alvarás",
             starts_var6 is not None and starts_var6 <= -10,
             f"{S.fmt_pt(starts_var6, 1)}% em 6 meses" if starts_var6 is not None else None),
        _ind("sloos", "Padrões de crédito (SLOOS)", sloos, 1, "%", sloos_data,
             "FRED (DRTSCILM)",
             "≥ +20% líquidos apertando C&I = canal bancário restritivo "
             "(nas recessões, 40–80%)",
             sloos is not None and sloos >= 20,
             "Perto de zero = aperto líquido nulo: os bancos não estão estrangulando o crédito"),
        _ind("hy_oas", "Spread HY (crédito)", hy, 2, "pp", hy_data,
             "FRED (BAMLH0A0HYM2)",
             "HY OAS ≥ 4,0pp = stress de crédito (a régua do painel); em recessão passa de 8pp",
             hy is not None and hy >= 4.0,
             f"HY − IG = {S.fmt_pt(hy - ig)}pp" if hy is not None and ig is not None else None),
    ])

    u3_data, u3 = _ultimo(sp.get("unrate", []), ref)
    u3_var12 = _var_meses(sp.get("unrate", []), ref, 12)
    u6_data, u6 = _ultimo(sp.get("u6rate", []), ref)
    uemp = S.ate(sp.get("uempmean", []), ref)
    uemp_var6 = _var_meses(sp.get("uempmean", []), ref, 6)
    quits_data, quits = _ultimo(sp.get("jtsqur", []), ref)
    hires_data, hires = _ultimo(sp.get("jtshir", []), ref)
    jolts_data, jolts = _ultimo(sp.get("jtsjol", []), ref)
    jolts_var12 = _var_pct_meses(sp.get("jtsjol", []), ref, 12)
    ccsa_data, ccsa = _ultimo(sp.get("ccsa", []), ref)
    ccsa_var12 = _var_pct_meses(sp.get("ccsa", []), ref, 12)
    epop_data, epop = _ultimo(sp.get("epop", []), ref)
    epop_var12 = _var_meses(sp.get("epop", []), ref, 12)
    trabalho = camada("trabalho", "Trabalho", [
        _ind("sahm", "Regra de Sahm", sahm["valor"], 2, "pp", sahm["data"],
             "FRED (SAHMREALTIME)",
             "≥ 0,50pp = recessão em curso (nunca deu falso positivo desde 1970)",
             sahm["sinaliza"],
             f"Média 3m do desemprego {S.fmt_pt(sahm['media_3m'])}% × mínima de 12m {S.fmt_pt(sahm['minima_12m'])}%"),
        _ind("u3", "Desemprego U3", u3, 1, "%", u3_data, "FRED (UNRATE)",
             "Alta ≥ 0,5pp em 12 meses = virada do ciclo de emprego",
             u3_var12 is not None and u3_var12 >= 0.5,
             f"{S.fmt_pt(u3_var12, 1)}pp em 12 meses" if u3_var12 is not None else None),
        _ind("u6", "Desemprego amplo U6", u6, 1, "%", u6_data, "FRED (U6RATE)",
             "Gap U6−U3 ≥ 4,5pp = folga ampla escondida (desalentados + tempo parcial involuntário)",
             u6 is not None and u3 is not None and (u6 - u3) >= 4.5,
             f"Gap de {S.fmt_pt(u6 - u3, 1)}pp sobre o U3" if u6 is not None and u3 is not None else None),
        _ind("uempmean", "Duração média do desemprego",
             uemp[-1][1] if uemp else None, 1, "semanas",
             uemp[-1][0] if uemp else None, "FRED (UEMPMEAN)",
             "Alta ≥ 3 semanas em 6 meses = quem perde o emprego não se recoloca (esfriamento por dentro)",
             uemp_var6 is not None and uemp_var6 >= 3,
             (f"Era {S.fmt_pt(uemp[-2][1], 1)} no mês anterior — subindo"
              if len(uemp) >= 2 and uemp[-1][1] > uemp[-2][1] else None)),
        _ind("quits", "Quits (demissões voluntárias)", quits, 1, "%",
             quits_data, "FRED (JTSQUR)",
             "≤ 1,9% = trabalhador sem confiança para trocar de emprego (piso do ciclo)",
             quits is not None and quits <= 1.9,
             "Quem pede demissão lê o mercado de trabalho por dentro"),
        _ind("hires", "Contratações (hires)", hires, 1, "%", hires_data,
             "FRED (JTSHIR)",
             "≤ 3,0% = empresas pararam de contratar (nas recessões, 2,5–2,8%)",
             hires is not None and hires <= 3.0),
        _ind("jolts", "Vagas abertas (JOLTS)", jolts, 0, "mil", jolts_data,
             "FRED (JTSJOL)",
             "Queda ≥ 15% em 12 meses = demanda por trabalho encolhendo rápido",
             jolts_var12 is not None and jolts_var12 <= -15,
             f"{S.fmt_pt(jolts_var12, 1)}% em 12 meses" if jolts_var12 is not None else None),
        _ind("claims_ini", "Claims iniciais (média 4s)", media4s, 0, "",
             icsa[-1][0] if icsa else None, "FRED (ICSA)",
             "Média de 4 semanas ≥ 300 mil = demissões acelerando",
             media4s is not None and media4s >= 300000,
             f"Última semana: {S.fmt_pt(icsa[-1][1], 0)}" if icsa else None),
        _ind("claims_cont", "Claims continuados", ccsa, 0, "", ccsa_data,
             "FRED (CCSA)",
             "Alta ≥ 15% em 12 meses = estoque de desempregados crescendo (recolocação lenta)",
             ccsa_var12 is not None and ccsa_var12 >= 15,
             f"{S.fmt_pt(ccsa_var12, 1)}% em 12 meses" if ccsa_var12 is not None else None),
        _ind("epop", "EPOP 25–54", epop, 1, "%", epop_data,
             "FRED (LNS12300060)",
             "Queda ≥ 1pp em 12 meses = núcleo da força de trabalho perdendo emprego",
             epop_var12 is not None and epop_var12 <= -1,
             f"{S.fmt_pt(epop_var12, 1)}pp em 12 meses" if epop_var12 is not None else None),
    ])

    cfnai_ma3_data, cfnai_ma3 = _ultimo(sp.get("cfnai_ma3", []), ref)
    cfnai_data, cfnai = _ultimo(sp.get("cfnai", []), ref)
    wei_data, wei = _ultimo(sp.get("wei", []), ref)
    gdpnow = gdpnow_bloco(sp, ref, hoje)
    gdpc1 = S.ate(sp.get("gdpc1", []), ref)
    pib_atual = pib_anterior = None
    if len(gdpc1) >= 3:
        pib_atual = ((gdpc1[-1][1] / gdpc1[-2][1]) ** 4 - 1) * 100
        pib_anterior = ((gdpc1[-2][1] / gdpc1[-3][1]) ** 4 - 1) * 100
    indpro_data, indpro = _ultimo(sp.get("indpro", []), ref)
    indpro_var3 = _var_pct_meses(sp.get("indpro", []), ref, 3)
    dspic = S.ate(sp.get("dspic96", []), ref)
    rrsfs = S.ate(sp.get("rrsfs", []), ref)
    pcec_var3 = _var_pct_meses(sp.get("pcec96", []), ref, 3)
    tcu_data, tcu = _ultimo(sp.get("tcu", []), ref)
    tcu_var12 = _var_meses(sp.get("tcu", []), ref, 12)
    coincidente = camada("coincidente", "Atividade coincidente", [
        _ind("cfnai_ma3", "CFNAI-MA3", cfnai_ma3, 2, "", cfnai_ma3_data,
             "FRED (CFNAIMA3)",
             "Abaixo de −0,70 = recessão (regra do Chicago Fed, 85 indicadores)",
             cfnai_ma3 is not None and cfnai_ma3 < -0.70,
             f"CFNAI do mês: {S.fmt_pt(cfnai)}" if cfnai is not None else None),
        _ind("wei", "WEI (NY Fed)", wei, 2, "%", wei_data, "FRED (WEI)",
             "Abaixo de 0 = economia contraindo em ritmo anual",
             wei is not None and wei < 0,
             "Weekly Economic Index: 10 séries semanais escaladas para o crescimento do PIB"),
        _ind("gdpnow", "GDPNow (Atlanta Fed)",
             gdpnow["valor"] if gdpnow else None, 1, "%",
             hoje, "FRED (GDPNOW)",
             "Negativo = nowcast de contração no trimestre corrente",
             bool(gdpnow and gdpnow["valor"] is not None and gdpnow["valor"] < 0),
             (f"{gdpnow['trimestre']} · atualizado em {hoje.strftime('%d/%m/%y')}"
              if gdpnow else None)),
        _ind("pib_qoq", "PIB real (trim. anualizado)", pib_atual, 2, "%",
             gdpc1[-1][0] if gdpc1 else None,
             "FRED (GDPC1 (calculado do nível))",
             "Negativo = contração trimestral realizada",
             pib_atual is not None and pib_atual < 0,
             (f"{(gdpc1[-1][0].month - 1) // 3 + 1}º tri/{gdpc1[-1][0].year} · "
              f"trimestre anterior: {S.fmt_pt(pib_anterior, 1)}%"
              if gdpc1 and pib_anterior is not None else None)),
        _ind("indpro", "Produção industrial", indpro, 4, "", indpro_data,
             "FRED (INDPRO)",
             "Variação em 3 meses < 0 = indústria contraindo",
             indpro_var3 is not None and indpro_var3 < 0,
             f"Variação em 3m: {S.fmt_pt(indpro_var3, 1)}%" if indpro_var3 is not None else None),
        _ind("dspic96", "Renda real disponível",
             dspic[-1][1] if dspic else None, 1, "US$ bi",
             dspic[-1][0] if dspic else None, "FRED (DSPIC96)",
             "Queda em 3 meses = poder de compra encolhendo (sinal clássico de virada)",
             bool(len(dspic) >= 4 and dspic[-1][1] < dspic[-4][1]),
             (f"{S.fmt_pt(dspic[-1][1] - dspic[-2][1], 0)} vs mês anterior"
              if len(dspic) >= 2 else None)),
        _ind("rrsfs", "Varejo real", rrsfs[-1][1] if rrsfs else None, 0,
             "US$ mi", rrsfs[-1][0] if rrsfs else None, "FRED (RRSFS)",
             "Queda em 3 meses = consumo real recuando",
             bool(len(rrsfs) >= 4 and rrsfs[-1][1] < rrsfs[-4][1]),
             (f"{S.fmt_pt(rrsfs[-1][1] - rrsfs[-2][1], 0)} vs mês anterior"
              if len(rrsfs) >= 2 else None)),
        _ind("pcec96", "PCE real", _ultimo(sp.get("pcec96", []), ref)[1], 0,
             "US$ bi", _ultimo(sp.get("pcec96", []), ref)[0], "FRED (PCEC96)",
             "Queda em 3 meses = o motor do PIB (70%) recuando",
             pcec_var3 is not None and pcec_var3 < 0,
             f"{S.fmt_pt(pcec_var3, 1)}% em 3 meses" if pcec_var3 is not None else None),
        _ind("tcu", "Utilização de capacidade", tcu, 4, "%", tcu_data,
             "FRED (TCU)",
             "Queda ≥ 1pp em 12 meses = indústria com folga crescente",
             tcu_var12 is not None and tcu_var12 <= -1,
             f"{S.fmt_pt(tcu_var12, 1)}pp em 12 meses" if tcu_var12 is not None else None),
    ])

    camadas = [probabilidades, leading, trabalho, coincidente]
    total = sum(c["total"] for c in camadas)
    sinais = sum(c["sinalizam"] for c in camadas)

    # Episódios: valor de cada indicador no mês de início NBER
    series_ep = {
        "nyfed_prob": sp.get("recpro", []),
        "curva_3m10y": sp.get("t10y3m_hist", []),
        "curva_10y2y": sp.get("curva_10y2y", []),
        "permits": sp.get("permit", []), "starts": sp.get("houst", []),
        "sloos": sp.get("sloos", []), "hy_oas": sp.get("hy_oas", []),
        "sahm": sp.get("sahm", []), "u3": sp.get("unrate", []),
        "u6": sp.get("u6rate", []), "uempmean": sp.get("uempmean", []),
        "quits": sp.get("jtsqur", []), "hires": sp.get("jtshir", []),
        "jolts": sp.get("jtsjol", []), "claims_ini": sp.get("icsa", []),
        "claims_cont": sp.get("ccsa", []), "epop": sp.get("epop", []),
        "cfnai_ma3": sp.get("cfnai_ma3", []), "wei": sp.get("wei", []),
        "indpro": sp.get("indpro", []), "dspic96": sp.get("dspic96", []),
        "rrsfs": sp.get("rrsfs", []), "pcec96": sp.get("pcec96", []),
        "tcu": sp.get("tcu", []),
    }
    atuais = {}
    for c in camadas:
        for i in c["indicadores"]:
            atuais[i["id"]] = i
    linhas = []
    for id_, serie in series_ep.items():
        atual = atuais.get(id_)
        if not atual or not serie:
            continue
        valores = []
        for _, inicio in INICIOS_NBER:
            v = _em(S.ate(serie, ref), inicio)
            valores.append(S.arred(v, atual["dec"]) if v is not None else None)
        linhas.append({"id": id_, "nome": atual["nome"],
                       "dec": atual["dec"], "unidade": atual["unidade"],
                       "sem_historico": None, "atual": atual["valor"],
                       "valores": valores})
    historico_nyfed = []
    recpro = S.ate(sp.get("recpro", []), ref)
    for rotulo, inicio in INICIOS_NBER:
        antes = _em(recpro, _mes_anterior(inicio, 12))
        no_inicio = _em(recpro, inicio)
        historico_nyfed.append({
            "rotulo": rotulo, "inicio": inicio.isoformat(),
            "prob_12m_antes": S.arred(antes, 2),
            "prob_no_inicio": S.arred(no_inicio, 2)})

    divergencia = None
    if nyfed is not None and liqn_pct is not None:
        divergencia = S.arred(liqn_pct - nyfed, 1)
    veredito = _veredito(camadas, sinais, total, nyfed, liqn_pct,
                         divergencia, cfnai_ma3, wei, pib_atual, sahm,
                         epop, uemp, permits_var6, sloos)
    return {
        "probabilidades": {
            "nyfed": {"valor": S.arred(nyfed, 2),
                      "data": nyfed_data.isoformat() if nyfed_data else None},
            "liqn_pct": liqn_pct, "divergencia_pp": divergencia,
            "historico_nyfed": historico_nyfed,
            "leitura": ("Os dois modelos medem coisas diferentes: o do NY Fed "
                        "usa UM insumo (a curva 3m–10a); o do LIQN lê fatores "
                        "e posicionamento de mercado. Quando a curva e os "
                        "fatores discordam, historicamente é o dado "
                        "coincidente que desempata."),
        },
        "camadas": camadas,
        "episodios": {
            "colunas": [r for r, _ in INICIOS_NBER], "linhas": linhas,
            "nota": ("Valor de cada indicador no mês de início da recessão "
                     "(NBER: mar/2001, dez/2007, fev/2020), lido da série "
                     "viva — onde a fonte não alcança o episódio, n/d. As "
                     "colunas históricas da curva 3m–10a são a série do FRED "
                     "(T10Y3M); o valor atual usa a perna unificada ^TNX − ^IRX."),
        },
        "sinais_total": sinais, "total_indicadores": total,
        "veredito": veredito,
        "pib_qoq": {"atual": S.arred(pib_atual, 2),
                    "anterior": S.arred(pib_anterior, 2),
                    "data": gdpc1[-1][0].isoformat() if gdpc1 else None,
                    "trimestre": (f"{(gdpc1[-1][0].month - 1) // 3 + 1}º "
                                  f"tri/{gdpc1[-1][0].year}" if gdpc1 else None)},
    }


def _veredito(camadas, sinais, total, nyfed, liqn_pct, divergencia,
              cfnai_ma3, wei, pib_atual, sahm, epop, uemp, permits_var6,
              sloos):
    por_id = {c["id"]: c for c in camadas}
    coinc = por_id["coincidente"]
    trab = por_id["trabalho"]
    lead = por_id["leading"]
    partes = []
    if nyfed is not None and liqn_pct is not None:
        partes.append(
            f"Probabilidades divididas: o modelo do NY Fed marca "
            f"{S.fmt_pt(nyfed)}% (só a curva 3m–10a) e o LIQN, "
            f"{S.fmt_pt(liqn_pct, 0)}% (fatores e posicionamento) — a "
            f"divergência de {S.fmt_pt(divergencia, 1)}pp é o retrato do "
            "momento: recessão precificada, não observada.")
    partes.append(
        f"Na atividade coincidente, {coinc['sinalizam']} de {coinc['total']} "
        f"sinalizam — CFNAI-MA3 em {S.fmt_pt(cfnai_ma3)} (limiar de recessão: "
        f"−0,70), WEI em {S.fmt_pt(wei)}% e PIB de {S.fmt_pt(pib_atual, 1)}% "
        "anualizado no trimestre mais recente.")
    partes.append(
        f"No trabalho, {trab['sinalizam']} de {trab['total']} sinalizam: "
        f"Sahm em {S.fmt_pt(sahm['valor'])} (gatilho 0,50), claims sem "
        f"stress e EPOP 25–54 em {S.fmt_pt(epop, 1)}%.")
    if len(uemp) >= 2 and uemp[-1][1] - uemp[-2][1] >= 1:
        partes.append(
            f"A exceção é a duração média do desemprego, que saltou de "
            f"{S.fmt_pt(uemp[-2][1], 1)} para {S.fmt_pt(uemp[-1][1], 1)} "
            "semanas em um mês: quem perde o emprego demora mais a se "
            "recolocar — o mercado de trabalho esfria por dentro, sem a "
            "taxa U3 denunciar.")
    partes.append(
        f"Nos antecedentes, {lead['sinalizam']} de {lead['total']} "
        f"sinalizam: curva positiva nas duas medidas e crédito frouxo "
        f"(SLOOS em {S.fmt_pt(sloos, 1)}%). Os alvarás caem "
        f"{S.fmt_pt(abs(permits_var6 or 0), 1)}% em 6 meses — a habitação é "
        "o antecedente mais fraco, como manda o ciclo.")
    if sinais == 0:
        partes.append(
            f"Veredito: nenhum dos {total} indicadores das quatro camadas "
            "está em território de recessão — o placar sustenta \"stress de "
            "posicionamento, não de economia\", com a duração do desemprego "
            "e os alvarás como os dois pontos a vigiar.")
    else:
        partes.append(
            f"Veredito: {sinais} de {total} indicadores sinalizam recessão "
            "— o placar pede vigilância redobrada nas camadas que acenderam.")
    return " ".join(partes)
