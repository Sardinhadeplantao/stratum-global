# -*- coding: utf-8 -*-
"""Exporta o snapshot do painel para o JSON que o site lê.

O site não calcula nada: mostra o JSON exportado (regra do Stratum).
"""
import json
import os


def escrever(payload, caminho):
    pasta = os.path.dirname(caminho)
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(temporario, caminho)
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
