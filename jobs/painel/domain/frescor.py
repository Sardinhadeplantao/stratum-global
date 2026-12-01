# -*- coding: utf-8 -*-
"""Selo de frescor por bloco (verde/âmbar/vermelho).

Regras recuperadas do painel atual (auditoria de frescor de 01/12/2026):
- lag_real_dias conta dias de semana (seg–sex) entre a data da observação
  e a data da coleta;
- diária: verde lag ≤ 1; âmbar lag = 2; vermelho lag ≥ 3;
- semanal: verde lag ≤ 5; âmbar 6–10; vermelho ≥ 11 (o limiar de vermelho
  semanal não tem ponto de produção — interpolado como "duas semanas de
  publicação perdidas"; registrado no relatório);
- mensal/trimestral: calendário — verde enquanto a coleta está até o dia
  esperado da publicação seguinte (início do período de referência + 2
  períodos, no dia `dia_esperado`); âmbar depois disso; vermelho só sem
  dado;
- sem dado (data None): vermelho;
- blocos ainda não coletados neste sistema (Fase 2): status "pendente",
  fora da contagem — mostrar o que não se mede, nunca fingir frescor.
"""
import datetime as dt

from . import calendario as CAL

# (id, bloco, aba, fonte, cadência, lag_esperado texto, dia_esperado)
BLOCOS = [
    ("termometro", "Termômetro de stress", "Hoje", "CBOE + FRED + Yahoo", "diaria", "fechamento do dia (D+0/D+1)", None),
    ("fear_greed", "Fear & Greed próprio", "Hoje", "calculado (Fase 2)", "diaria", "fechamento do dia (D+0/D+1)", None),
    ("volatilidade", "Família de volatilidade", "Stress & Vol", "CBOE + Yahoo", "diaria", "fechamento do dia (D+0)", None),
    ("curva_vol", "Curva de volatilidade", "Stress & Vol", "CBOE", "diaria", "fechamento do dia (D+0)", None),
    ("fx_vol", "Vol realizada de câmbio", "Stress & Vol", "Yahoo", "diaria", "fechamento do dia (D+0)", None),
    ("vrp", "VRP (prêmio de vol)", "Stress & Vol", "CBOE + Yahoo", "diaria", "fechamento do dia (D+0)", None),
    ("credito", "Crédito (OAS)", "Stress & Vol", "FRED (ICE BofA)", "diaria", "D+1 (publicação ICE/FRED)", None),
    ("fed_probs", "Probabilidades do Fed", "Juros & Macro", "Yahoo (ZQ) + FRED", "diaria", "coleta do dia", None),
    ("juros_curva", "Curva de juros", "Juros & Macro", "FRED (DGS)", "diaria", "D+1 (publicação FRED)", None),
    ("funding", "Funding (EFFR/SOFR/IORB)", "Juros & Macro", "FRED", "diaria", "D+1 (publicação FRED)", None),
    ("premio_prazo", "Prêmio de prazo 10a", "Juros & Macro", "FRED (Kim-Wright)", "semanal", "publicação semanal do Fed — lag estrutural de ~1 semana, datado", None),
    ("valuacao", "Valuation (Shiller próprio)", "Valuation", "Shiller/Yale + Yahoo + FRED", "diaria", "fechamento do dia (preço) × lucro do registro", None),
    ("valuacao_ps", "P/S (congelado)", "Valuation", "sem insumo gratuito", "diaria", "congelado — sem insumo gratuito", None),
    ("bandas_sp", "Bandas do S&P 500", "Valuation", "Shiller/Yale + Yahoo", "diaria", "fechamento do dia", None),
    ("inflacao", "Inflação", "Juros & Macro", "FRED (BLS/BEA)", "mensal", "publicação mensal (CPI ~dia 10–15; PCE ~fim do mês)", 28),
    ("breakevens", "Breakevens", "Juros & Macro", "FRED (TIPS)", "diaria", "D+1 (publicação FRED)", None),
    ("expectativas", "Expectativas de inflação", "Juros & Macro", "FRED (Fase 2)", "mensal", "janela mensal da decomposição", 20),
    ("recessao_profunda", "Recessão (placar)", "Juros & Macro", "FRED (Fase 2)", "mensal", "publicação mensal", 30),
    ("pib", "PIB", "Juros & Macro", "FRED/BEA", "trimestral", "publicação trimestral do BEA", 30),
    ("sahm", "Regra de Sahm", "Juros & Macro", "FRED", "mensal", "com o relatório de emprego (início do mês)", 10),
    ("gdpnow", "GDPNow", "Juros & Macro", "Atlanta Fed (Fase 2)", "diaria", "leitura da coleta de hoje", None),
    ("trabalho", "Trabalho", "Juros & Macro", "FRED (BLS)", "mensal", "relatório de emprego (1ª sexta do mês)", 10),
    ("trabalho_amplo", "Trabalho amplo", "Juros & Macro", "FRED (Fase 2)", "mensal", "relatório de emprego (1ª sexta do mês)", 10),
    ("claims", "Claims semanais", "Juros & Macro", "FRED (DOL)", "semanal", "quinta-feira (semana encerrada no sábado)", None),
    ("consumo", "Consumo", "Juros & Macro", "FRED (Fase 2)", "mensal", "publicação mensal", 28),
    ("habitacao", "Habitação", "Juros & Macro", "FRED (Fase 2)", "mensal", "publicação mensal", 20),
    ("liquidez", "Liquidez (Fed)", "Juros & Macro", "FRED (Fase 2)", "semanal", "semanal (H.4.1 às quintas; NFCI às quartas)", None),
    ("fiscal", "Fiscal", "Juros & Macro", "FRED (Fase 2)", "mensal", "publicação mensal/trimestral do Tesouro via FRED", 20),
    ("credito_bancario", "Crédito bancário", "Juros & Macro", "FRED (Fase 2)", "semanal", "semanal (H.8 às sextas)", None),
    ("m2", "M2", "Juros & Macro", "FRED (Fase 2)", "mensal", "publicação mensal", 28),
    ("case_shiller", "Case-Shiller", "Juros & Macro", "FRED (Fase 2)", "mensal", "publicação mensal (lag de ~2 meses da fonte)", 30),
    ("liqn", "LIQN (fatores)", "Hoje", "LIQN MCP (Fase 2)", "diaria", "sessão mais recente da fonte", None),
    ("rrg", "RRG setorial", "Hoje", "Yahoo (Fase 2)", "diaria", "fechamento do dia", None),
    ("internos", "Internos de mercado", "Hoje", "Yahoo (Fase 2)", "diaria", "fechamento do dia", None),
    ("breadth", "Breadth S&P 500", "Hoje", "calculado (Fase 2)", "diaria", "fechamento do dia", None),
    ("cross_asset", "Cross-asset", "Hoje", "Yahoo (Fase 2)", "diaria", "fechamento do dia", None),
    ("niveis", "Níveis do analista", "Hoje", "calculado", "diaria", "fechamento do dia", None),
    ("ici", "Fluxos ICI", "Hoje", "ICI (entrada manual)", "semanal", "semanal (estimativas do ICI, quartas)", None),
]

# Blocos implementados na Fase 1 (os demais entram como "pendente").
IMPLEMENTADOS = {
    "termometro", "volatilidade", "curva_vol", "fx_vol", "vrp", "credito",
    "fed_probs", "juros_curva", "funding", "premio_prazo", "valuacao",
    "valuacao_ps", "bandas_sp", "inflacao", "breakevens", "pib", "sahm",
    "trabalho", "claims", "niveis",
}


def _prazo_calendario(data_obs, cadencia, dia_esperado):
    """Data-limite da próxima publicação esperada (mensal/trimestral)."""
    if cadencia == "mensal":
        meses = 2
    elif cadencia == "trimestral":
        meses = 6
    else:
        return None
    ano = data_obs.year + (data_obs.month - 1 + meses) // 12
    mes = (data_obs.month - 1 + meses) % 12 + 1
    dia = min(dia_esperado or 28, 28)
    return dt.date(ano, mes, dia)


def _status_e_detalhe(cadencia, data_obs, data_coleta, dia_esperado,
                      congelado=False):
    if data_obs is None:
        return "vermelho", None, "Sem dado nesta coleta."
    lag = CAL.dias_uteis_entre(data_obs, data_coleta)
    if cadencia == "diaria":
        if lag <= 1:
            status = "verde"
            detalhe = ("Valor de hoje." if lag == 0 else
                       f"Atualizado há {lag} dia útil.")
        elif lag == 2:
            status = "ambar"
            detalhe = ("Série diária sem atualização há 2 dias úteis — "
                       "atenção (regra: 2 dias úteis).")
        else:
            status = "vermelho"
            detalhe = (f"Série diária sem atualização há {lag} dias úteis — "
                       f"defasada (regra: 3 ou mais dias úteis).")
    elif cadencia == "semanal":
        if lag <= 5:
            status = "verde"
            detalhe = f"Atualizado há {lag} dias úteis."
        elif lag <= 10:
            status = "ambar"
            detalhe = (f"Série semanal sem atualização há {lag} dias úteis — "
                       f"atenção.")
        else:
            status = "vermelho"
            detalhe = (f"Série semanal sem atualização há {lag} dias úteis — "
                       f"defasada (duas publicações perdidas).")
    else:  # mensal / trimestral: calendário
        prazo = _prazo_calendario(data_obs, cadencia, dia_esperado)
        ref = f"{data_obs.month:02d}/{str(data_obs.year)[2:]}"
        if data_coleta <= prazo:
            status = "verde"
            detalhe = (f"Referência {ref} — publicação do valor seguinte "
                       f"esperada até o dia {prazo.day} deste período.")
        else:
            status = "ambar"
            detalhe = (f"Referência {ref} — mais de um período sem "
                       f"publicação nova: defasado pelo calendário da fonte.")
    if congelado:
        detalhe += (" P/S congelado: sem insumo gratuito — valor preservado "
                    "com carimbo, nunca recalculado.")
    return status, lag, detalhe


def selo(datas_por_bloco, data_coleta):
    """Monta a lista do selo. datas_por_bloco: {id: data_obs ou None}.

    Blocos fora de IMPLEMENTADOS entram como "pendente" (Fase 2), sem
    contagem de verde/âmbar/vermelho.
    """
    saida = []
    for bid, bloco, aba, fonte, cadencia, lag_esp, dia_esp in BLOCOS:
        if bid not in IMPLEMENTADOS:
            saida.append({
                "id": bid, "bloco": bloco, "aba": aba, "fonte": fonte,
                "data": None, "cadencia": cadencia, "dia_esperado": dia_esp,
                "lag_esperado": lag_esp, "lag_real_dias": None,
                "status": "pendente",
                "detalhe": "Fase 2 — bloco ainda não coletado neste sistema.",
            })
            continue
        data_obs = datas_por_bloco.get(bid)
        status, lag, detalhe = _status_e_detalhe(
            cadencia, data_obs, data_coleta, dia_esp,
            congelado=(bid == "valuacao_ps"))
        saida.append({
            "id": bid, "bloco": bloco, "aba": aba, "fonte": fonte,
            "data": data_obs.isoformat() if data_obs else None,
            "cadencia": cadencia, "dia_esperado": dia_esp,
            "lag_esperado": lag_esp, "lag_real_dias": lag,
            "status": status, "detalhe": detalhe,
        })
    return saida


def resumo_selo(selo_lista):
    contagem = {"verde": 0, "ambar": 0, "vermelho": 0, "pendente": 0}
    for b in selo_lista:
        contagem[b["status"]] = contagem.get(b["status"], 0) + 1
    return contagem
