# -*- coding: utf-8 -*-
"""FedWatch derivado dos futuros ZQ — método de Kuttner.

A taxa implícita do contrato do mês da reunião mistura os dias antes e
depois da decisão. Kuttner desembute a taxa pós-reunião usando o contrato
do mês ANTERIOR como taxa pré-reunião (a ausência desse contrato foi a
causa do bug corrigido em 01/12/2026):

    taxa_pos = (taxa_mes × dias_no_mês − taxa_pre × dia_da_reunião)
               / (dias_no_mês − dia_da_reunião)

Probabilidades: compara-se taxa_pos com o ponto médio da faixa atual.
Alta implícita entre 0 e 25bp → P(25) = alta/25; entre 25 e 50bp →
P(50) = (alta−25)/25. Cortes simétricos. Sem mudança é o resíduo.
"""
import calendar
import datetime as dt

# Calendário FOMC (reuniões com decisão) — 2026 e 2027.
REUNIOES_FOMC = [
    dt.date(2026, 1, 28), dt.date(2026, 3, 18), dt.date(2026, 4, 29),
    dt.date(2026, 6, 17), dt.date(2026, 7, 29), dt.date(2026, 9, 16),
    dt.date(2026, 10, 28), dt.date(2026, 12, 9),
    dt.date(2027, 1, 27), dt.date(2027, 3, 17), dt.date(2027, 4, 28),
    dt.date(2027, 6, 16), dt.date(2027, 7, 28), dt.date(2027, 9, 15),
    dt.date(2027, 10, 27), dt.date(2027, 12, 8),
]

LETRAS_MES = {1: "F", 2: "G", 3: "H", 4: "J", 5: "K", 6: "M",
              7: "N", 8: "Q", 9: "U", 10: "V", 11: "X", 12: "Z"}


def codigo_contrato(ano, mes):
    """Código CME do ZQ: ZQ + letra do mês + último dígito do ano."""
    return f"ZQ{LETRAS_MES[mes]}{ano % 10}"


def simbolo_yahoo(ano, mes):
    return f"ZQ{LETRAS_MES[mes]}{ano % 100:02d}.CBT"


def proxima_reuniao(hoje):
    for r in REUNIOES_FOMC:
        if r >= hoje:
            return r
    return None


def mes_anterior(ano, mes):
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)


def taxa_pos_reuniao(taxa_pre, taxa_mes, reuniao):
    dias_no_mes = calendar.monthrange(reuniao.year, reuniao.month)[1]
    dia = reuniao.day
    return (taxa_mes * dias_no_mes - taxa_pre * dia) / (dias_no_mes - dia)


def probabilidades(taxa_pos, faixa_inferior, faixa_superior):
    """Probabilidades de alta/corte de 25/50bp a partir da taxa pós-reunião."""
    ponto_medio = (faixa_inferior + faixa_superior) / 2.0
    delta_bp = (taxa_pos - ponto_medio) * 100.0
    p = {"p_alta_25": None, "p_alta_50": None, "p_sem_mudanca": None,
         "p_corte_25": None, "p_corte_50": None}
    if delta_bp >= 50:
        p["p_alta_50"] = 100.0
    elif delta_bp >= 25:
        p["p_alta_50"] = (delta_bp - 25) / 25 * 100
        p["p_alta_25"] = 100.0 - p["p_alta_50"]
    elif delta_bp >= 0:
        p["p_alta_25"] = delta_bp / 25 * 100
        p["p_sem_mudanca"] = 100.0 - p["p_alta_25"]
    elif delta_bp >= -25:
        p["p_corte_25"] = -delta_bp / 25 * 100
        p["p_sem_mudanca"] = 100.0 - p["p_corte_25"]
    elif delta_bp >= -50:
        p["p_corte_50"] = (-delta_bp - 25) / 25 * 100
        p["p_corte_25"] = 100.0 - p["p_corte_50"]
    else:
        p["p_corte_50"] = 100.0
    return {k: (round(v, 1) if v is not None else None) for k, v in p.items()}


def fedwatch(strip, faixa_inferior, faixa_superior, effr, hoje):
    """Bloco fed_probs.cme a partir do strip ZQ.

    strip: dict {(ano, mes): {"preco": float, "data": date}}.
    Devolve None se faltar o contrato do mês da reunião ou do anterior.
    """
    reuniao = proxima_reuniao(hoje)
    if reuniao is None:
        return None
    chave_mes = (reuniao.year, reuniao.month)
    chave_pre = mes_anterior(*chave_mes)
    if chave_mes not in strip or chave_pre not in strip:
        return None
    # taxas arredondadas a 3 casas (como exibidas) antes do Kuttner:
    # reproduz a produção (taxa_pre 3,882 → taxa_pos 4,154 → 88,4/11,6)
    taxa_mes = round(100.0 - strip[chave_mes]["preco"], 3)
    taxa_pre = round(100.0 - strip[chave_pre]["preco"], 3)
    taxa_pos = taxa_pos_reuniao(taxa_pre, taxa_mes, reuniao)
    probs = probabilidades(taxa_pos, faixa_inferior, faixa_superior)
    faixa_bps = f"{int(round(faixa_inferior * 100))}-{int(round(faixa_superior * 100))}"
    return {
        "reuniao_data": reuniao.isoformat(),
        "faixa_atual_bps": faixa_bps,
        "faixa_superior": faixa_superior,
        "fed_funds_efetivo": effr,
        "taxa_pre": round(taxa_pre, 3),
        "taxa_mes": round(taxa_mes, 3),
        "taxa_pos": round(taxa_pos, 3),
        **probs,
        "contrato_mes": codigo_contrato(*chave_mes),
        "contrato_anterior": codigo_contrato(*chave_pre),
        "fonte": ("CME FedWatch derivada dos futuros ZQ (Yahoo Finance) — "
                  "método de Kuttner: taxa do mês da reunião desembutida "
                  "pelos dias até a reunião"),
        "data": strip[chave_mes]["data"].isoformat(),
    }


def taxa_terminal(strip):
    """Maior taxa implícita do strip e seu vencimento (leitura do strip)."""
    if not strip:
        return None
    (ano, mes), dados = max(strip.items(), key=lambda kv: 100.0 - kv[1]["preco"])
    return {"taxa_terminal_precificada": round(100.0 - dados["preco"], 3),
            "taxa_terminal_vencimento": f"{ano:04d}-{mes:02d}"}
