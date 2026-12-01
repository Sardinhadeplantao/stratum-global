# -*- coding: utf-8 -*-
"""Blocos COT, LIQN e ICI a partir dos documentos de coleta bruta."""
import datetime as dt

from . import series as S
from ..connectors.cftc import MERCADO_NQ, MERCADO_NQ_MICRO, MULT_EMINI_NQ, MULT_MICRO_NQ
from ..connectors.ici import fluxos_de_categorias


def _mais_recente(linhas, mercado=None):
    candidatas = [l for l in linhas
                  if mercado is None or l["mercado"] == mercado]
    if not candidatas:
        return None
    return max(candidatas, key=lambda l: l["data"])


def bloco_cot(documento, ndx_serie, ref):
    """cot (legacy S&P) + cot_nq (TFF Nasdaq-100 com valores em US$ bi)."""
    if not documento:
        return None, None
    legado = documento.get("legado") or []
    tff = documento.get("tff") or []
    cot = []
    mercados = []
    for linha in legado:
        if linha["mercado"] not in mercados:
            mercados.append(linha["mercado"])
    for mercado in mercados:
        atual = _mais_recente(legado, mercado)
        if atual:
            cot.append(atual)
    cot.sort(key=lambda l: l["mercado"])

    ndx_r = S.ate(ndx_serie, ref)
    ndx_valor = ndx_r[-1][1] if ndx_r else None
    nq = _mais_recente(tff, MERCADO_NQ)
    micro = _mais_recente(tff, MERCADO_NQ_MICRO)
    cot_nq = None
    if nq and ndx_valor:
        def usd_bi(contratos, mult=MULT_EMINI_NQ):
            if contratos is None:
                return None
            return S.arred(contratos * mult * ndx_valor / 1e9, 1)
        linhas = [
            {"categoria": "Dealers/intermediários",
             "liquido_contratos": nq["dealers"],
             "liquido_usd_bi": usd_bi(nq["dealers"])},
            {"categoria": "Gestores de ativos (asset managers)",
             "liquido_contratos": nq["gestores"],
             "liquido_usd_bi": usd_bi(nq["gestores"])},
            {"categoria": "Alavancados (leveraged funds)",
             "liquido_contratos": nq["alavancados"],
             "liquido_usd_bi": usd_bi(nq["alavancados"])},
            {"categoria": "Outros reportáveis",
             "liquido_contratos": nq["outros"],
             "liquido_usd_bi": usd_bi(nq["outros"])},
            {"categoria": "Não-reportáveis",
             "liquido_contratos": nq["nao_reportaveis"],
             "liquido_usd_bi": usd_bi(nq["nao_reportaveis"])},
        ]
        ex_dealers = usd_bi(-nq["dealers"]) if nq["dealers"] is not None else None
        gestores = nq["gestores"]
        alavancados = nq["alavancados"]
        leitura = (
            f"No TFF de {nq['data']}, os gestores estão comprados em "
            f"{S.fmt_pt(gestores, 0)} contratos E-mini "
            f"({S.fmt_pt(usd_bi(gestores), 1)} bi) e os alavancados, "
            f"{'vendidos' if (alavancados or 0) < 0 else 'comprados'} em "
            f"{S.fmt_pt(abs(alavancados or 0), 0)} "
            f"({S.fmt_pt(usd_bi(alavancados), 1)} bi). Todos ex-dealers "
            f"somam {S.fmt_pt(-nq['dealers'], 0)} contratos ≈ US$ "
            f"{S.fmt_pt(ex_dealers, 1)} bi — a régua pública para o "
            "\"dinheiro lento ainda não vendeu\" da GS (+US$ 53 bi, "
            "estimativa da casa sobre a mesma base CFTC).")
        cot_nq = {
            "data": nq["data"], "ndx_valor": S.arred(ndx_valor, 4),
            "open_interest": nq["open_interest"], "linhas": linhas,
            "ex_dealers_usd_bi": ex_dealers,
            "micro": ({"gestores": micro["gestores"],
                       "alavancados": micro["alavancados"],
                       "dealers": micro["dealers"]} if micro else None),
            "leitura": leitura,
            "fonte": "CFTC Commitments of Traders (TFF), ZIP anual público",
        }
    return cot or None, cot_nq


def _buscar(obj, chaves):
    """Busca recursiva por qualquer das chaves (dict/list), 1º achado."""
    if isinstance(obj, dict):
        for chave in chaves:
            if chave in obj and obj[chave] is not None:
                return obj[chave]
        for valor in obj.values():
            achado = _buscar(valor, chaves)
            if achado is not None:
                return achado
    elif isinstance(obj, list):
        for item in obj:
            achado = _buscar(item, chaves)
            if achado is not None:
                return achado
    return None


def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def bloco_liqn(documento, coletado_em):
    """Extrai regime/recessão/rotação do documento LIQN (defensivo)."""
    if not documento:
        return None
    respostas = documento.get("respostas") or {}
    regime_dados = (respostas.get("regime") or {}).get("dados")
    recessao_dados = (respostas.get("recessao") or {}).get("dados")
    rotacao_dados = (respostas.get("rotacao") or {}).get("dados")
    exposicao_dados = (respostas.get("exposicao") or {}).get("dados")

    regime = _buscar(regime_dados, ("regime", "regime_name", "nome_regime",
                                    "market_regime"))
    if isinstance(regime, dict):
        regime = _buscar(regime, ("name", "nome", "label"))
    recessao_pct = _numero(_buscar(
        recessao_dados, ("recession_probability", "recessao_pct",
                         "probability", "probabilidade", "recession")))
    if recessao_pct is not None and recessao_pct <= 1.0:
        recessao_pct = recessao_pct * 100.0
    trading_date = _buscar(
        documento, ("trading_date", "data_state_date", "as_of", "date"))
    data_state = _buscar(documento, ("data_state", "stale", "is_stale"))
    fatores = _buscar(rotacao_dados, ("factors", "fatores", "ranking",
                                      "ranked_factors"))
    rotacao_texto = None
    if isinstance(fatores, list) and fatores:
        def nome_fator(f):
            if isinstance(f, dict):
                return f.get("name") or f.get("factor") or f.get("nome")
            return str(f)
        rotacao_texto = f"{len(fatores)} fatores ranqueados"
    elif isinstance(rotacao_dados, dict) and rotacao_dados.get("texto"):
        rotacao_texto = rotacao_dados["texto"][:200]
    return {
        "regime": regime if isinstance(regime, str) else None,
        "recessao_pct": S.arred(recessao_pct, 1),
        "trading_date": (str(trading_date)[:10]
                         if trading_date else None),
        "data_state": data_state if isinstance(data_state, str) else None,
        "fatores": fatores if isinstance(fatores, list) else None,
        "rotacao": rotacao_texto,
        "exposicao": exposicao_dados if isinstance(exposicao_dados, dict) else None,
        "coletado_em": coletado_em.isoformat() if coletado_em else None,
        "ferramentas_usadas": documento.get("ferramentas_usadas"),
        "fonte": "LIQN.ai (MCP) — modelo de fatores",
    }


def bloco_ici(documento_auto, documento_manual, erro_auto=None):
    """ICI: automático quando a fonte responde; senão manual; senão n/d."""
    manual = None
    if documento_manual:
        cats = documento_manual.get("categorias") or {}
        manual = {
            "data": documento_manual.get("data"),
            "categorias": cats,
            "fluxos": fluxos_de_categorias(cats),
            "fonte_nota": documento_manual.get("fonte_nota"),
        }
    if documento_auto and documento_auto.get("categorias"):
        cats = documento_auto["categorias"]
        return {
            "fonte_status": "ok",
            "fonte_detalhe": "ICI automático (ici.org)",
            "automatico": {"data": documento_auto.get("data"),
                           "categorias": cats,
                           "fluxos": fluxos_de_categorias(cats)},
            "manual": manual,
        }
    detalhe = ("Fonte automática bloqueada (HTTP 403 do servidor — rotas "
               "www e sem www testadas em 01/12/2026)")
    if manual:
        detalhe += " — bloco usa a entrada manual semanal."
        status = "manual"
    else:
        detalhe += (" e nenhuma semana manual registrada. Registre a "
                    "semana com `python -m painel.ici_manual` para o selo "
                    "sair do vermelho.")
        status = "bloqueado"
    return {"fonte_status": status, "fonte_detalhe": detalhe,
            "automatico": None, "manual": manual}
