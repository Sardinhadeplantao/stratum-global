# -*- coding: utf-8 -*-
"""Entrada manual semanal do ICI (a fonte automática responde 403).

Uso:
    python -m painel.ici_manual --data 2026-11-25 --acoes 1234 \
        --bonds -567 --hibridos 89 --money-market 4321

Valores em US$ milhões (fluxo líquido estimado da semana encerrada
na data, como publicado pelo ICI). Grava em `painel_coleta_bruta`
(fonte `ici_manual`); a próxima rodada do painel usa o registro e o
selo sai do vermelho.
"""
import argparse
import datetime as dt

from stratum import config, db

from . import db_painel


def main(argv=None):
    p = argparse.ArgumentParser(description="Registra a semana do ICI")
    p.add_argument("--data", required=True,
                   help="semana encerrada (AAAA-MM-DD)")
    p.add_argument("--acoes", type=float, default=None)
    p.add_argument("--bonds", type=float, default=None)
    p.add_argument("--hibridos", type=float, default=None)
    p.add_argument("--money-market", type=float, default=None)
    p.add_argument("--nota", default="registro manual (ici.org)")
    args = p.parse_args(argv)
    referencia = dt.date.fromisoformat(args.data)
    documento = {
        "data": referencia.isoformat(),
        "categorias": {"acoes": args.acoes, "bonds": args.bonds,
                       "hibridos": args.hibridos,
                       "money_market": args.money_market},
        "fonte_nota": args.nota,
    }
    engine = db.conectar(config.endereco_do_banco())
    db.preparar(engine)
    db_painel.gravar_coleta_bruta(engine, "ici_manual", referencia,
                                  documento, None)
    print(f"ICI manual registrado: semana de {referencia.isoformat()} "
          f"{documento['categorias']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
