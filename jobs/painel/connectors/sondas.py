# -*- coding: utf-8 -*-
"""Sondas (só relatório, nunca bloqueiam a rodada).

- multpl: fonte antiga do valuation — fora do ar desde 24/11/2026
  (ERR_CONNECTION_RESET no servidor Muse; conexão falha daqui). A troca
  de fonte já foi feita (cálculo Shiller próprio); a sonda só registra.
- CFTC COT: o servidor Muse foi bloqueado em parte do período e voltou a
  responder em 01/12; daqui a conexão falhou (000). COT é Fase 2.
- LIQN MCP: endpoint https://api.liqn.ai/mcp (JSON-RPC). Sem token
  responde {"error":"invalid_token"} — endpoint vivo. Com LIQN_API_KEY
  no ambiente, a Fase 2 chama initialize + tools/call. A sonda registra
  presença da chave e o formato, nunca o valor.
"""
import os

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def sonda_multpl():
    try:
        r = requests.get("https://www.multpl.com/s-p-500-pe-ratio",
                         headers=UA, timeout=20)
        return {"fonte": "multpl", "status": r.status_code,
                "detalhe": f"HTTP {r.status_code}, {len(r.text)} bytes"}
    except Exception as e:
        return {"fonte": "multpl", "status": "falha",
                "detalhe": f"{type(e).__name__}: conexão não completou"}


def sonda_cftc():
    url = "https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip"
    ultimo = None
    for _ in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            return {"fonte": "cftc_cot", "status": r.status_code,
                    "detalhe": f"HTTP {r.status_code}, {len(r.content)} bytes "
                               "(ZIP anual baixa; COT é Fase 2)"}
        except Exception as e:
            ultimo = e
    return {"fonte": "cftc_cot", "status": "falha",
            "detalhe": f"{type(ultimo).__name__}: conexão não completou"}


def sonda_liqn():
    chave_presente = bool(os.environ.get("LIQN_API_KEY"))
    try:
        r = requests.post(
            "https://api.liqn.ai/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize",
                  "params": {"protocolVersion": "2024-11-05",
                             "capabilities": {},
                             "clientInfo": {"name": "painel-mercado",
                                            "version": "0.1"}}},
            headers={**UA, "Content-Type": "application/json",
                     "Accept": "application/json, text/event-stream"},
            timeout=30)
        corpo = r.text[:200]
        return {"fonte": "liqn_mcp", "status": r.status_code,
                "chave_presente": chave_presente,
                "detalhe": f"HTTP {r.status_code}; resposta: {corpo}"}
    except Exception as e:
        return {"fonte": "liqn_mcp", "status": "falha",
                "chave_presente": chave_presente,
                "detalhe": f"{type(e).__name__}: conexão não completou"}


def todas():
    return [sonda_multpl(), sonda_cftc(), sonda_liqn()]
