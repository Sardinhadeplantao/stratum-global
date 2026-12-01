"""Esquema do banco e acesso. PostgreSQL (Supabase) em produção, SQLite em testes e no banco temporário.

Regras que o esquema garante:
- todo registro tem a data em que o sistema soube dele (`conhecido_em`), em UTC;
- documento repetido não entra duas vezes (`documento.hash` é único);
- nada é apagado nem reescrito: o robô só insere.
Mudou o esquema? Crie uma migração nova em `migracoes/versions/` (o robô aplica sozinho na próxima rodada).
"""
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import (BigInteger, Boolean, Column, Date, DateTime, Float, ForeignKey, Index, Integer, MetaData, String, Table,
                        Text, create_engine)
from sqlalchemy.dialects import postgresql, sqlite

md = MetaData()
Id = BigInteger().with_variant(Integer, "sqlite")  # SQLite só autoincrementa INTEGER

fonte = Table(
    "fonte", md,
    Column("id", String(64), primary_key=True),
    Column("nome", Text, nullable=False),
    Column("tipo", String(16), nullable=False),        # oficial | imprensa | dados | social
    Column("pais", String(3)),                          # ISO 3166 alfa-3 de onde a fonte publica
    Column("idioma", String(8)),
    Column("url", Text, nullable=False),                # endereço lido pelo robô
    Column("criterio", Text),                           # por que a fonte está na lista
    Column("ativa", Boolean, nullable=False),
    # Ficha da fonte (decisão 0008)
    Column("nivel", Integer),                           # 1 governo, 2 multilateral, 3 empresa, 4 imprensa, 5 rede social
    Column("controle", String(16)),                     # privado | publico | estatal | multilateral
    Column("controlador", String(64)),                  # mesmo controlador = uma voz só
    Column("controlador_nome", Text),
    Column("controlador_fonte", Text),                  # onde está escrito quem controla (endereços separados por " ; ")
)

rodada = Table(
    "rodada", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("iniciada_em", DateTime, nullable=False),
    Column("terminada_em", DateTime),
    Column("situacao", String(16), nullable=False),    # rodando | ok | parcial | falhou
    Column("banco", String(16), nullable=False),       # permanente | temporario
    Column("versao", String(32), nullable=False),
)

coleta = Table(
    "coleta", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("rodada_id", Id, ForeignKey("rodada.id"), nullable=False),
    Column("fonte_id", String(64), ForeignKey("fonte.id"), nullable=False),
    Column("iniciada_em", DateTime, nullable=False),
    Column("terminada_em", DateTime),
    Column("situacao", String(16), nullable=False),    # ok | falhou
    Column("itens_lidos", Integer, nullable=False),
    Column("itens_novos", Integer, nullable=False),
    Column("erro", Text),
    Index("ix_coleta_fonte", "fonte_id", "iniciada_em"),
)

documento = Table(
    "documento", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("hash", String(64), nullable=False, unique=True),
    Column("fonte_id", String(64), ForeignKey("fonte.id"), nullable=False),
    Column("rodada_id", Id, ForeignKey("rodada.id")),
    Column("url", Text),
    Column("titulo", Text, nullable=False),
    Column("resumo", Text),                             # trecho curto; o texto inteiro fica na fonte
    Column("publicado_em", DateTime),                   # o que a fonte diz
    Column("conhecido_em", DateTime, nullable=False),   # quando o robô viu pela primeira vez
    Index("ix_documento_conhecido", "conhecido_em"),
    Index("ix_documento_fonte", "fonte_id", "conhecido_em"),
)

resumo = Table(
    "resumo", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("horario", DateTime, nullable=False, unique=True),  # 7:30, 12:00 ou 19:00 de Brasília, em UTC
    Column("enviado_em", DateTime, nullable=False),
    Column("situacao", String(16), nullable=False),            # enviado | sem_telegram
    Column("texto", Text, nullable=False),                     # o que foi enviado (decisão 0005)
)

# Cada notícia entra numa história uma vez só, e a ligação nunca muda (decisão 0009). A história recebe o id da
# primeira notícia dela; a regra que fez a ligação fica gravada.
historia_documento = Table(
    "historia_documento", md,
    Column("documento_id", Id, ForeignKey("documento.id"), primary_key=True),
    Column("historia_id", Id, ForeignKey("documento.id"), nullable=False),
    Column("conhecido_em", DateTime, nullable=False),   # quando o robô fez a ligação
    Column("regra", String(32), nullable=False),        # versão da regra (historias-0.1)
    Index("ix_historia_documento_historia", "historia_id"),
)

# Tradução automática gratuita de um campo do documento (decisão 0010). O original fica como está; a tradução
# entra uma vez, com o modelo que a fez, e nunca é reescrita.
traducao = Table(
    "traducao", md,
    Column("documento_id", Id, ForeignKey("documento.id"), primary_key=True),
    Column("campo", String(16), primary_key=True),       # titulo
    Column("idioma", String(8), primary_key=True),       # pt
    Column("texto", Text, nullable=False),
    Column("modelo", String(64), nullable=False),        # argos-en_pb-1.9
    Column("conhecido_em", DateTime, nullable=False),
)

# Séries de dados (decisão 0011). A lista vive no código (`fontes.SERIES`), como as fontes.
serie = Table(
    "serie", md,
    Column("id", String(64), primary_key=True),
    Column("fonte_id", String(64), ForeignKey("fonte.id"), nullable=False),
    Column("codigo", String(64), nullable=False),       # o código na fonte (USD, DEXBZUS)
    Column("nome", Text, nullable=False),
    Column("unidade", Text, nullable=False),
    Column("pais", String(3)),                          # país ligado à série (ISO 3166 alfa-3)
    Column("frequencia", String(16), nullable=False),   # diaria | mensal
    Column("medida", String(32), nullable=False),       # variacao_pct | diferenca (domain/regua.py)
    Column("ativa", Boolean, nullable=False),
    Column("grupo", String(16)),                        # moedas | juros | bolsas | commodities | cripto (decisão 0013)
)

# Cada valor entra uma vez. Se a fonte revisar um valor já publicado, o novo entra como registro novo e o antigo fica:
# a leitura de um momento usa só o que o sistema sabia nele.
observacao = Table(
    "observacao", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("serie_id", String(64), ForeignKey("serie.id"), nullable=False),
    Column("data", Date, nullable=False),               # quando aconteceu (o dia da cotação)
    Column("valor", Float, nullable=False),
    Column("rodada_id", Id, ForeignKey("rodada.id")),
    Column("conhecido_em", DateTime, nullable=False),   # quando o robô soube
    Index("ix_observacao_serie", "serie_id", "data", "conhecido_em"),
)

# Contrato futuro que valia em cada dia, quando a fonte diz (decisão 0014). No dia em que muda, a variação da série
# não mede o mercado e fica fora da régua. Só inserção: o contrato de um dia é o último registro dele.
contrato_futuro = Table(
    "contrato_futuro", md,
    Column("serie_id", String(64), ForeignKey("serie.id"), primary_key=True),
    Column("data", Date, primary_key=True),
    Column("contrato", String(32), primary_key=True),   # "Dec 26"
    Column("conhecido_em", DateTime, nullable=False),
)

# Evento com lugar no mapa (decisão 0014): hoje, terremotos do USGS. Cada versão entra uma vez; revisão da magnitude
# ou do lugar vira registro novo (regra 2), e o site mostra a mais recente de cada evento.
evento_local = Table(
    "evento_local", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("fonte_id", String(64), ForeignKey("fonte.id"), nullable=False),
    Column("ext_id", String(64), nullable=False),       # o código do evento na fonte
    Column("versao", String(64), nullable=False),       # o que identifica a versão na fonte (hora da atualização)
    Column("titulo", Text, nullable=False),
    Column("url", Text),
    Column("magnitude", Float),
    Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False),
    Column("ocorreu_em", DateTime, nullable=False),
    Column("conhecido_em", DateTime, nullable=False),
    Column("rodada_id", Id, ForeignKey("rodada.id")),
    Index("ux_evento_local_versao", "fonte_id", "ext_id", "versao", unique=True),
    Index("ix_evento_local_ocorreu", "ocorreu_em"),
)

# Arquivo conferido (decisão 0015): cada tabela de cada arquivamento, guardado num release do GitHub
arquivo = Table(
    "arquivo", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("etiqueta", String(64), nullable=False),     # arquivo-AAAA-MM-DD-HHMM (o release no GitHub)
    Column("tabela", String(64), nullable=False),
    Column("corte", DateTime, nullable=False),           # saiu o que o sistema conheceu antes disto
    Column("linhas", Integer, nullable=False),
    Column("sha256", String(64), nullable=False),        # impressão digital do arquivo da tabela
    Column("url", Text, nullable=False),
    Column("detalhe", Text),                             # JSON; nas notícias, quantas por fonte
    Column("feito_em", DateTime, nullable=False),
    Index("ux_arquivo_tabela", "etiqueta", "tabela", unique=True),
)

# Notícia arquivada continua contando como já vista (regra 3): os primeiros 60 bits do hash, 8 bytes
documento_arquivado = Table(
    "documento_arquivado", md,
    Column("hash_curto", BigInteger, primary_key=True, autoincrement=False),
    Column("arquivado_em", DateTime, nullable=False),
)

# Snapshot calculado do Painel de Mercado (decisão 0019): o JSON que o site mostra, um por rodada do painel.
# As séries do painel vivem em `serie`/`observacao` com ids `painel_*` e grupo "painel".
painel_snapshot = Table(
    "painel_snapshot", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("ref_date", Date, nullable=False),            # o fechamento a que o snapshot se refere
    Column("gerado_em", DateTime, nullable=False),       # quando o robô do painel calculou
    Column("payload", Text, nullable=False),             # o JSON completo do painel
    Column("rodada_id", Id, ForeignKey("rodada.id")),
    Index("ix_painel_snapshot_ref", "ref_date", "gerado_em"),
)

# Coleta bruta do painel (Fase 2): documentos de fontes não-seriais (COT, LIQN, ICI,
# constituintes, caches EDGAR), append-only; o snapshot lê o mais recente por fonte.
painel_coleta_bruta = Table(
    "painel_coleta_bruta", md,
    Column("id", Id, primary_key=True, autoincrement=True),
    Column("fonte", Text, nullable=False),
    Column("referencia", Date),
    Column("coletado_em", DateTime, nullable=False),
    Column("payload", Text, nullable=False),
    Column("rodada_id", Id, ForeignKey("rodada.id")),
    Index("ix_painel_coleta_bruta_fonte", "fonte", "coletado_em"),
)

MIGRACOES = Path(__file__).parent / "migracoes"


def agora() -> datetime:
    """Momento atual em UTC, sem fuso (padrão de todas as datas do banco)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def conectar(url: str | None):
    """Abre o banco. Sem URL, cria um SQLite temporário que some no fim da execução."""
    if not url:
        caminho = os.path.join(tempfile.mkdtemp(prefix="stratum-"), "temporario.db")
        url = f"sqlite:///{caminho}"
    elif url.startswith("postgresql://") or url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    return create_engine(url, pool_pre_ping=True)


def _alembic() -> AlembicConfig:
    cfg = AlembicConfig()
    cfg.set_main_option("script_location", str(MIGRACOES))
    return cfg


def preparar(engine, ate: str = "head") -> None:
    """Cria ou atualiza as tabelas aplicando as migrações pendentes. Rodar de novo não muda nada.
    `ate`: a versão do esquema a alcançar (a restauração de uma cópia sobe só até a versão dela)."""
    cfg = _alembic()
    with engine.begin() as conexao:
        cfg.attributes["connection"] = conexao
        command.upgrade(cfg, ate)


def versoes_do_esquema() -> list[str]:
    """As versões do esquema (migrações) que este código conhece, da mais antiga para a mais nova."""
    return [s.revision for s in reversed(list(ScriptDirectory.from_config(_alembic()).walk_revisions()))]


def versao_do_banco(engine) -> str | None:
    """A versão do esquema em que o banco está; None se nunca foi preparado."""
    with engine.connect() as c:
        return MigrationContext.configure(c).get_current_revision()


def inserir_ignorando_repetidos(conexao, tabela, linhas: list[dict], chave: str | list[str]) -> None:
    """Insere linhas; a que já existe (mesma `chave` única, de uma ou mais colunas) é ignorada, nunca sobrescrita."""
    if not linhas:
        return
    dialeto = postgresql if conexao.dialect.name == "postgresql" else sqlite
    for i in range(0, len(linhas), 1000):
        stmt = dialeto.insert(tabela).values(linhas[i:i + 1000]).on_conflict_do_nothing(
            index_elements=[chave] if isinstance(chave, str) else list(chave))
        conexao.execute(stmt)


def gravar_fontes(conexao, fontes: list[dict]) -> None:
    """A lista de fontes vive no código (`fontes.py`); o banco recebe a versão atual a cada rodada.
    Fonte que saiu da lista fica no banco como inativa: os documentos dela continuam com a origem."""
    dialeto = postgresql if conexao.dialect.name == "postgresql" else sqlite
    for f in fontes:
        linha = {k: f.get(k) for k in ("id", "nome", "tipo", "pais", "idioma", "url", "criterio", "nivel", "controle",
                                       "controlador", "controlador_nome", "controlador_fonte")} | {"ativa": f.get("ativa", True)}
        stmt = dialeto.insert(fonte).values(linha)
        conexao.execute(stmt.on_conflict_do_update(index_elements=["id"], set_={k: stmt.excluded[k] for k in linha if k != "id"}))
    conexao.execute(fonte.update().where(fonte.c.id.not_in([f["id"] for f in fontes])).values(ativa=False))


def gravar_series(conexao, series: list[dict]) -> None:
    """Como as fontes: o banco recebe a lista atual; série que saiu fica como inativa, com as observações."""
    dialeto = postgresql if conexao.dialect.name == "postgresql" else sqlite
    for s in series:
        linha = {k: s.get(k) for k in ("id", "codigo", "nome", "unidade", "pais", "frequencia", "medida", "grupo")} | {
            "fonte_id": s["fonte"], "ativa": s.get("ativa", True)}
        stmt = dialeto.insert(serie).values(linha)
        conexao.execute(stmt.on_conflict_do_update(index_elements=["id"], set_={k: stmt.excluded[k] for k in linha if k != "id"}))
    conexao.execute(serie.update().where(serie.c.id.not_in([s["id"] for s in series])).values(ativa=False))
