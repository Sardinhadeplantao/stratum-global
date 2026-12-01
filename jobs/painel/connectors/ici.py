# -*- coding: utf-8 -*-
"""ICI — fluxos semanais estimados de fundos mútuos.

O ici.org responde 403 (Cloudflare) para clientes automáticos —
confirmado daqui e no servidor de produção em 01/12/2026, nas rotas
www e sem www. O conector tenta as rotas conhecidas a cada rodada e
registra o resultado; enquanto a fonte não responder, o bloco usa a
entrada manual semanal (mesmo desenho da produção): o documento
manual entra em `painel_coleta_bruta` (fonte `ici_manual`) via
`python -m painel.ici_manual`, e o selo sai do vermelho quando há
semana registrada. Nenhum número é inventado: sem automático e sem
manual, o bloco é n/d declarado.
"""
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126.0 Safari/537.36"}
ROTAS = [
    "https://www.ici.org/research/stats/flows",
    "https://www.ici.org/research/stats/flows/flows_weekly",
    "https://ici.org/research/stats/flows",
]


class ErroIci(Exception):
    def __init__(self, mensagem, tentativas):
        super().__init__(mensagem)
        self.tentativas = tentativas


def coletar():
    """Tenta as rotas do ICI; devolve o documento ou levanta ErroIci."""
    tentativas = []
    for url in ROTAS:
        try:
            r = requests.get(url, headers=UA, timeout=30)
            tentativas.append({"url": url, "status": r.status_code,
                               "bytes": len(r.content)})
            if r.status_code == 200 and len(r.content) > 5000:
                return {"html_bytes": len(r.content), "url": url,
                        "tentativas": tentativas,
                        "nota": "página respondeu; parse do XLS pendente de "
                                "validação contra a fonte"}
        except Exception as e:
            tentativas.append({"url": url, "status": "falha",
                               "detalhe": f"{type(e).__name__}"})
    raise ErroIci("ICI não respondeu (403/sem resposta nas rotas "
                  "conhecidas)", tentativas)


def fluxos_de_categorias(categorias):
    """Entradas/saídas/saldo a partir dos fluxos líquidos por categoria."""
    valores = [v for v in categorias.values() if v is not None]
    entradas = sum(v for v in valores if v > 0)
    saidas = sum(-v for v in valores if v < 0)
    return {
        "entradas_total": round(entradas, 1),
        "saidas_total": round(saidas, 1),
        "saldo": round(entradas - saidas, 1),
        "n_entradas": sum(1 for v in valores if v > 0),
        "n_saidas": sum(1 for v in valores if v < 0),
    }
