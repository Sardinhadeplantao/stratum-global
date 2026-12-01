# -*- coding: utf-8 -*-
"""Snapshot ponta a ponta e banco do painel (integração com o stratum.db).

O banco de teste é SQLite em memória com as migrações reais aplicadas
(db.preparar) — inclui a 0010_painel. Uma linha pré-existente do Stratum
garante que o painel nunca toca o que não é dele.
"""
import datetime as dt
import json

import pytest
from sqlalchemy import create_engine, select

from painel import snapshot as SNAP
from painel_fx import COLETA, REF, registro_shiller, series, strip_zq  # noqa: F401 (fixtures)
from stratum import db


def _series_com_shiller(series, registro_shiller):
    # simula o instante da produção (01/12 13:32Z): séries até 30/11
    s = {c: [(d, v) for d, v in serie if d <= REF]
         for c, serie in series.items()}
    s["shiller_preco"] = [(d, p) for d, p, *_ in registro_shiller if p]
    s["shiller_dividendo"] = [(d, dv) for d, _, dv, *_ in registro_shiller if dv]
    s["shiller_lucro"] = [(d, e) for d, _, _, e, *_ in registro_shiller if e]
    s["shiller_cpi"] = [(d, c) for d, _, _, _, c, _ in registro_shiller if c]
    s["shiller_cape"] = [(d, cp) for d, *_, cp in registro_shiller if cp]
    return s


def test_snapshot_ponta_a_ponta(series, registro_shiller, strip_zq):
    snap = SNAP.montar_snapshot(_series_com_shiller(series, registro_shiller),
                                strip_zq, COLETA)
    assert snap["meta"]["refDate"] == "2026-11-30"
    assert snap["meta"]["pregao"]["ultimo_pregoa"] == "2026-11-30"
    assert snap["termometro"] == pytest.approx(60.8, abs=0.05)
    assert snap["termometro_v2"] == pytest.approx(57.4, abs=0.05)
    assert snap["painel"]["placar_piora"] == 3
    assert snap["painel"]["placar_melhora"] == 3
    assert snap["volatilidade"]["vrp"]["vrp"] == pytest.approx(-9.85, abs=0.01)
    assert snap["macro"]["premio_prazo"]["valor"] == pytest.approx(0.8888, abs=0.0001)
    assert snap["fed_probs"]["cme_derivado"] == pytest.approx(88.4, abs=0.05)
    assert snap["fed_probs"]["cme"]["p_alta_50"] == pytest.approx(11.6, abs=0.05)
    assert snap["valuacao"]["pe"]["valor"] == pytest.approx(24.8537, abs=0.0005)
    assert snap["valuacao"]["fonte_status"]["ps_congelado"] is True
    assert snap["valuacao2"]["sp_bandas"]["piso_preco"] == pytest.approx(6690.55, abs=0.5)
    assert snap["faixa"]["spx"]["valor"] == pytest.approx(7344.73, abs=0.01)
    assert snap["faixa"]["vix"]["delta_pct"] == pytest.approx(-7.77, abs=0.05)
    assert snap["faixa"]["us10y"]["delta"] == pytest.approx(-0.013, abs=0.001)
    assert snap["faixa"]["hy_oas"]["delta"] == pytest.approx(-0.09, abs=0.01)
    status = {b["id"]: b["status"] for b in snap["frescor"]}
    assert status["credito"] == "ambar"
    assert status["valuacao_ps"] == "vermelho"
    # Fase 2: nenhum bloco pendente; sem constituintes nas fixtures,
    # breadth/internos/rrg ficam vermelhos (sem dado), nunca fingidos.
    assert "pendente" not in status.values()
    assert snap["pendentes_fase2"] == []
    assert status["breadth"] == "vermelho"
    assert status["fear_greed"] == "verde"
    assert snap["fear_greed"]["n_componentes"] >= 4
    assert len(snap["frescor"]) == 38
    assert snap["graficos"]["termometro_v2"][-1] == ["2026-11-30", 57.4]
    json.dumps(snap)  # serializável


@pytest.fixture()
def banco_painel():
    from painel import db_painel
    engine = create_engine("sqlite://")
    db.preparar(engine)
    # linha do Stratum pré-existente: o painel nunca pode tocá-la
    with engine.begin() as c:
        c.execute(db.fonte.insert().values(
            id="fred", nome="FRED", tipo="dados", url="https://fred.stlouisfed.org",
            ativa=True))
        c.execute(db.serie.insert().values(
            id="us_vix", fonte_id="fred", codigo="VIXCLS", nome="VIX",
            unidade="pontos", pais="USA", frequencia="diaria",
            medida="diferenca", grupo="bolsas", ativa=True))
    return db_painel, engine


def test_db_fontes_series_escopadas(banco_painel):
    db_painel, engine = banco_painel
    db_painel.garantir_fontes_e_series(engine)
    with engine.connect() as c:
        stratum = c.execute(select(db.serie).where(
            db.serie.c.id == "us_vix")).mappings().first()
        assert stratum["ativa"] in (1, True) and stratum["grupo"] == "bolsas"
        painel = c.execute(select(db.serie).where(
            db.serie.c.grupo == "painel")).mappings().all()
        assert painel and all(not p["ativa"] for p in painel)
        assert all(p["id"].startswith("painel_") for p in painel)
        fontes = c.execute(select(db.fonte).where(
            db.fonte.c.id.like("painel_%"))).mappings().all()
        # Fase 1: 4 fontes; Fase 2: + EDGAR, CFTC, LIQN, ICI, GitHub, cripto
        assert len(fontes) == 10


def test_db_observacoes_novo_e_revisao(banco_painel):
    db_painel, engine = banco_painel
    db_painel.garantir_fontes_e_series(engine)
    rid = db_painel.abrir_rodada(engine, "temporario")
    obs = {"painel_spx": [(dt.date(2026, 11, 27), 7297.49),
                           (dt.date(2026, 11, 30), 7344.73)],
           "painel_zq_2026_12": [(dt.date(2026, 12, 1), 95.925)]}
    agora = dt.datetime(2026, 12, 1, 13, 32)
    assert db_painel.gravar_observacoes(engine, obs, rid, agora) == 3
    # idempotente: mesmo dado não entra de novo
    assert db_painel.gravar_observacoes(engine, obs, rid, agora) == 0
    # revisão: registro novo, o antigo fica (append-only)
    rev = {"painel_spx": [(dt.date(2026, 11, 30), 7344.74)]}
    assert db_painel.gravar_observacoes(engine, rev, rid, agora) == 1
    series, strip = db_painel.carregar_series(engine)
    assert series["spx"][-1] == (dt.date(2026, 11, 30), 7344.74)
    assert strip[(2026, 12)]["preco"] == 95.925
    with engine.connect() as c:
        n = c.execute(select(db.observacao)).all()
        assert len(n) == 4  # 3 + 1 revisão; nada apagado


def test_db_snapshot(banco_painel):
    db_painel, engine = banco_painel
    rid = db_painel.abrir_rodada(engine, "temporario")
    db_painel.gravar_snapshot(engine, REF, {"meta": {"refDate": "2026-11-30"}}, rid)
    assert db_painel.ultimo_snapshot(engine)["meta"]["refDate"] == "2026-11-30"
