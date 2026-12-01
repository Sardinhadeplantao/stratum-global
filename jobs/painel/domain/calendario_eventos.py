# -*- coding: utf-8 -*-
"""Calendário de divulgações e boletim factual.

FOMC: agenda oficial do Federal Reserve (federalreserve.gov,
verificada em 01/12/2026). Demais divulgações: janela esperada a
partir da última publicação + cadência da fonte — rotulada como
esperada, nunca como data oficial (o BLS/BEA publica a agenda exata;
quando a data exata importa, o selo de frescor mostra a idade real).
O boletim é factual: frases geradas dos blocos do snapshot, sem
opinião (a camada de análise é a Fase 3).
"""
import datetime as dt

from . import series as S

# Reuniões do FOMC (dia da decisão) — agenda oficial do Fed.
FOMC = [
    dt.date(2026, 12, 9), dt.date(2027, 1, 27), dt.date(2027, 3, 17),
    dt.date(2027, 4, 28), dt.date(2027, 6, 16), dt.date(2027, 7, 28),
    dt.date(2027, 9, 15), dt.date(2027, 10, 27), dt.date(2027, 12, 8),
]
FOMC_FONTE = "Federal Reserve — agenda oficial do FOMC (federalreserve.gov)"

DIVULGACOES = [
    ("cpi", "CPI (BLS)", "mensal", 12),
    ("pce", "PCE (BEA)", "mensal", 27),
    ("payems", "Relatório de emprego (BLS)", "mensal", 3),
    ("gdp", "PIB (BEA)", "trimestral", 28),
    ("icsa", "Claims semanais (DOL)", "semanal", 4),
]


def _proxima_janela(ultima_data, cadencia, dia_tipico, hoje):
    if ultima_data is None:
        return None
    if cadencia == "semanal":
        # próxima quinta-feira
        dias = (3 - hoje.weekday()) % 7 or 7
        return hoje + dt.timedelta(days=dias)
    meses = 1 if cadencia == "mensal" else 3
    ano = ultima_data.year + (ultima_data.month - 1 + meses) // 12
    mes = (ultima_data.month - 1 + meses) % 12 + 1
    # publicação do período seguinte ocorre ~1 mês depois do fim dele
    ano2 = ano + (mes // 12)
    mes2 = mes % 12 + 1
    try:
        return dt.date(ano2, mes2, dia_tipico)
    except ValueError:
        return dt.date(ano2, mes2, 28)


def calendario(series_por_chave, ref, hoje):
    eventos = []
    for data in FOMC:
        if data >= hoje:
            eventos.append({"data": data.isoformat(),
                            "evento": "Decisão do FOMC (Fed)",
                            "tipo": "oficial", "fonte": FOMC_FONTE})
    for chave, nome, cadencia, dia_tipico in DIVULGACOES:
        s = S.ate(series_por_chave.get(chave, []), ref)
        if not s:
            continue
        proxima = _proxima_janela(s[-1][0], cadencia, dia_tipico, hoje)
        if proxima and proxima >= hoje:
            eventos.append({"data": proxima.isoformat(), "evento": nome,
                            "tipo": "janela esperada",
                            "fonte": "cadência da fonte (data exata na agenda do órgão)"})
    eventos.sort(key=lambda e: e["data"])
    return eventos[:10]


def boletim(snapshot):
    """Itens factuais gerados dos blocos (espelho do boletim da produção)."""
    itens = []
    painel = snapshot.get("painel") or {}
    if painel.get("classificacao"):
        itens.append(
            f"Placar do painel: {painel.get('placar_piora')} de piora × "
            f"{painel.get('placar_melhora')} de melhora em "
            f"{len(painel.get('indicadores') or [])} indicadores — "
            f"classificação {painel['classificacao']}.")
    if snapshot.get("termometro_v2") is not None:
        itens.append(
            f"Termômetro de stress v2 em {S.fmt_pt(snapshot['termometro_v2'], 1)} "
            f"(v1 {S.fmt_pt(snapshot.get('termometro'), 1)}, divergência "
            f"{S.fmt_pt((snapshot.get('termometro_v2_detalhe') or {}).get('divergencia'), 1)}).")
    for ind in painel.get("indicadores") or []:
        if ind.get("id") in ("cor3m", "vvix", "vix") and ind.get("var_5s_pct") is not None:
            itens.append(
                f"{ind['nome']}: {S.fmt_pt(ind['var_5s_pct'], 1)}% em 5 "
                f"sessões ({ind['status'].lower()}).")
    curva = snapshot.get("curva_vol") or {}
    if curva.get("forma"):
        itens.append(f"Curva do VIX em {curva['forma']}.")
    fg = snapshot.get("fear_greed") or {}
    if fg.get("valor") is not None:
        itens.append(
            f"Fear & Greed próprio (cálculo do painel) em "
            f"{S.fmt_pt(fg['valor'], 0)}/100.")
    liqn = snapshot.get("liqn") or {}
    if liqn.get("regime"):
        itens.append(
            f"LIQN: regime {liqn['regime']}, probabilidade de recessão do "
            f"modelo de fatores em {S.fmt_pt(liqn.get('recessao_pct'), 0)}%.")
    eventos = snapshot.get("calendario") or []
    if eventos:
        prox = eventos[0]
        itens.append(f"Próximo evento: {prox['evento']} em {prox['data']}.")
    return {"itens": itens}
