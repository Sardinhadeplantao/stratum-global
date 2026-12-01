# -*- coding: utf-8 -*-
"""Robô do Painel de Mercado: coleta → grava → calcula → snapshot → exporta.

Rodada de fechamento (2×/dia útil): coleta cada fonte com isolamento de
falha (uma fonte fora do ar não derruba as outras; o bloco afetado fica
com o último valor bom e o selo de frescor mostra a idade), grava as
observações novas/revisadas, monta o snapshot e exporta o JSON do site.

Só a branch main grava no banco de produção (regra 13 do Stratum): fora
dela, o workflow roda com banco temporário e `PAINEL_BANCO=temporario`.
"""
import datetime as dt
import os
import sys

from stratum import config, db

from . import db_painel, export_painel, fontes as FONTES, snapshot as SNAP
from .connectors import cboe, fred, shiller, sondas, yahoo
from .domain import fedwatch as FW

VERSAO = "painel-0.1"


def _erro_legivel(e):
    """Mensagem de erro sem vazar segredo (só tipo e texto curto)."""
    texto = f"{type(e).__name__}: {e}"
    for nome in ("FRED_API_KEY", "LIQN_API_KEY", "SUPABASE_SENHA"):
        valor = os.environ.get(nome)
        if valor:
            texto = texto.replace(valor, "***")
    return texto[:300]


def _coletar_cboe():
    obs = {}
    for s in FONTES.SERIES:
        if s["fonte"] != "cboe":
            continue
        obs[s["id"]] = cboe.historico(s["simbolo"])
    return obs


def _coletar_yahoo(hoje):
    obs = {}
    for s in FONTES.SERIES:
        if s["fonte"] != "yahoo":
            continue
        obs[s["id"]] = yahoo.historico_diario(
            s["simbolo"], desde=s.get("desde", dt.date(1990, 1, 1)),
            ate=hoje + dt.timedelta(days=1))
    # strip ZQ: contratos dos próximos 14 meses (inclui o mês anterior ao
    # da próxima reunião — Kuttner precisa dele)
    reuniao = FW.proxima_reuniao(hoje)
    if reuniao:
        ano, mes = FW.mes_anterior(reuniao.year, reuniao.month)
        for _ in range(14):
            simbolo = FW.simbolo_yahoo(ano, mes)
            try:
                obs[FONTES.id_zq(ano, mes)] = yahoo.historico_diario(
                    simbolo, desde=hoje - dt.timedelta(days=90),
                    ate=hoje + dt.timedelta(days=1))
            except Exception:
                pass  # contrato sem liquidez/inexistente: strip fica sem ele
            mes += 1
            if mes > 12:
                ano, mes = ano + 1, 1
    return obs


def _coletar_fred():
    obs = {}
    rotas = {}
    for s in FONTES.SERIES:
        if s["fonte"] != "fred":
            continue
        serie, rota = fred.historico(s["simbolo"], desde=s.get("desde", dt.date(1986, 1, 1)))
        obs[s["id"]] = serie
        rotas[s["chave"]] = rota
    return obs, rotas


def _coletar_shiller():
    registro = shiller.registro()
    obs = {}
    for s in FONTES.SERIES_SHILLER:
        col = s["coluna"]
        obs[s["id"]] = [(r[0], r[col]) for r in registro if r[col] is not None]
    return obs


def _series_zq_extra(hoje):
    """Definições das séries ZQ do strip (para garantir no banco)."""
    reuniao = FW.proxima_reuniao(hoje)
    extras = []
    if not reuniao:
        return extras
    ano, mes = FW.mes_anterior(reuniao.year, reuniao.month)
    for _ in range(14):
        extras.append({
            "id": FONTES.id_zq(ano, mes), "chave": f"zq_{ano:04d}_{mes:02d}",
            "nome": f"Futuro ZQ {FW.codigo_contrato(ano, mes)}",
            "fonte": "yahoo", "simbolo": FW.simbolo_yahoo(ano, mes),
            "frequencia": "diaria"})
        mes += 1
        if mes > 12:
            ano, mes = ano + 1, 1
    return extras


COLETORES = [
    ("painel_cboe", "CBOE", lambda hoje: (_coletar_cboe(), {})),
    ("painel_yahoo", "Yahoo", lambda hoje: (_coletar_yahoo(hoje), {})),
    ("painel_fred", "FRED", lambda hoje: _coletar_fred()),
    ("painel_shiller", "Shiller", lambda hoje: (_coletar_shiller(), {})),
]


def rodada(engine, banco="temporario", exportar_para=None, agora=None):
    """Executa uma rodada completa. Devolve o relatório da rodada (dict)."""
    agora = agora or dt.datetime.now(dt.timezone.utc)
    hoje = agora.date()
    db.preparar(engine)
    db_painel.garantir_fontes_e_series(engine, _series_zq_extra(hoje))
    rodada_id = db_painel.abrir_rodada(engine, banco)
    relatorio = {"rodada_id": rodada_id, "fontes": {}, "falhas": []}
    try:
        for fonte_id, nome, coletar in COLETORES:
            iniciada = db.agora()
            try:
                obs, extra = coletar(hoje)
                # nada do futuro entra (data > hoje é erro de fonte)
                obs = {k: [(d, v) for d, v in vs if d <= hoje]
                       for k, vs in obs.items()}
                lidos = sum(len(vs) for vs in obs.values())
                novos = db_painel.gravar_observacoes(
                    engine, obs, rodada_id, db.agora())
                db_painel.registrar_coleta(
                    engine, rodada_id, fonte_id, iniciada, "ok", lidos, novos)
                relatorio["fontes"][nome] = {
                    "situacao": "ok", "lidos": lidos, "novos": novos, **extra}
            except Exception as e:
                erro = _erro_legivel(e)
                db_painel.registrar_coleta(
                    engine, rodada_id, fonte_id, iniciada, "falhou", 0, 0, erro)
                relatorio["fontes"][nome] = {"situacao": "falhou", "erro": erro}
                relatorio["falhas"].append(nome)
        series, strip = db_painel.carregar_series(engine)
        payload = SNAP.montar_snapshot(series, strip, agora,
                                       sondas=sondas.todas())
        from .domain import calendario as CAL
        ref = dt.date.fromisoformat(payload["meta"]["refDate"])
        db_painel.gravar_snapshot(engine, ref, payload, rodada_id)
        relatorio["refDate"] = payload["meta"]["refDate"]
        relatorio["frescor_resumo"] = payload["frescor_resumo"]
        if exportar_para:
            export_painel.escrever(payload, exportar_para)
            relatorio["exportado_para"] = exportar_para
        situacao = "parcial" if relatorio["falhas"] else "ok"
        db_painel.fechar_rodada(engine, rodada_id, situacao)
        relatorio["situacao"] = situacao
        return relatorio
    except Exception:
        db_painel.fechar_rodada(engine, rodada_id, "falhou")
        raise


def main():
    banco = os.environ.get("PAINEL_BANCO", "temporario")
    url = config.endereco_do_banco() if banco == "permanente" else None
    engine = db.conectar(url)
    destino = os.environ.get("PAINEL_EXPORT", "web/public/dados/painel.json")
    relatorio = rodada(engine, banco=banco, exportar_para=destino)
    print("=== Conferência da rodada do painel ===")
    print(f"rodada {relatorio['rodada_id']} · refDate {relatorio['refDate']} "
          f"· situação {relatorio['situacao']}")
    for nome, r in relatorio["fontes"].items():
        if r["situacao"] == "ok":
            print(f"  {nome}: {r['lidos']} lidos, {r['novos']} novos")
        else:
            print(f"  {nome}: FALHOU — {r['erro']}")
    print(f"  frescor: {relatorio['frescor_resumo']}")
    print(f"  exportado: {destino}")
    return 0 if relatorio["situacao"] != "falhou" else 1


if __name__ == "__main__":
    sys.exit(main())
