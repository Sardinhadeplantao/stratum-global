# -*- coding: utf-8 -*-
"""Regressões das correções pós-merge de 01/12/2026.

Defeito 1: a rodada de produção calculou valuation com o arquivo de
Yale (lucro de jun/2023 → P/E 40,80) porque o link do shillerdata.com
é relativo ao protocolo e o download falhava sem esquema. Correções:
extração absolutiza a URL, trava de sanidade preserva/suspende o
valuation com arquivo velho, e o banco nunca rebaixa o registro.

Defeito 2: a rodada intradiária das 12:52 BRT gerou refDate do dia
com a barra parcial como fechamento (VRP −11,39). Correção: refDate
é o último pregão encerrado e a barra parcial não entra nos cálculos
de fechamento.
"""
import datetime as dt

import pytest
from sqlalchemy import create_engine

from painel import robo_painel, snapshot as SNAP
from painel.connectors import shiller
from painel.domain import calendario as CAL, valuation as VAL
from painel_fx import COLETA, REF, registro_shiller, series, strip_zq  # noqa: F401
from stratum import db

UTC = dt.timezone.utc
# 01/12/2026 15:52Z = 10:52 ET (sessão aberta) — a rodada do defeito 2.
COLETA_INTRADAY = dt.datetime(2026, 12, 1, 15, 52, tzinfo=UTC)
# 01/12/2026 22:00Z = 17:00 ET (sessão encerrada).
COLETA_POS_FECHAMENTO = dt.datetime(2026, 12, 1, 22, 0, tzinfo=UTC)


def _series_com_shiller(series, registro):
    s = {c: [(d, v) for d, v in serie if d <= REF]
         for c, serie in series.items()}
    s["shiller_preco"] = [(d, p) for d, p, *_ in registro if p]
    s["shiller_dividendo"] = [(d, dv) for d, _, dv, *_ in registro if dv]
    s["shiller_lucro"] = [(d, e) for d, _, _, e, *_ in registro if e]
    s["shiller_cpi"] = [(d, c) for d, _, _, _, c, _ in registro if c]
    s["shiller_cape"] = [(d, cp) for d, *_, cp in registro if cp]
    return s


def _registro_yale(registro):
    """Arquivo velho tipo Yale: preço até set/2023, lucro até jun/2023."""
    saida = []
    for d, p, dv, e, cpi, cape in registro:
        if d > dt.date(2023, 9, 1):
            continue
        saida.append((d, p, dv, e if d <= dt.date(2023, 6, 1) else None,
                      cpi, cape))
    return saida


# ---------- defeito 2: sessão encerrada e barra parcial ----------

def test_ultimo_pregao_encerrado_intraday():
    # 10:52 ET de 01/12: a sessão de hoje não encerrou → referência 30/11
    assert CAL.ultimo_pregao_encerrado(COLETA_INTRADAY) == REF
    # 08:32 ET (coleta da produção de referência) → 30/11
    assert CAL.ultimo_pregao_encerrado(COLETA) == REF
    # 17:00 ET: sessão encerrada → 01/12
    assert CAL.ultimo_pregao_encerrado(COLETA_POS_FECHAMENTO) == dt.date(2026, 12, 1)
    # 16:03 ET: dentro da margem de 5 min → ainda 30/11
    margem = dt.datetime(2026, 12, 1, 21, 3, tzinfo=UTC)
    assert CAL.ultimo_pregao_encerrado(margem) == REF
    # meio-pregão 27/11 fecha 13:00 ET: 13:30 ET já conta como encerrado
    meio = dt.datetime(2026, 11, 27, 18, 30, tzinfo=UTC)
    assert CAL.ultimo_pregao_encerrado(meio) == dt.date(2026, 11, 27)
    # Thanksgiving de manhã: referência segue 25/11
    feriado = dt.datetime(2026, 11, 26, 15, 0, tzinfo=UTC)
    assert CAL.ultimo_pregao_encerrado(feriado) == dt.date(2026, 11, 25)


def test_ref_date_com_agora_ignora_barra_parcial():
    # mesmo com dado datado de hoje, intradiário não avança a referência
    assert CAL.ref_date(dt.date(2026, 12, 1), dt.date(2026, 12, 1),
                        agora=COLETA_INTRADAY) == REF
    assert CAL.ref_date(dt.date(2026, 12, 1), dt.date(2026, 12, 1),
                        agora=COLETA_POS_FECHAMENTO) == dt.date(2026, 12, 1)


def test_snapshot_intraday_descarta_barra_parcial(series, registro_shiller,
                                                   strip_zq):
    s = _series_com_shiller(series, registro_shiller)
    hoje = dt.date(2026, 12, 1)
    # barra parcial da sessão corrente (valores bem diferentes do fecho)
    for chave, parcial in (("spx", 7500.0), ("vix", 25.0), ("vix3m", 24.0),
                           ("move", 110.0), ("hyg", 70.0), ("tnx", 5.10)):
        s[chave] = s[chave] + [(hoje, parcial)]
    snap = SNAP.montar_snapshot(s, strip_zq, COLETA_INTRADAY)
    assert snap["meta"]["refDate"] == "2026-11-30"
    assert snap["volatilidade"]["vrp"]["vrp"] == pytest.approx(-9.85, abs=0.01)
    assert snap["valuacao"]["pe"]["valor"] == pytest.approx(24.8537, abs=0.0005)
    assert snap["valuacao"]["cape"]["valor"] == pytest.approx(38.0631, abs=0.0005)
    assert snap["faixa"]["spx"]["valor"] == pytest.approx(7344.73, abs=0.01)
    assert snap["termometro"] == pytest.approx(60.8, abs=0.05)
    # o FedWatch segue intradiário por natureza, datado
    assert snap["fed_probs"]["cme_derivado"] == pytest.approx(88.4, abs=0.05)


def test_snapshot_apos_fechamento_avanca_refdate(series, registro_shiller,
                                                 strip_zq):
    s = _series_com_shiller(series, registro_shiller)
    hoje = dt.date(2026, 12, 1)
    for chave in list(s):
        if s[chave] and s[chave][-1][0] == REF:
            s[chave] = s[chave] + [(hoje, s[chave][-1][1])]
    snap = SNAP.montar_snapshot(s, strip_zq, COLETA_POS_FECHAMENTO)
    assert snap["meta"]["refDate"] == "2026-12-01"
    assert snap["valuacao"]["pe"]["valor"] == pytest.approx(24.8537, abs=0.0005)


def test_filtro_de_fechamentos_do_robo():
    hoje = dt.date(2026, 12, 1)
    obs = {
        "painel_spx": [(REF, 7344.73), (hoje, 7500.0)],
        "painel_zq_2026_12": [(REF, 95.9), (hoje, 95.925)],
        "painel_hy_oas": [(dt.date(2026, 11, 27), 3.68), (hoje, 3.70)],
    }
    filtrado = robo_painel._filtrar_fechamentos(obs, REF, hoje)
    assert filtrado["painel_spx"] == [(REF, 7344.73)]
    assert filtrado["painel_hy_oas"] == [(dt.date(2026, 11, 27), 3.68)]
    # ZQ intradiário fica, datado
    assert filtrado["painel_zq_2026_12"] == [(REF, 95.9), (hoje, 95.925)]


# ---------- defeito 1: Shiller velho e trava de sanidade ----------

def test_limite_de_atraso_do_lucro(registro_shiller):
    def com_lucro_ate(mes):
        return [(d, p, dv, e if d <= mes else None, cpi, cape)
                for d, p, dv, e, cpi, cape in registro_shiller]
    # lucro de jul/2026 no refDate 30/11: atraso 4 → ainda calcula
    assert VAL.lucro_defasado(com_lucro_ate(dt.date(2026, 7, 1)), REF) is False
    # lucro de jun/2026: atraso 5 → trava
    assert VAL.lucro_defasado(com_lucro_ate(dt.date(2026, 6, 1)), REF) is True
    # arquivo Yale (lucro jun/2023): trava
    assert VAL.lucro_defasado(_registro_yale(registro_shiller), REF) is True
    assert VAL.lucro_defasado([], REF) is True


def test_valuation_preserva_com_arquivo_velho(series, registro_shiller,
                                              strip_zq):
    bom = SNAP.montar_snapshot(_series_com_shiller(series, registro_shiller),
                               strip_zq, COLETA)
    assert bom["valuacao"]["pe"]["valor"] == pytest.approx(24.8537, abs=0.0005)
    assert bom["valuacao"]["fonte_status"]["preservado"] is False

    velho = _registro_yale(registro_shiller)
    snap = SNAP.montar_snapshot(_series_com_shiller(series, velho),
                                strip_zq, COLETA, anterior=bom)
    # nunca o número errado (40,80): preserva os valores bons de 30/11
    assert snap["valuacao"]["pe"]["valor"] == pytest.approx(24.8537, abs=0.0005)
    assert snap["valuacao"]["cape"]["valor"] == pytest.approx(38.0631, abs=0.0005)
    fs = snap["valuacao"]["fonte_status"]
    assert fs["preservado"] is True
    assert fs["lucro_mes"] == "2026-09"
    assert "preservados" in fs["aviso"]
    assert any("preservados" in a for a in snap["avisos"])
    assert snap["valuacao2"]["sp_bandas"]["piso_preco"] == pytest.approx(
        6690.55, abs=0.5)
    status = {b["id"]: b["status"] for b in snap["frescor"]}
    assert status["valuacao"] == "vermelho"
    assert status["bandas_sp"] == "vermelho"
    detalhe = next(b["detalhe"] for b in snap["frescor"]
                   if b["id"] == "valuacao")
    assert "Shiller" in detalhe


def test_valuation_suspenso_sem_anterior_bom(series, registro_shiller,
                                             strip_zq):
    velho = _registro_yale(registro_shiller)
    snap = SNAP.montar_snapshot(_series_com_shiller(series, velho),
                                strip_zq, COLETA, anterior=None)
    assert snap["valuacao"] is None
    assert snap["valuacao2"] is None
    status = {b["id"]: b["status"] for b in snap["frescor"]}
    assert status["valuacao"] == "vermelho"
    assert any("suspenso" in a for a in snap["avisos"])

    # anterior também velho (o snapshot ruim da primeira rodada) não
    # serve de preservação: número errado não se perpetua
    anterior_ruim = {
        "meta": {"refDate": "2026-12-01"},
        "valuacao": {"pe": {"valor": 40.8025},
                     "fonte_status": {"lucro_mes": "2023-06",
                                      "preco_data": "2026-12-01"}},
        "valuacao2": {"sp_bandas": {}},
    }
    snap2 = SNAP.montar_snapshot(_series_com_shiller(series, velho),
                                 strip_zq, COLETA, anterior=anterior_ruim)
    assert snap2["valuacao"] is None


def test_shiller_extrai_url_absoluta():
    html = ('<a href="//img1.wsimg.com/blobby/go/abc/downloads/def/'
            'ie_data.xls?ver=123">baixar</a>')
    urls = shiller.extrair_urls(html)
    assert urls == ["https://img1.wsimg.com/blobby/go/abc/downloads/def/"
                    "ie_data.xls?ver=123"]
    html2 = "<a HREF='arquivos/ie_data.xls'>x</a>"
    assert shiller.extrair_urls(html2) == ["https://shillerdata.com/arquivos/ie_data.xls"]
    assert shiller.extrair_urls("<p>sem link</p>") == []


@pytest.fixture()
def banco_painel():
    from painel import db_painel
    engine = create_engine("sqlite://")
    db.preparar(engine)
    db_painel.garantir_fontes_e_series(engine)
    return db_painel, engine


def test_shiller_nao_rebaixa_registro(banco_painel, monkeypatch,
                                      registro_shiller):
    db_painel, engine = banco_painel
    rid = db_painel.abrir_rodada(engine, "temporario")
    db_painel.gravar_observacoes(
        engine, {"painel_shiller_lucro": [(dt.date(2026, 9, 1), 295.5184)]},
        rid, dt.datetime(2026, 12, 1, 13, 32))
    assert db_painel.max_data_serie(engine, "painel_shiller_lucro") == \
        dt.date(2026, 9, 1)

    velho = _registro_yale(registro_shiller)
    monkeypatch.setattr(
        shiller, "registro_com_diagnostico",
        lambda: (velho, [{"fonte": "teste", "resultado": "ok",
                          "detalhe": "arquivo velho"}]))
    with pytest.raises(shiller.ErroShiller):
        robo_painel._coletar_shiller(engine)
    # o banco continua com o lucro bom
    assert db_painel.max_data_serie(engine, "painel_shiller_lucro") == \
        dt.date(2026, 9, 1)

    monkeypatch.setattr(
        shiller, "registro_com_diagnostico",
        lambda: (registro_shiller, [{"fonte": "teste", "resultado": "ok",
                                     "detalhe": "arquivo fresco"}]))
    obs, extra = robo_painel._coletar_shiller(engine)
    assert obs["painel_shiller_lucro"][-1] == (dt.date(2026, 9, 1), 295.5184)
    assert extra["tentativas"]


# --- Correção pós-merge Fase 2 (01/12/2026, noite) -----------------------
# A primeira rodada de PRODUÇÃO da Fase 2 morreu em segundos:
# garantir_fontes_e_series gravava a fonte painel_cripto com
# pais="global" (6 caracteres) numa coluna String(3) — o Postgres
# rejeita (StringDataRightTruncation), o SQLite das branches ignora.
# E o build do site quebrava com o snapshot da Fase 1 (sem catalogo).
# Estes testes exercitam o caminho que só a produção tinha: banco
# permanente com estado da Fase 1 + limites de VARCHAR do Postgres.


def test_validar_larguras_pega_varchar_estourado():
    from painel import db_painel
    with pytest.raises(ValueError, match=r"fonte\.pais"):
        db_painel._validar_larguras(db.fonte, {"pais": "global"})
    db_painel._validar_larguras(db.fonte, {"pais": "USA", "nome": "x" * 500})


def test_garantir_respeita_limites_varchar():
    """Tudo que garantir grava cabe nas colunas (Postgres rejeitaria)."""
    from painel import db_painel, fontes as FONTES
    from sqlalchemy import select

    engine = create_engine("sqlite://")
    db.preparar(engine)
    extras = robo_painel._series_zq_extra(dt.date(2026, 12, 1))
    extras += FONTES.series_constituintes(["BRK.B", "AAPL", "BF.B"])
    db_painel.garantir_fontes_e_series(engine, extras)
    with engine.connect() as c:
        for tabela in (db.fonte, db.serie):
            linhas = c.execute(select(tabela)).mappings().all()
            assert linhas
            for linha in linhas:
                for coluna in tabela.columns:
                    limite = getattr(coluna.type, "length", None)
                    valor = linha[coluna.name]
                    if isinstance(valor, str) and limite:
                        assert len(valor) <= limite, (
                            f"{tabela.name}.{coluna.name}={valor!r} "
                            f"({len(valor)} > {limite})")


def _anterior_fase1(series, registro_shiller, strip_zq):
    """Snapshot no formato da Fase 1: sem as chaves da Fase 2."""
    snap = SNAP.montar_snapshot(_series_com_shiller(series, registro_shiller),
                                strip_zq, COLETA)
    for chave in ("catalogo", "_series_detalhe", "breadth", "internos",
                  "fear_greed", "cot", "cot_nq", "liqn", "ici", "cripto",
                  "cross_asset", "contexto", "correlacao", "rrg",
                  "rrg_extras", "rrg_cross", "macro2",
                  "recessao_profunda", "calendario", "boletim",
                  "pendentes_fase2"):
        snap.pop(chave, None)
    snap["meta"]["fase"] = "Fase 1"
    return snap


def test_rodada_sobre_estado_fase1(series, registro_shiller, strip_zq,
                                   monkeypatch, tmp_path):
    """Rodada completa sobre banco semeado como a produção da Fase 1:
    esquema 0010, séries e snapshot antigos. A rodada migra (0011),
    faz upsert sobre as linhas existentes, lê o snapshot antigo como
    `anterior` e grava o novo — sem quebrar."""
    from painel import db_painel, fontes as FONTES
    from painel.connectors import sondas

    engine = create_engine("sqlite://")
    db.preparar(engine, ate="0010")
    assert db.versao_do_banco(engine) == "0010"
    db_painel.garantir_fontes_e_series(engine)
    rid = db_painel.abrir_rodada(engine, "permanente")

    por_chave = FONTES.por_chave()
    obs = {}
    for chave, serie in _series_com_shiller(series, registro_shiller).items():
        if chave in por_chave:
            obs[por_chave[chave]["id"]] = [(d, v) for d, v in serie
                                           if v is not None]
    for (ano, mes), item in strip_zq.items():
        obs[FONTES.id_zq(ano, mes)] = [(item["data"], item["preco"])]
    db_painel.gravar_observacoes(engine, obs, rid, dt.datetime(2026, 12, 1, 16, 9))
    anterior = _anterior_fase1(series, registro_shiller, strip_zq)
    db_painel.gravar_snapshot(engine, REF, anterior, rid)
    db_painel.fechar_rodada(engine, rid, "ok")

    monkeypatch.setattr(robo_painel, "COLETORES", [])
    monkeypatch.setattr(robo_painel, "_coletar_constituintes",
                        lambda engine, hoje, limite: ({}, {}))
    monkeypatch.setattr(robo_painel, "_coletar_putcall",
                        lambda engine, limite: ({}, {}))
    monkeypatch.setattr(robo_painel, "_coletar_documentos",
                        lambda engine, hoje: {})
    monkeypatch.setattr(robo_painel, "_agregar_ndx",
                        lambda engine, series, agora, limite: ({}, {}))
    monkeypatch.setattr(sondas, "todas", lambda: [])

    destino = str(tmp_path / "painel.json")
    rel = robo_painel.rodada(engine, banco="permanente",
                             exportar_para=destino, agora=COLETA)
    assert db.versao_do_banco(engine) == "0011"
    assert rel["refDate"] == "2026-11-30"
    novo = db_painel.ultimo_snapshot(engine)
    assert novo["meta"]["refDate"] == "2026-11-30"
    assert novo["valuacao"]["pe"]["valor"] == pytest.approx(24.8537, abs=0.01)
    status = {b["id"]: b["status"] for b in novo["frescor"]}
    assert "pendente" not in status.values()
    assert (tmp_path / "painel.json").exists()
    assert (tmp_path / "catalogo.json").exists()


def test_putcall_backfill_comeca_pelo_mais_recente(banco_painel, monkeypatch):
    """Backfill do Put/Call: o pregão de hoje entra na 1ª rodada.

    Regressão da estreia da Fase 2 (01/12/2026): o backfill antigo
    preenchia 2019→2023 primeiro e o placar leu 0,91 de 2023-05-04
    como valor corrente. O pedido tem que começar pelo limite.
    """
    from painel.connectors import putcall

    db_painel, engine = banco_painel
    rid = db_painel.abrir_rodada(engine, "temporario")
    # estado pós-estreia: só o passado distante gravado
    db_painel.gravar_observacoes(
        engine,
        {"painel_putcall": [(dt.date(2019, 10, 7), 0.80),
                            (dt.date(2023, 5, 4), 0.91)]},
        rid, dt.datetime(2026, 12, 1, 21, 54))

    pedidos = {}

    def historico_falso(datas):
        pedidos["datas"] = list(datas)
        return {d: 0.89 for d in datas}

    monkeypatch.setattr(putcall, "historico", historico_falso)
    obs, extra = robo_painel._coletar_putcall(engine, REF)
    datas = pedidos["datas"]
    assert datas[0] == REF  # hoje primeiro
    assert len(datas) == 900
    assert dt.date(2023, 5, 4) not in datas  # já gravado não repete
    assert obs["painel_putcall"][-1] == (REF, 0.89)
    assert extra["obtidos"] == 900

# ---------- acabamento Fase 2 (cheques das 20h20 de 01/12/2026) ----------

def _series_cpi_be():
    """CPI mensal (36 meses) + T10YIE diário com média ≠ último valor."""
    cpi = []
    nivel = 300.0
    data = dt.date(2023, 11, 1)
    for _ in range(36):
        nivel *= 1.003
        cpi.append((data, nivel))
        data = dt.date(data.year + (data.month // 12), data.month % 12 + 1, 1)
    # BE diário: outubro/2026 média 2,35 (20 dias a 2,35), novembro
    # cai para 2,15 no fim — média do mês do CPI ≠ BE corrente.
    be = []
    dia = dt.date(2023, 11, 1)
    while dia <= dt.date(2026, 11, 30):
        if dia < dt.date(2026, 11, 1):
            valor = 2.35
        elif dia < dt.date(2026, 11, 20):
            valor = 2.25
        else:
            valor = 2.15
        be.append((dia, valor))
        dia += dt.timedelta(days=1)
    return {"cpi": cpi, "t10yie": be, "t5yie": [(dt.date(2026, 11, 30), 2.17)],
            "t5yifr": [(dt.date(2026, 11, 30), 2.13)]}


def test_divergencia_atual_usa_o_mesmo_be_da_tabela():
    """Texto e tabela da aba Juros não podem mostrar dois breakevens.

    Defeito de 01/12/2026: o parágrafo citava gap +1,60pp (BE médio
    de outubro, 2,35) e a tabela +1,80pp (BE diário corrente, 2,15).
    """
    from painel.domain import macro2 as M2

    series = _series_cpi_be()
    ref = dt.date(2026, 11, 30)
    div = M2.divergencia_cpi_be(series, ref)
    assert div is not None
    # yoy do CPI sintético: 1,003^12 − 1 ≈ 3,66%
    inflacao = {"cpi": {"yoy": div["atual"]["cpi"], "data": "2026-10-01"}}
    tabela = M2.realizado_precificado(series, ref, inflacao)
    linha_cpi = tabela["linhas"][0]
    assert div["atual"]["be"] == tabela["be10y"] == 2.15
    assert div["atual"]["be_data"] == "2026-11-30"
    assert div["atual"]["gap"] == linha_cpi["gap"]
    # a base mensal segue declarada à parte (episódios são mensais)
    assert div["atual"]["be_mes_media"] == pytest.approx(2.35)
    assert div["atual"]["gap_mes_media"] != div["atual"]["gap"]


def test_parse_quote_caps():
    from painel.connectors import yahoo

    dados = {"quoteResponse": {"result": [
        {"symbol": "AAPL", "marketCap": 5103557279744},
        {"symbol": "MSFT", "marketCap": 3530858430464},
        {"symbol": "SEMCAP"},
        {"symbol": "ZERO", "marketCap": 0},
    ]}}
    caps = yahoo.parse_quote_caps(dados)
    assert caps == {"AAPL": 5103557279744.0, "MSFT": 3530858430464.0}
    assert yahoo.parse_quote_caps({}) == {}


def test_peso_tech_por_caps():
    from painel.domain import breadth as BR

    constituintes = [
        {"ticker": "AAA", "setor": "Information Technology"},
        {"ticker": "BBB", "setor": "Health Care"},
        {"ticker": "CCC", "setor": "Information Technology"},
    ]
    caps = {"AAA": 3e12, "BBB": 1e12}  # CCC sem cap: fora, declarado
    peso = BR.peso_tech_por_caps(constituintes, caps, REF)
    assert peso["pct"] == pytest.approx(75.0)
    assert peso["n_com_cik"] == 2
    assert "Yahoo" in peso["fonte"]
    assert BR.peso_tech_por_caps(constituintes, {}, REF) is None


def _documentos_mapa(com_caps=True):
    lista_sp = [
        {"ticker": "AAA", "setor": "Information Technology"},
        {"ticker": "BBB", "setor": "Health Care"},
    ]
    documentos = {"lista_sp": lista_sp, "lista_ndx": []}
    if com_caps:
        documentos["mktcap_por_ticker"] = {"AAA": 3.0e12, "BBB": 1.0e12}
        documentos["mktcap_data"] = "2026-12-01"
    return documentos


def _series_mapa(series):
    s = dict(series)
    dias = [REF - dt.timedelta(days=i) for i in range(300, -1, -1)]
    s["acao_aaa"] = [(d, 100.0 + i * 0.01) for i, d in enumerate(dias)]
    s["acao_bbb"] = [(d, 50.0 + i * 0.005) for i, d in enumerate(dias)]
    s["preco_aaa"] = s["acao_aaa"]
    s["preco_bbb"] = s["acao_bbb"]
    return s


def test_mapa_recebe_pesos_do_yahoo_sem_edgar(series, registro_shiller,
                                              strip_zq):
    """Sem ações do EDGAR (403), o treemap usa o valor de mercado do
    Yahoo e declara fonte/data/cobertura — áreas iguais com legenda
    de proporcionalidade foi o defeito de 01/12/2026."""
    s = _series_mapa(_series_com_shiller(series, registro_shiller))
    snap = SNAP.montar_snapshot(s, strip_zq, COLETA_POS_FECHAMENTO,
                                documentos=_documentos_mapa())
    internos = snap["internos"]
    caps = {i["t"]: i.get("mktcap_bi") for i in internos["mapa"]}
    assert caps == {"AAA": 3000.0, "BBB": 1000.0}
    pesos = internos["mapa_pesos"]
    assert "Yahoo" in pesos["fonte"]
    assert pesos["data"] == "2026-12-01"
    assert pesos["n_com_peso"] == 2 and pesos["n_total"] == 2
    # peso de tech também sai dos caps, com fonte declarada
    assert internos["peso_tech"]["pct"] == pytest.approx(75.0)
    assert "Yahoo" in internos["peso_tech"]["fonte"]


def test_mapa_sem_pesos_declara_ausencia(series, registro_shiller, strip_zq):
    s = _series_mapa(_series_com_shiller(series, registro_shiller))
    snap = SNAP.montar_snapshot(s, strip_zq, COLETA_POS_FECHAMENTO,
                                documentos=_documentos_mapa(com_caps=False))
    pesos = snap["internos"]["mapa_pesos"]
    assert pesos["fonte"] is None
    assert pesos["n_com_peso"] == 0
    assert all(i.get("mktcap_bi") is None
               for i in snap["internos"]["mapa"])


def test_mapa_caps_multiclasse_rateados_por_cik(series, registro_shiller,
                                                strip_zq):
    """GOOG/GOOGL: o Yahoo devolve o cap da companhia em cada classe;
    o mapa rateia por CIK para não contar a Alphabet duas vezes."""
    s = _series_mapa(_series_com_shiller(series, registro_shiller))
    dias = [REF - dt.timedelta(days=i) for i in range(300, -1, -1)]
    s["acao_ccc"] = [(d, 80.0 + i * 0.008) for i, d in enumerate(dias)]
    s["preco_ccc"] = s["acao_ccc"]
    documentos = {
        "lista_sp": [
            {"ticker": "AAA", "setor": "Information Technology",
             "cik": "111"},
            {"ticker": "BBB", "setor": "Health Care", "cik": "222"},
            {"ticker": "CCC", "setor": "Information Technology",
             "cik": "111"},
        ],
        "lista_ndx": [],
        "mktcap_por_ticker": {"AAA": 3.0e12, "BBB": 1.0e12, "CCC": 3.0e12},
        "mktcap_data": "2026-12-01",
    }
    snap = SNAP.montar_snapshot(s, strip_zq, COLETA_POS_FECHAMENTO,
                                documentos=documentos)
    caps = {i["t"]: i.get("mktcap_bi") for i in snap["internos"]["mapa"]}
    assert caps == {"AAA": 1500.0, "BBB": 1000.0, "CCC": 1500.0}
    # tech = AAA+CCC rateados = 3 tri de 4 tri
    assert snap["internos"]["peso_tech"]["pct"] == pytest.approx(75.0)


def test_tentar_db_repete_em_falha_transitoria(monkeypatch):
    """Conexão derrubada pelo pooler no meio do garantir não mata a
    rodada: a transação idempotente é repetida (01/12/2026, 23h51)."""
    from sqlalchemy.exc import OperationalError

    from painel import db_painel

    monkeypatch.setattr(db_painel.time, "sleep", lambda s: None)
    tentativas = {"n": 0}

    def instavel():
        tentativas["n"] += 1
        if tentativas["n"] < 3:
            raise OperationalError("SELECT 1", {}, Exception("conexão caiu"))
        return "ok"

    assert db_painel._tentar_db(instavel) == "ok"
    assert tentativas["n"] == 3

    def sempre_falha():
        raise OperationalError("SELECT 1", {}, Exception("conexão caiu"))

    with pytest.raises(OperationalError):
        db_painel._tentar_db(sempre_falha, tentativas=2)
