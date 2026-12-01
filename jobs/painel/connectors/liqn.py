# -*- coding: utf-8 -*-
"""LIQN via MCP (JSON-RPC sobre HTTP) — regimes, fatores e recessão.

O endpoint responde 401 invalid_token sem a chave (formato confirmado
na Fase 1). Com LIQN_API_KEY no ambiente: initialize →
notifications/initialized → tools/list → tools/call nas ferramentas de
regime/recessão/rotação/exposição (descoberta por palavras-chave no
nome/descrição, porque o catálogo de tools não é publicado).

O documento gravado guarda as respostas brutas das tools; a extração
dos campos do bloco é defensiva (busca recursiva por chaves
conhecidas) e o envelope de stale da fonte (trading_date/data_state)
alimenta o selo de frescor. Limite da fonte: 50 mil calls/dia — a
rodada usa <10.
"""
import json
import os

import requests

URL = "https://api.liqn.ai/mcp"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

# Tools fixas verificadas ao vivo em 01/12/2026 (catálogo MCP do LIQN):
# get_macro_regime traz regime implícito + confiança de recessão
# (all_regimes) + trading_date no envelope; get_factor_rotation traz
# os quadrantes de fatores. A descoberta por palavra-chave fica como
# reserva se os nomes mudarem.
TOOLS_FIXAS = {
    "regime": "get_macro_regime",
    "rotacao": "get_factor_rotation",
}
BUSCAS = [
    ("regime", ("macro_regime", "regime")),
    ("rotacao", ("factor_rotation", "rotation")),
]


class ErroLiqn(Exception):
    pass


def _parse_resposta(resposta):
    """Aceita JSON direto ou SSE (data: {...}) do MCP streamable HTTP."""
    texto = resposta.text.strip()
    if not texto:
        return {}
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass
    for linha in texto.splitlines():
        if linha.startswith("data:"):
            try:
                return json.loads(linha[5:].strip())
            except json.JSONDecodeError:
                continue
    raise ErroLiqn(f"resposta MCP ilegível: {texto[:160]}")


class ClienteMcp:
    def __init__(self, chave):
        self.sessao = requests.Session()
        self.headers = {
            **UA, "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {chave}",
        }
        self._id = 0
        self.session_id = None

    def _chamar(self, metodo, params=None, notificacao=False):
        self._id += 1
        corpo = {"jsonrpc": "2.0", "method": metodo}
        if not notificacao:
            corpo["id"] = self._id
        if params is not None:
            corpo["params"] = params
        headers = dict(self.headers)
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        r = self.sessao.post(URL, json=corpo, headers=headers, timeout=60)
        sid = r.headers.get("Mcp-Session-Id") or r.headers.get("mcp-session-id")
        if sid:
            self.session_id = sid
        if notificacao:
            return {}
        if r.status_code >= 400:
            raise ErroLiqn(f"HTTP {r.status_code}: {r.text[:200]}")
        dados = _parse_resposta(r)
        if "error" in dados:
            raise ErroLiqn(f"MCP erro: {str(dados['error'])[:200]}")
        return dados.get("result") or {}

    def inicializar(self):
        resultado = self._chamar("initialize", {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "painel-mercado", "version": "0.2"}})
        self._chamar("notifications/initialized", notificacao=True)
        return resultado

    def listar_tools(self):
        resultado = self._chamar("tools/list")
        return resultado.get("tools") or []

    def chamar_tool(self, nome, argumentos=None):
        return self._chamar("tools/call", {
            "name": nome, "arguments": argumentos or {}})


def _texto_da_tool(resultado):
    """Extrai JSON/texto do resultado de uma tool MCP."""
    estruturado = resultado.get("structuredContent")
    if estruturado is not None:
        return estruturado
    textos = []
    for item in resultado.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            textos.append(item.get("text") or "")
    junto = "\n".join(textos).strip()
    if not junto:
        return resultado
    try:
        return json.loads(junto)
    except json.JSONDecodeError:
        return {"texto": junto}


def _escolher_tools(tools):
    """Mapeia chave do bloco → nome da tool (fixa se existir; senão a
    primeira que casa por palavra-chave)."""
    nomes = {t.get("name") for t in tools}
    escolhidas = {}
    for chave, fixa in TOOLS_FIXAS.items():
        if fixa in nomes:
            escolhidas[chave] = fixa
    for chave, palavras in BUSCAS:
        if chave in escolhidas:
            continue
        for tool in tools:
            nome = (tool.get("name") or "").lower()
            desc = (tool.get("description") or "").lower()
            if any(p in nome or p in desc for p in palavras):
                escolhidas[chave] = tool["name"]
                break
    return escolhidas


def coletar():
    """Documento LIQN: tools descobertas + respostas brutas por chave."""
    chave = os.environ.get("LIQN_API_KEY")
    if not chave:
        raise ErroLiqn("LIQN_API_KEY ausente no ambiente")
    cliente = ClienteMcp(chave)
    cliente.inicializar()
    tools = cliente.listar_tools()
    escolhidas = _escolher_tools(tools)
    respostas = {}
    for chave_bloco, nome_tool in escolhidas.items():
        resultado = cliente.chamar_tool(nome_tool)
        respostas[chave_bloco] = {
            "tool": nome_tool, "dados": _texto_da_tool(resultado)}
    if not respostas:
        raise ErroLiqn("nenhuma tool conhecida encontrada no LIQN")
    return {
        "ferramentas_disponiveis": [t.get("name") for t in tools],
        "ferramentas_usadas": escolhidas,
        "respostas": respostas,
    }
