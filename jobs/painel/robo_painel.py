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
from .connectors import (cboe, cftc, constituintes as CONST, cripto, fred,
                         ici, liqn, putcall, shiller, sondas, yahoo)
from .domain import calendario as CAL, fedwatch as FW

VERSAO = "painel-0.2"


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
        try:
            obs[s["id"]] = cboe.historico(s["simbolo"])
        except Exception:
            continue  # série isolada: bloco fica com o último bom
    return obs


def _coletar_yahoo(hoje):
    obs = {}
    for s in FONTES.SERIES:
        if s["fonte"] != "yahoo":
            continue
        try:
            obs[s["id"]] = yahoo.historico_diario(
                s["simbolo"], desde=s.get("desde", dt.date(1990, 1, 1)),
                ate=hoje + dt.timedelta(days=1))
        except Exception:
            continue  # série isolada: bloco fica com o último bom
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
    """Isolamento por série: uma série que falha não derruba a fonte.

    Com ~120 séries FRED, uma falha isolada (429/timeout) não pode
    apagar o bloco macro inteiro — as demais séries entram e a série
    que falhou fica com o último valor bom do banco (selo sinaliza).
    """
    obs = {}
    rotas = {}
    falhas = []
    for s in FONTES.SERIES:
        if s["fonte"] != "fred":
            continue
        try:
            serie, rota = fred.historico(
                s["simbolo"], desde=s.get("desde", dt.date(1986, 1, 1)))
        except Exception as e:
            falhas.append(f"{s['simbolo']}: {_erro_legivel(e)}")
            continue
        obs[s["id"]] = serie
        rotas[s["chave"]] = rota
    if not obs:
        raise RuntimeError("FRED: nenhuma série coletada "
                           f"({len(falhas)} falhas)")
    extra = {"rotas": rotas}
    if falhas:
        extra["series_falhadas"] = falhas
    return obs, extra


def _coletar_shiller(engine):
    """Coleta o registro Shiller com diagnóstico e trava anti-rebaixamento.

    Se o arquivo obtido tiver lucro mais velho que o já gravado no
    banco (ex.: a reserva de Yale depois de um arquivo bom), a coleta
    é rejeitada: o banco nunca rebaixa o registro.
    """
    registro, tentativas = shiller.registro_com_diagnostico()
    mes_novo = shiller.mes_lucro_mais_fresco(registro)
    mes_gravado = db_painel.max_data_serie(engine, "painel_shiller_lucro")
    if mes_gravado and mes_novo and mes_novo < mes_gravado:
        tentativas.append({
            "fonte": "trava anti-rebaixamento", "resultado": "descartado",
            "detalhe": (f"lucro obtido {mes_novo.year:04d}-{mes_novo.month:02d} "
                        f"é mais velho que o gravado "
                        f"{mes_gravado.year:04d}-{mes_gravado.month:02d}")})
        raise shiller.ErroShiller(
            "registro obtido mais velho que o gravado — descartado",
            tentativas)
    obs = {}
    for s in FONTES.SERIES_SHILLER:
        col = s["coluna"]
        obs[s["id"]] = [(r[0], r[col]) for r in registro if r[col] is not None]
    return obs, {"tentativas": tentativas}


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
    ("painel_cboe", "CBOE", lambda hoje, engine: (_coletar_cboe(), {})),
    ("painel_yahoo", "Yahoo", lambda hoje, engine: (_coletar_yahoo(hoje), {})),
    ("painel_fred", "FRED", lambda hoje, engine: _coletar_fred()),
    ("painel_shiller", "Shiller", lambda hoje, engine: _coletar_shiller(engine)),
]


def _ticker_yahoo(ticker):
    return ticker.replace(".", "-")


def _coletar_constituintes(engine, hoje, limite):
    """Listas S&P/NDX + lote Yahoo dos constituintes (ajustado e cru)."""
    lista_sp = CONST.lista_sp()
    lista_ndx = CONST.lista_ndx()
    db_painel.gravar_coleta_bruta(
        engine, "constituintes", hoje,
        {"lista_sp": lista_sp, "lista_ndx": lista_ndx}, None)
    tickers_sp = [c["ticker"] for c in lista_sp]
    tickers_ndx = [c["ticker"] for c in lista_ndx]
    db_painel.garantir_fontes_e_series(
        engine, FONTES.series_constituintes(sorted(set(tickers_sp + tickers_ndx))))
    simbolos = {}
    for t in tickers_sp:
        simbolos[_ticker_yahoo(t)] = dt.date(2023, 1, 1)
    for t in tickers_ndx:
        simbolos[_ticker_yahoo(t)] = dt.date(2015, 1, 1)
    obs = {}
    falhas = []
    splits_todos = {}
    # lote por data inicial (NDX desde 2015 p/ o P/E mensal; S&P 2023)
    for desde in (dt.date(2015, 1, 1), dt.date(2023, 1, 1)):
        grupo = [s for s, d in simbolos.items() if d == desde]
        if not grupo:
            continue
        resultados, falhas_grupo = yahoo.historico_lote(
            grupo, desde=desde, ate=limite + dt.timedelta(days=1))
        falhas += falhas_grupo
        for simbolo, (ajustado, cru, splits) in resultados.items():
            tid = simbolo.upper()
            obs[f"painel_acao_{tid}"] = ajustado
            obs[f"painel_preco_{tid}"] = cru
            if splits:
                splits_todos[simbolo] = [[d.isoformat(), f]
                                         for d, f in splits]
    db_painel.gravar_coleta_bruta(engine, "splits", hoje, splits_todos,
                                  None)
    # Valor de mercado dos constituintes do S&P (pesos do treemap e do
    # peso de tech): a rota EDGAR de ações responde 403 aos runners, e
    # sem peso o treemap saía com áreas iguais prometendo
    # proporcionalidade (defeito de 01/12/2026). Yahoo é fonte já
    # coletada; falha aqui não derruba o lote — a última coleta boa do
    # banco segue valendo, com a data declarada no snapshot.
    caps_info = {}
    try:
        caps = yahoo.valores_de_mercado(
            [_ticker_yahoo(t) for t in tickers_sp])
        caps_por_ticker = {t: caps[_ticker_yahoo(t)] for t in tickers_sp
                           if _ticker_yahoo(t) in caps}
        if caps_por_ticker:
            db_painel.gravar_coleta_bruta(
                engine, "mktcap_yahoo", hoje,
                {"data": hoje.isoformat(), "caps": caps_por_ticker}, None)
        caps_info = {"n_caps": len(caps_por_ticker)}
    except Exception as e:
        caps_info = {"n_caps": 0, "erro_caps": _erro_legivel(e)}
    return obs, {"n_sp": len(lista_sp), "n_ndx": len(lista_ndx),
                 "falhas_yahoo": len(falhas), **caps_info}


def _edgar_empresa(engine, cik, com_lucro, agora):
    """Documento EDGAR da empresa (cache de 7 dias em coleta_bruta)."""
    fonte = f"edgar_{cik}"
    cache = db_painel.ultima_coleta_bruta(engine, fonte)
    if cache and cache.get("coletado_em"):
        coletado = cache["coletado_em"]
        if coletado.tzinfo is None:  # banco guarda UTC sem fuso
            coletado = coletado.replace(tzinfo=dt.timezone.utc)
        idade = (agora - coletado).days
        if idade < 7 and (cache["payload"].get("trimestres") or not com_lucro):
            return cache["payload"]
    documento = {"cik": cik, "trimestres": [], "acoes": []}
    if com_lucro:
        documento["trimestres"] = [
            [d.isoformat(), v, filed.isoformat()]
            for d, v, filed in CONST.trimestres_completos(cik, agora.date())]
    fatos = CONST._fatos(cik, "dei", "EntityCommonStockSharesOutstanding")
    acoes = []
    for f in fatos:
        fim = CONST._data(f.get("end"))
        if fim and f.get("val"):
            acoes.append([fim.isoformat(), float(f["val"])])
    documento["acoes"] = sorted(acoes)
    db_painel.gravar_coleta_bruta(engine, fonte, agora.date(), documento,
                                  None)
    return documento


def _agregar_ndx(engine, series, agora, limite):
    """Agregados mensais do NDX (lucro TTM e valor de mercado)."""
    doc = db_painel.ultima_coleta_bruta(engine, "constituintes")
    if not doc:
        return {}, {}
    lista_sp = doc["payload"].get("lista_sp") or []
    lista_ndx = doc["payload"].get("lista_ndx") or []
    ciks = CONST.mapa_cik()
    splits_doc = db_painel.ultima_coleta_bruta(engine, "splits")
    splits_todos = splits_doc["payload"] if splits_doc else {}

    def splits_de(ticker):
        return [(dt.date.fromisoformat(d), f)
                for d, f in splits_todos.get(_ticker_yahoo(ticker), [])]

    trimestres = {}
    acoes_cik = {}
    acoes_ticker = {}
    falhas = 0
    primeiro_erro = None
    # Caixa de tempo: a SEC limita por IP e o egress dos runners é
    # compartilhado — a varredura processa o que der em ~8 min (NDX
    # primeiro) e o cache de 7 dias acumula a cobertura entre rodadas.
    # O prazo conta do início DESTA coleta (a rodada já gastou minutos
    # nos coletores anteriores).
    prazo = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=8)
    adiados = 0
    for c in lista_ndx:
        if dt.datetime.now(dt.timezone.utc) > prazo:
            adiados += 1
            continue
        cik = ciks.get(c["ticker"].upper())
        c["cik"] = cik
        if not cik or cik in trimestres:
            continue
        try:
            documento = _edgar_empresa(engine, cik, True, agora)
        except Exception as e:
            falhas += 1
            primeiro_erro = primeiro_erro or _erro_legivel(e)
            continue
        trimestres[cik] = [
            (dt.date.fromisoformat(d), v, dt.date.fromisoformat(filed))
            for d, v, filed in documento["trimestres"]]
        acoes_hist = [(dt.date.fromisoformat(d), v)
                      for d, v in documento["acoes"]]
        acoes_cik[cik] = CONST.ajustar_shares_splits(
            acoes_hist, splits_de(c["ticker"]))
    for c in lista_sp:
        if dt.datetime.now(dt.timezone.utc) > prazo:
            adiados += 1
            continue
        cik = ciks.get(c["ticker"].upper()) or (
            int(c["cik"]) if c.get("cik") else None)
        if not cik:
            continue
        try:
            documento = _edgar_empresa(engine, cik, False, agora)
        except Exception as e:
            falhas += 1
            primeiro_erro = primeiro_erro or _erro_legivel(e)
            continue
        acoes_hist = [(dt.date.fromisoformat(d), v)
                      for d, v in documento["acoes"]]
        acoes_ticker[c["ticker"]] = [
            [d.isoformat(), v] for d, v in CONST.ajustar_shares_splits(
                acoes_hist, splits_de(c["ticker"]))]
    precos_crus = {}
    for c in lista_ndx:
        chave = "preco_" + _ticker_yahoo(c["ticker"]).lower()
        precos_crus[c["ticker"]] = series.get(chave, [])
    datas_mensais = []
    ano, mes = 2016, 1
    while dt.date(ano, mes, 1) <= limite:
        proximo = dt.date(ano + (mes // 12), mes % 12 + 1, 1)
        datas_mensais.append(proximo - dt.timedelta(days=1))
        ano, mes = proximo.year, proximo.month
    lucro, mktcap, coberturas = CONST.agregar_ndx(
        lista_ndx, precos_crus, trimestres, acoes_cik, datas_mensais)
    obs = {"painel_ndx_lucro_ttm": lucro, "painel_ndx_mktcap": mktcap}
    extra = {"coberturas": coberturas, "acoes_por_ticker": acoes_ticker,
             "falhas_edgar": falhas + adiados,
             "edgar_primeiro_erro": (primeiro_erro or
                                     (f"{adiados} empresas adiadas "
                                      f"(caixa de tempo da coleta EDGAR)"
                                      if adiados else None)),
             "n_trimestres": len(trimestres), "n_acoes": len(acoes_ticker)}
    return obs, extra


def _coletar_putcall(engine, limite):
    """Put/Call diário + backfill incremental (≤900 pregões/rodada).

    O backfill anda do pregão mais recente para trás: o placar
    precisa do valor de hoje desde a primeira rodada — preencher
    2019→2023 primeiro deixava o placar lendo um valor de 2023 como
    se fosse corrente (visto na estreia da Fase 2, 01/12/2026).
    """
    existentes = db_painel.datas_serie(engine, "painel_putcall")
    faltantes = []
    d = limite
    while d >= putcall.MIN_DATA and len(faltantes) < 900:
        if CAL.eh_pregao(d) and d not in existentes:
            faltantes.append(d)
        d -= dt.timedelta(days=1)
    if not faltantes:
        return {}, {"backfill": "completo"}
    hist = putcall.historico(faltantes)
    return {"painel_putcall": sorted(hist.items())}, {
        "pregões_pedidos": len(faltantes), "obtidos": len(hist)}


def _coletar_documentos(engine, hoje):
    """CFTC, LIQN, ICI e cripto → coleta_bruta (com isolamento)."""
    resultado = {}
    try:
        doc = cftc.coletar(hoje.year)
        referencia = dt.date.fromisoformat(doc["data_mais_recente"])
        db_painel.gravar_coleta_bruta(engine, "cftc", referencia, doc, None)
        resultado["CFTC"] = {"situacao": "ok",
                             "referencia": doc["data_mais_recente"]}
    except Exception as e:
        resultado["CFTC"] = {"situacao": "falhou", "erro": _erro_legivel(e)}
    try:
        doc = liqn.coletar()
        db_painel.gravar_coleta_bruta(engine, "liqn", hoje, doc, None)
        resultado["LIQN"] = {"situacao": "ok",
                             "ferramentas": doc.get("ferramentas_usadas")}
    except Exception as e:
        resultado["LIQN"] = {"situacao": "falhou", "erro": _erro_legivel(e)}
    try:
        doc = ici.coletar()
        db_painel.gravar_coleta_bruta(engine, "ici_auto", hoje, doc, None)
        resultado["ICI"] = {"situacao": "ok"}
    except ici.ErroIci as e:
        resultado["ICI"] = {"situacao": "bloqueado",
                            "tentativas": e.tentativas}
    except Exception as e:
        resultado["ICI"] = {"situacao": "falhou", "erro": _erro_legivel(e)}
    try:
        doc = cripto.coletar()
        db_painel.gravar_coleta_bruta(engine, "cripto", hoje, doc, None)
        resultado["Cripto"] = {"situacao": "ok"}
    except Exception as e:
        resultado["Cripto"] = {"situacao": "falhou", "erro": _erro_legivel(e)}
    return resultado


def _documentos_para_snapshot(engine, extra_ndx):
    def payload_de(fonte):
        doc = db_painel.ultima_coleta_bruta(engine, fonte)
        return doc["payload"] if doc else None

    def coletado_de(fonte):
        doc = db_painel.ultima_coleta_bruta(engine, fonte)
        return doc["coletado_em"] if doc else None

    listas = payload_de("constituintes") or {}
    mktcap = payload_de("mktcap_yahoo") or {}
    return {
        "cftc": payload_de("cftc"),
        "liqn": payload_de("liqn"),
        "liqn_coletado_em": coletado_de("liqn"),
        "ici_auto": payload_de("ici_auto"),
        "ici_manual": payload_de("ici_manual"),
        "lista_sp": listas.get("lista_sp") or [],
        "lista_ndx": listas.get("lista_ndx") or [],
        "acoes_por_ticker": extra_ndx.get("acoes_por_ticker") or {},
        "mktcap_por_ticker": mktcap.get("caps") or {},
        "mktcap_data": mktcap.get("data"),
        "edgar_coberturas": extra_ndx.get("coberturas") or [],
        "edgar_falhas": extra_ndx.get("falhas_edgar") or 0,
        "edgar_primeiro_erro": extra_ndx.get("edgar_primeiro_erro"),
        "cripto": payload_de("cripto"),
    }


def _filtrar_fechamentos(obs, limite, hoje):
    """Descarta barra parcial/futura: fechamentos só até `limite`.

    O strip ZQ é intradiário por natureza (FedWatch datado) e fica
    até hoje; todo o resto para no último pregão encerrado.
    """
    return {
        k: [(d, v) for d, v in vs
            if d <= (hoje if k.startswith("painel_zq_") else limite)]
        for k, vs in obs.items()}


def rodada(engine, banco="temporario", exportar_para=None, agora=None):
    """Executa uma rodada completa. Devolve o relatório da rodada (dict)."""
    agora = agora or dt.datetime.now(dt.timezone.utc)
    hoje = agora.date()
    # Barra parcial não entra: séries de fechamento só até o último
    # pregão encerrado. O strip ZQ (FedWatch) é intradiário por
    # natureza e segue datado até hoje (correção de 01/12/2026).
    from .domain import calendario as CAL
    limite = CAL.ultimo_pregao_encerrado(agora)
    db.preparar(engine)
    db_painel.garantir_fontes_e_series(engine, _series_zq_extra(hoje))
    rodada_id = db_painel.abrir_rodada(engine, banco)
    relatorio = {"rodada_id": rodada_id, "fontes": {}, "falhas": [],
                 "limite_fechamento": limite.isoformat()}
    diagnostico_shiller = []
    try:
        for fonte_id, nome, coletar in COLETORES:
            iniciada = db.agora()
            try:
                obs, extra = coletar(hoje, engine)
                obs = _filtrar_fechamentos(obs, limite, hoje)
                lidos = sum(len(vs) for vs in obs.values())
                novos = db_painel.gravar_observacoes(
                    engine, obs, rodada_id, db.agora())
                db_painel.registrar_coleta(
                    engine, rodada_id, fonte_id, iniciada, "ok", lidos, novos)
                relatorio["fontes"][nome] = {
                    "situacao": "ok", "lidos": lidos, "novos": novos, **extra}
                if nome == "Shiller":
                    diagnostico_shiller = extra.get("tentativas", [])
            except Exception as e:
                erro = _erro_legivel(e)
                db_painel.registrar_coleta(
                    engine, rodada_id, fonte_id, iniciada, "falhou", 0, 0, erro)
                relatorio["fontes"][nome] = {"situacao": "falhou", "erro": erro}
                relatorio["falhas"].append(nome)
                if nome == "Shiller":
                    diagnostico_shiller = getattr(e, "tentativas", [])
        # --- Fase 2: constituintes, Put/Call, documentos, EDGAR/NDX ---
        def _rodar_fase2(nome, fonte_id, funcao):
            iniciada = db.agora()
            try:
                obs, extra = funcao()
                obs = _filtrar_fechamentos(obs, limite, hoje)
                lidos = sum(len(vs) for vs in obs.values())
                novos = db_painel.gravar_observacoes(
                    engine, obs, rodada_id, db.agora())
                db_painel.registrar_coleta(
                    engine, rodada_id, fonte_id, iniciada, "ok", lidos, novos)
                relatorio["fontes"][nome] = {
                    "situacao": "ok", "lidos": lidos, "novos": novos, **extra}
                return extra
            except Exception as e:
                erro = _erro_legivel(e)
                db_painel.registrar_coleta(
                    engine, rodada_id, fonte_id, iniciada, "falhou", 0, 0, erro)
                relatorio["fontes"][nome] = {"situacao": "falhou", "erro": erro}
                relatorio["falhas"].append(nome)
                return {}

        _rodar_fase2("Constituintes", "painel_yahoo",
                     lambda: _coletar_constituintes(engine, hoje, limite))
        _rodar_fase2("Put/Call", "painel_cboe",
                     lambda: _coletar_putcall(engine, limite))
        documentos_resultado = _coletar_documentos(engine, hoje)
        for nome_doc, fonte_doc in (("CFTC", "painel_cftc"),
                                    ("LIQN", "painel_liqn"),
                                    ("ICI", "painel_ici"),
                                    ("Cripto", "painel_cripto")):
            r = documentos_resultado.get(nome_doc, {})
            relatorio["fontes"][nome_doc] = r
            if r.get("situacao") == "falhou":
                relatorio["falhas"].append(nome_doc)
            db_painel.registrar_coleta(
                engine, rodada_id, fonte_doc, db.agora(),
                "ok" if r.get("situacao") == "ok" else "falhou",
                1 if r.get("situacao") == "ok" else 0, 0,
                r.get("erro") or ("bloqueado (403)" if r.get("situacao") == "bloqueado" else None))
        series, strip = db_painel.carregar_series(engine)
        extra_ndx = _rodar_fase2(
            "EDGAR/NDX", "painel_edgar",
            lambda: _agregar_ndx(engine, series, agora, limite))
        series, strip = db_painel.carregar_series(engine)
        documentos = _documentos_para_snapshot(engine, extra_ndx)
        anterior = db_painel.ultimo_snapshot(engine)
        payload = SNAP.montar_snapshot(
            series, strip, agora, sondas=sondas.todas(),
            anterior=anterior, diagnostico_shiller=diagnostico_shiller,
            documentos=documentos)
        ref = dt.date.fromisoformat(payload["meta"]["refDate"])
        db_painel.gravar_snapshot(engine, ref, payload, rodada_id)
        relatorio["refDate"] = payload["meta"]["refDate"]
        relatorio["frescor_resumo"] = payload["frescor_resumo"]
        relatorio["avisos"] = payload.get("avisos", [])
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


def _traceback_publico(e):
    """Traceback resumido e sem segredos, para anotação pública do run."""
    import traceback

    texto = "".join(traceback.format_exception(type(e), e, e.__traceback__))
    for nome in ("FRED_API_KEY", "LIQN_API_KEY", "SUPABASE_SENHA",
                 "DATABASE_URL"):
        valor = os.environ.get(nome)
        if valor:
            texto = texto.replace(valor, "***")
    return texto[-4000:]


def main():
    banco = os.environ.get("PAINEL_BANCO", "temporario")
    url = config.endereco_do_banco() if banco == "permanente" else None
    engine = db.conectar(url)
    destino = os.environ.get("PAINEL_EXPORT", "web/public/dados/painel.json")
    try:
        relatorio = rodada(engine, banco=banco, exportar_para=destino)
    except Exception as e:
        # Diagnóstico público: a falha de produção de 01/12/2026 ficou
        # sem log visível sem login. O traceback (sem segredos) vai
        # para o stderr, para a anotação do run e para rodada-erro.txt
        # ao lado do painel.json (o passo de conferência o publica).
        texto = _traceback_publico(e)
        print("=== Rodada do painel FALHOU ===", file=sys.stderr)
        print(texto, file=sys.stderr)
        primeira = texto.strip().splitlines()[-1] if texto.strip() else "?"
        print(f"::error title=Rodada do painel falhou::{primeira}")
        try:
            pasta = os.path.dirname(destino) or "."
            os.makedirs(pasta, exist_ok=True)
            with open(os.path.join(pasta, "rodada-erro.txt"), "w",
                      encoding="utf-8") as f:
                f.write(texto)
        except OSError:
            pass
        resumo = os.environ.get("GITHUB_STEP_SUMMARY")
        if resumo:
            try:
                with open(resumo, "a", encoding="utf-8") as f:
                    f.write("## Rodada do painel falhou\n\n```\n"
                            + texto + "\n```\n")
            except OSError:
                pass
        return 1
    print("=== Conferência da rodada do painel ===")
    print(f"rodada {relatorio['rodada_id']} · refDate {relatorio['refDate']} "
          f"· situação {relatorio['situacao']}")
    for nome, r in relatorio["fontes"].items():
        if r["situacao"] == "ok":
            print(f"  {nome}: {r.get('lidos', 0)} lidos, "
                  f"{r.get('novos', 0)} novos")
        elif r["situacao"] == "bloqueado":
            print(f"  {nome}: BLOQUEADO (fonte responde 403; selo "
                  f"vermelho, entrada manual assistida)")
        else:
            print(f"  {nome}: FALHOU — {r.get('erro', '?')}")
    print(f"  frescor: {relatorio['frescor_resumo']}")
    for aviso in relatorio.get("avisos", []):
        print(f"  aviso: {aviso}")
    print(f"  exportado: {destino}")
    return 0 if relatorio["situacao"] != "falhou" else 1


if __name__ == "__main__":
    sys.exit(main())
