# -*- coding: utf-8 -*-
"""Exporta o snapshot do painel para o JSON que o site lê.

O site não calcula nada: mostra o JSON exportado (regra do Stratum).
"""
import json
import os


def escrever(payload, caminho):
    """painel.json + catalogo.json + series/<chave>.json + agora.json.

    `_series_detalhe` sai do payload principal e vira um arquivo por
    série (páginas de detalhe do site). O `agora.json` (faixa ao vivo)
    é gerado aqui e também pelo passo do robô de 15 min.
    """
    pasta = os.path.dirname(caminho)
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    detalhes = payload.pop("_series_detalhe", {}) or {}
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(temporario, caminho)
    if detalhes:
        pasta_series = os.path.join(pasta or ".", "series")
        os.makedirs(pasta_series, exist_ok=True)
        for chave, detalhe in detalhes.items():
            destino = os.path.join(pasta_series, f"{chave}.json")
            tmp = destino + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"key": chave, **detalhe}, f, ensure_ascii=False)
            os.replace(tmp, destino)
    # catalogo.json sempre (mesmo sem detalhes: snapshot antigo pode
    # não ter _series_detalhe — o contrato do site não pode depender
    # da vintage do snapshot).
    with open(os.path.join(pasta or ".", "catalogo.json"), "w",
              encoding="utf-8") as f:
        json.dump({"refDate": payload["meta"]["refDate"],
                   "series": payload.get("catalogo") or []},
                  f, ensure_ascii=False)
    try:
        from . import agora as AGORA
        agora = AGORA.montar_agora(payload)
        with open(os.path.join(pasta or ".", "agora.json"), "w",
                  encoding="utf-8") as f:
            json.dump(agora, f, ensure_ascii=False)
    except Exception as e:
        print(f"agora: não gerado ({type(e).__name__})")
    return caminho


def main(argv=None):
    """Exporta o último snapshot gravado no banco (só leitura).

    Usado pelo robo.yml: o site é um só e quem publica é ele; o painel
    grava o snapshot no banco e este passo o transforma no JSON do site.
    Sem snapshot ainda, não escreve nada — o site mostra "sem rodada".
    """
    import sys

    from stratum import config, db

    from . import db_painel

    argv = sys.argv[1:] if argv is None else argv
    caminho = argv[0] if argv else "web/public/dados/painel.json"
    engine = db.conectar(config.endereco_do_banco())
    db.preparar(engine)
    payload = db_painel.ultimo_snapshot(engine)
    if payload is None:
        print("Painel: nenhum snapshot no banco ainda; nada exportado.")
        return 0
    escrever(payload, caminho)
    print(f"Painel: snapshot de {payload['meta']['refDate']} exportado para {caminho}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
