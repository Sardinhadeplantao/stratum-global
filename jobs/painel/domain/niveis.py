# -*- coding: utf-8 -*-
"""Níveis acompanhados pelo analista (lista fixa, atribuída).

Os níveis e os textos `obs` são do analista (portados do painel atual);
o cálculo é só a distância percentual do valor atual ao nível.
"""
from . import series as S

# (id, nome, nível, série do valor atual, sentido, obs)
# sentido: "abaixo" = o nível dispara quando o atual cai até ele (suporte);
# "acima" = dispara quando o atual sobe até ele (gatilho de stress).
NIVEIS = [
    ("spx_6845", "S&P 500 — Fed Put (BofA Hartnett)", 6845, "spx", "abaixo",
     "Abaixo de 6.845, entra em jogo o nível que o BofA (Hartnett) associa ao Fed Put."),
    ("nvda_126", "NVDA — suporte", 126, "nvda", "abaixo",
     "O suporte que segurou; perdê-lo muda a conversa sobre tech."),
    ("nvda_90", "NVDA — alvo de longo prazo", 90, "nvda", "abaixo",
     "Fibonacci + média de 200 semanas: o alvo de longo prazo citado pelos analistas acompanhados."),
    ("hy_40", "HY OAS — confirmação de crédito", 4.0, "hy_oas", "acima",
     "Acima de 4,0pp, o crédito confirma o stress — hoje é o gatilho mais próximo de disparar."),
    ("vix_35", "VIX — capitulação", 35, "vix", "acima",
     "Acima de 35, historicamente, é zona de capitulação (episódios análogos)."),
    ("vix_40", "VIX — pânico", 40, "vix", "acima",
     "Acima de 40, o episódio entra no território dos grandes fundos."),
    ("move_120", "MOVE — stress severo em bonds", 120, "move", "acima",
     "Vol de bonds em nível de crise: o aperto vem da renda fixa."),
]


def bloco_niveis(series_por_id, ref):
    saida = []
    for nid, nome, nivel, sid, sentido, obs in NIVEIS:
        s = S.ate(series_por_id.get(sid, []), ref)
        atual = s[-1][1] if s else None
        if atual is None:
            saida.append({"id": nid, "nome": nome, "nivel": nivel,
                          "atual": None, "distancia_pct": None,
                          "atingido": False, "obs": obs})
            continue
        atingido = atual <= nivel if sentido == "abaixo" else atual >= nivel
        saida.append({
            "id": nid, "nome": nome, "nivel": nivel,
            "atual": S.arred(atual, 2),
            "distancia_pct": S.arred((atual / nivel - 1) * 100, 1),
            "atingido": atingido,
            "obs": obs,
        })
    return saida
