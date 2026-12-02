# -*- coding: utf-8 -*-
"""Acesso ao banco do painel — mesma tabela `observacao` do Stratum.

Decisões de convivência (decisão 0019):
- As séries do painel vivem em `serie`/`observacao` com ids `painel_*` e
  grupo "painel". Entram com ativa=False: no Stratum, "ativa" significa
  "na lista do Stratum" — o painel lê as suas séries pelo prefixo, e a
  régua do Stratum (que só lê ativas) nunca as mistura.
- Nada de `gravar_series`/`gravar_fontes` do Stratum (elas desativam o
  que não está na lista passada): aqui, upserts escopados aos ids do
  painel, que nunca tocam linhas do Stratum.
- Observações: só entra o que é novo ou revisão (mesma semântica de
  mercados.gravar); nada é apagado nem reescrito (regra 2).
- O snapshot calculado fica em `painel_snapshot` (migração 0010).
"""
import datetime as dt
import json
import time

from sqlalchemy import select

from stratum import db

from . import fontes as FONTES

FONTES_PAINEL = [
    dict(id="painel_yahoo", nome="Painel: Yahoo Finance (chart API)",
         tipo="dados", pais="USA", idioma="en",
         url="https://query2.finance.yahoo.com/v8/finance/chart/",
         criterio="Preços e futuros do Painel de Mercado (decisão 0019).",
         nivel=3, controle="privado", controlador="grupo:yahoo",
         controlador_nome="Yahoo Inc., controlada por fundos da Apollo Global Management desde 2021 (a Verizon ficou com 10%)",
         controlador_fonte="https://en.wikipedia.org/wiki/Yahoo ; https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html"),
    dict(id="painel_fred", nome="Painel: FRED (Federal Reserve de St. Louis)",
         tipo="dados", pais="USA", idioma="en",
         url="https://fred.stlouisfed.org/graph/fredgraph.csv",
         criterio="Juros, crédito e macro do Painel de Mercado (decisão 0019).",
         nivel=1, controle="publico", controlador="estado:USA",
         controlador_nome="Federal Reserve Bank of St. Louis (banco central dos EUA)",
         controlador_fonte="https://fred.stlouisfed.org/legal/"),
    dict(id="painel_cboe", nome="Painel: CBOE (CSVs públicos de índices)",
         tipo="dados", pais="USA", idioma="en",
         url="https://cdn.cboe.com/api/global/us_indices/daily_prices/",
         criterio="Índices de volatilidade do Painel de Mercado (decisão 0019).",
         nivel=3, controle="privado", controlador="grupo:cboe",
         controlador_nome="Cboe Global Markets, Inc. (bolsa de opções de Chicago)",
         controlador_fonte="https://www.cboe.com/about/"),
    dict(id="painel_shiller", nome="Painel: registro Shiller (Yale)",
         tipo="dados", pais="USA", idioma="en",
         url="http://www.econ.yale.edu/~shiller/data/ie_data.xls",
         criterio="Valuation próprio do Painel de Mercado (decisão 0019).",
         nivel=2, controle="privado", controlador="org:yale",
         controlador_nome="Robert J. Shiller / Yale University (registro público de preços, dividendos e lucros)",
         controlador_fonte="http://www.econ.yale.edu/~shiller/data.htm"),
    dict(id="painel_cripto", nome="Painel: cripto (alternative.me + CoinGecko)",
         tipo="dados", pais=None, idioma="en",
         url="https://api.alternative.me/fng/",
         criterio="Fear & Greed cripto e dominância BTC do Painel de Mercado (Fase 2).",
         nivel=3, controle="privado", controlador="grupo:alternative-me",
         controlador_nome="alternative.me (índice Fear & Greed cripto)",
         controlador_fonte="https://alternative.me/crypto/fear-and-greed-index/"),
    dict(id="painel_edgar", nome="Painel: SEC EDGAR (demonstrações)",
         tipo="dados", pais="USA", idioma="en",
         url="https://data.sec.gov/api/xbrl/companyconcept/",
         criterio="Lucros e ações dos constituintes do Nasdaq-100 (Fase 2 do painel).",
         nivel=1, controle="publico", controlador="estado:USA",
         controlador_nome="U.S. Securities and Exchange Commission (SEC)",
         controlador_fonte="https://www.sec.gov/edgar"),
    dict(id="painel_cftc", nome="Painel: CFTC Commitments of Traders",
         tipo="dados", pais="USA", idioma="en",
         url="https://www.cftc.gov/MarketReports/CommitmentsofTraders/",
         criterio="Posicionamento COT do Painel de Mercado (Fase 2).",
         nivel=1, controle="publico", controlador="estado:USA",
         controlador_nome="Commodity Futures Trading Commission (CFTC)",
         controlador_fonte="https://www.cftc.gov/"),
    dict(id="painel_liqn", nome="Painel: LIQN (fatores, via MCP)",
         tipo="dados", pais="USA", idioma="en",
         url="https://api.liqn.ai/mcp",
         criterio="Regimes e fatores do LIQN no Painel de Mercado (Fase 2).",
         nivel=3, controle="privado", controlador="empresa:liqn",
         controlador_nome="LIQN.ai (factor analytics; fundador Jared Kubin)",
         controlador_fonte="https://liqn.ai/"),
    dict(id="painel_ici", nome="Painel: ICI (fluxos semanais)",
         tipo="dados", pais="USA", idioma="en",
         url="https://www.ici.org/research/stats/flows",
         criterio="Fluxos de fundos do Painel de Mercado (Fase 2).",
         nivel=2, controle="privado", controlador="org:ici",
         controlador_nome="Investment Company Institute (associação de fundos dos EUA)",
         controlador_fonte="https://www.ici.org/about-ici"),
    dict(id="painel_github", nome="Painel: listas de constituintes (GitHub datasets)",
         tipo="dados", pais="USA", idioma="en",
         url="https://github.com/datasets/s-and-p-500-companies",
         criterio="Lista de constituintes do S&P 500 para breadth/internos (Fase 2).",
         nivel=3, controle="privado", controlador="comunidade:github",
         controlador_nome="datasets/s-and-p-500-companies (lista pública mantida no GitHub)",
         controlador_fonte="https://github.com/datasets/s-and-p-500-companies"),
]

FONTE_POR_FONTE = {"yahoo": "painel_yahoo", "fred": "painel_fred",
                   "cboe": "painel_cboe", "shiller": "painel_shiller",
                   "edgar": "painel_edgar", "cftc": "painel_cftc",
                   "liqn": "painel_liqn", "ici": "painel_ici",
                   "github": "painel_github"}

UNIDADES = {
    "spx": "pontos", "vix": "pontos de vol", "move": "pontos de vol",
    "dxy": "índice", "hy_oas": "pp", "ccc_oas": "pp", "ig_oas": "pp",
    "baa10y": "pp", "premio_prazo_10y": "%", "real10y": "%",
}


def _validar_larguras(tabela, linha):
    """Falha cedo e legível se um texto não cabe na coluna.

    O SQLite (banco temporário das branches) ignora o limite de
    VARCHAR; o Postgres de produção rejeita — foi assim que
    pais="global" (6) numa coluna String(3) derrubou a primeira
    rodada de produção da Fase 2 sem nenhuma branch perceber
    (01/12/2026). Validar aqui faz a branch enxergar o mesmo erro.
    """
    for coluna in tabela.columns:
        valor = linha.get(coluna.name)
        limite = getattr(coluna.type, "length", None)
        if isinstance(valor, str) and limite and len(valor) > limite:
            raise ValueError(
                f"{tabela.name}.{coluna.name}: {valor!r} tem "
                f"{len(valor)} caracteres, limite {limite}")


def _upsert_escopado(conexao, tabela, linha):
    """Insere ou atualiza UMA linha por id — nunca toca outras linhas.

    A coluna `ativa` só é gravada na inserção (False); atualizações não a
    tocam, para não brigar com o `gravar_*` do Stratum.
    """
    _validar_larguras(tabela, linha)
    from sqlalchemy.dialects import postgresql, sqlite
    dialeto = postgresql if conexao.dialect.name == "postgresql" else sqlite
    stmt = dialeto.insert(tabela).values(linha)
    atualizaveis = {k: stmt.excluded[k] for k in linha
                    if k not in ("id", "ativa")}
    conexao.execute(stmt.on_conflict_do_update(
        index_elements=["id"], set_=atualizaveis))


def _tentar_db(operacao, tentativas=3, espera=5):
    """Repete uma operação de banco em falha transitória de conexão.

    O pooler do Supabase derruba conexões sob concorrência com o robô
    de 15 min: as rodadas de 01/12/2026 23h51 e 23h56 (BRT) morreram
    em `garantir_fontes_e_series` com a conexão invalidada no meio da
    transação (SQLAlchemy 2j85). Os upserts daqui são idempotentes —
    repetir a transação é seguro.
    """
    from sqlalchemy.exc import OperationalError

    ultimo = None
    for i in range(tentativas):
        try:
            return operacao()
        except OperationalError as e:
            ultimo = e
            time.sleep(espera * (i + 1))
    raise ultimo


def garantir_fontes_e_series(engine, series_extra=()):
    """Garante as fontes e séries do painel no banco (ids painel_*)."""
    _garantir_fontes_e_series(engine, series_extra)


def _garantir_fontes_e_series(engine, series_extra=()):
    # Transações curtas (uma por fonte, séries em lotes de 50): uma
    # transação única com 200+ upserts morria inteira quando o pooler
    # derrubava a conexão ou um lock do robô segurava a linha
    # (falhas de 01/12/2026 23h51–23h59). Lote curto + retry = a
    # rodada sobrevive ao soluço.
    for f in FONTES_PAINEL:
        _tentar_db(lambda f=f: _upsert_um(engine, db.fonte,
                                          {**f, "ativa": False}))
    todas = FONTES.SERIES + FONTES.SERIES_SHILLER + list(series_extra)
    for i in range(0, len(todas), 50):
        lote = todas[i:i + 50]
        _tentar_db(lambda lote=lote: _upsert_lote_series(engine, lote))


def _upsert_um(engine, tabela, linha):
    with engine.begin() as c:
        _upsert_escopado(c, tabela, linha)


def _upsert_lote_series(engine, lote):
    with engine.begin() as c:
        for s in lote:
            _upsert_escopado(c, db.serie, {
                "id": s["id"],
                "fonte_id": FONTE_POR_FONTE[s["fonte"]],
                "codigo": s.get("simbolo", s["chave"]),
                "nome": s["nome"],
                "unidade": UNIDADES.get(s["chave"], "valor"),
                "pais": "USA",
                "frequencia": s["frequencia"],
                "medida": "diferenca",
                "grupo": "painel",
                "ativa": False,
            })


def abrir_rodada(engine, banco):
    with engine.begin() as c:
        r = c.execute(db.rodada.insert().values(
            iniciada_em=db.agora(), situacao="rodando", banco=banco,
            versao="painel-0.1"))
        return r.inserted_primary_key[0]


def fechar_rodada(engine, rodada_id, situacao):
    with engine.begin() as c:
        c.execute(db.rodada.update().where(db.rodada.c.id == rodada_id)
                  .values(terminada_em=db.agora(), situacao=situacao))


def registrar_coleta(engine, rodada_id, fonte_id, iniciada, situacao,
                     lidos, novos, erro=None):
    with engine.begin() as c:
        c.execute(db.coleta.insert().values(
            rodada_id=rodada_id, fonte_id=fonte_id, iniciada_em=iniciada,
            terminada_em=db.agora(), situacao=situacao, itens_lidos=lidos,
            itens_novos=novos, erro=erro))


def gravar_observacoes(engine, observacoes_por_id, rodada_id, conhecido_em):
    """Grava só o novo/revisado (espelho escopado de mercados.gravar).

    observacoes_por_id: {serie_id: [(data, valor)]}. Devolve quantas
    linhas entraram.
    """
    total = 0
    with engine.begin() as c:
        for serie_id, obs in observacoes_por_id.items():
            if not obs:
                continue
            atuais = {}
            for d, v in c.execute(
                    select(db.observacao.c.data, db.observacao.c.valor)
                    .where(db.observacao.c.serie_id == serie_id,
                           db.observacao.c.data >= min(d for d, _ in obs))
                    .order_by(db.observacao.c.id)):
                atuais[d] = v
            linhas = []
            for d, v in obs:
                if atuais.get(d) == v:
                    continue
                atuais[d] = v
                linhas.append(dict(serie_id=serie_id, data=d, valor=v,
                                   rodada_id=rodada_id,
                                   conhecido_em=conhecido_em))
            for i in range(0, len(linhas), 1000):
                c.execute(db.observacao.insert(), linhas[i:i + 1000])
            total += len(linhas)
    return total


def carregar_series(engine):
    """Lê as séries do painel: {chave: [(data, valor)]} + strip ZQ.

    Revisão: vale o último registro conhecido de cada data (ordem de id).
    """
    por_id = {}
    with engine.connect() as c:
        linhas = c.execute(
            select(db.observacao.c.serie_id, db.observacao.c.data,
                   db.observacao.c.valor)
            .where(db.observacao.c.serie_id.like("painel\\_%", escape="\\"))
            .order_by(db.observacao.c.id))
        for serie_id, data, valor in linhas:
            por_id.setdefault(serie_id, {})[data] = valor
    catalogo = FONTES.por_chave()
    id_para_chave = {s["id"]: s["chave"] for s in catalogo.values()}
    series = {}
    strip = {}
    for serie_id, mapa in por_id.items():
        ordenada = sorted(mapa.items())
        if serie_id.startswith("painel_zq_"):
            _, _, ano, mes = serie_id.split("_")
            if ordenada:
                strip[(int(ano), int(mes))] = {
                    "preco": ordenada[-1][1], "data": ordenada[-1][0]}
            continue
        chave = id_para_chave.get(serie_id)
        if chave:
            series[chave] = ordenada
        elif serie_id.startswith("painel_acao_"):
            series["acao_" + serie_id[len("painel_acao_"):].lower()] = ordenada
        elif serie_id.startswith("painel_preco_"):
            series["preco_" + serie_id[len("painel_preco_"):].lower()] = ordenada
    return series, strip


def gravar_coleta_bruta(engine, fonte, referencia, payload, rodada_id):
    """Grava um documento de fonte não-serial (append-only)."""
    with engine.begin() as c:
        c.execute(db.painel_coleta_bruta.insert().values(
            fonte=fonte, referencia=referencia, coletado_em=db.agora(),
            payload=json.dumps(payload, ensure_ascii=False),
            rodada_id=rodada_id))


def ultima_coleta_bruta(engine, fonte):
    """Documento mais recente da fonte: {referencia, coletado_em, payload}."""
    with engine.connect() as c:
        linha = c.execute(
            select(db.painel_coleta_bruta)
            .where(db.painel_coleta_bruta.c.fonte == fonte)
            .order_by(db.painel_coleta_bruta.c.id.desc())
            .limit(1)).mappings().first()
    if not linha:
        return None
    return {"referencia": linha["referencia"],
            "coletado_em": linha["coletado_em"],
            "payload": json.loads(linha["payload"])}


def coletas_brutas(engine, fonte, limite=60):
    """Documentos recentes da fonte (mais novo primeiro)."""
    with engine.connect() as c:
        linhas = c.execute(
            select(db.painel_coleta_bruta)
            .where(db.painel_coleta_bruta.c.fonte == fonte)
            .order_by(db.painel_coleta_bruta.c.id.desc())
            .limit(limite)).mappings().all()
    return [{"referencia": l["referencia"], "coletado_em": l["coletado_em"],
             "payload": json.loads(l["payload"])} for l in linhas]


def max_data_serie(engine, serie_id):
    """Data da observação mais recente da série, ou None."""
    with engine.connect() as c:
        linha = c.execute(
            select(db.observacao.c.data)
            .where(db.observacao.c.serie_id == serie_id)
            .order_by(db.observacao.c.data.desc()).limit(1)).first()
    return linha[0] if linha else None


def datas_serie(engine, serie_id):
    """Datas já gravadas da série (conjunto), para backfill incremental."""
    with engine.connect() as c:
        linhas = c.execute(
            select(db.observacao.c.data)
            .where(db.observacao.c.serie_id == serie_id))
        return {linha[0] for linha in linhas}


def gravar_snapshot(engine, ref_date, payload, rodada_id):
    with engine.begin() as c:
        c.execute(db.painel_snapshot.insert().values(
            ref_date=ref_date, gerado_em=db.agora(),
            payload=json.dumps(payload, ensure_ascii=False),
            rodada_id=rodada_id))


def ultimo_snapshot(engine):
    with engine.connect() as c:
        linha = c.execute(
            select(db.painel_snapshot)
            .order_by(db.painel_snapshot.c.id.desc()).limit(1)).mappings().first()
    if not linha:
        return None
    return json.loads(linha["payload"])
