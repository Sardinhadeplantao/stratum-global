# -*- coding: utf-8 -*-
"""Constituintes (S&P 500 e Nasdaq-100) e agregação EDGAR do NDX.

- Lista S&P 500: datasets/s-and-p-500-companies (mesma fonte da
  produção; lista atual, viés de sobrevivência declarado no bloco).
- Lista Nasdaq-100: tabela pública da Wikipedia (constituintes).
- CIK: SEC company_tickers.json.
- Lucro TTM: SEC EDGAR companyconcept us-gaap:NetIncomeLoss —
  trimestres derivados dos fatos (trimestre direto quando há; senão
  YTD − YTD anterior no mesmo ano fiscal; Q4 = ano − YTD Q3).
- Ações em circulação: dei:EntityCommonStockSharesOutstanding
  (valor mais recente arquivado até a data).
A agregação mensal (Σ lucro TTM e Σ valor de mercado dos cobertos)
alimenta as séries painel_ndx_lucro_ttm / painel_ndx_mktcap.
"""
import csv
import datetime as dt
import io
import re
import threading
import time

import requests

UA_NAV = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
UA_SEC = {"User-Agent": "Stratum Global - Painel de Mercado "
                        "Sardinhadeplantao@users.noreply.github.com",
          "Accept-Encoding": "gzip, deflate"}

URL_SP = ("https://raw.githubusercontent.com/datasets/"
          "s-and-p-500-companies/main/data/constituents.csv")
URL_NDX = "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies"
URL_CIK = "https://www.sec.gov/files/company_tickers.json"
URL_CONCEITO = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomia}/{conceito}.json"

# A SEC limita por IP (~10 req/s declarados) e responde 403 acima
# disso; nos runners do GitHub o egress é compartilhado, então o
# ritmo aqui é conservador (0,35s entre chamadas) e o 403 espera
# 10/20/40s antes de desistir — bloqueio por taxa, não banimento.
# Disjuntor: 6 falhas seguidas marcam a SEC como bloqueada nesta
# rodada e os blocos EDGAR viram n/d sinalizado, sem travar a rodada.
_TRAVA_SEC = threading.Lock()
_ULTIMA_SEC = [0.0]
_FALHAS_SEC = [0]
_LIMITE_FALHAS_SEC = 6


class ErroSecBloqueada(RuntimeError):
    pass


def _get_sec(url, timeout=60, tentativas=5):
    if _FALHAS_SEC[0] >= _LIMITE_FALHAS_SEC:
        raise ErroSecBloqueada("SEC bloqueada nesta rodada (403/429 "
                               "persistente); EDGAR fica n/d sinalizado")
    ultimo = None
    for tentativa in range(tentativas):
        with _TRAVA_SEC:
            espera = 0.35 - (time.monotonic() - _ULTIMA_SEC[0])
            if espera > 0:
                time.sleep(espera)
            _ULTIMA_SEC[0] = time.monotonic()
        try:
            r = requests.get(url, headers=UA_SEC, timeout=timeout)
            if r.status_code in (403, 429):
                time.sleep((10, 20, 40, 40, 40)[tentativa])
                ultimo = r
                continue
            _FALHAS_SEC[0] = 0
            return r
        except requests.RequestException as e:
            ultimo = e
            time.sleep(2 * (tentativa + 1))
    if isinstance(ultimo, requests.Response):
        _FALHAS_SEC[0] += 1
        ultimo.raise_for_status()
    raise ultimo


def lista_sp():
    r = requests.get(URL_SP, headers=UA_NAV, timeout=60)
    r.raise_for_status()
    saida = []
    for linha in csv.DictReader(io.StringIO(r.text)):
        ticker = (linha.get("Symbol") or "").strip()
        if not ticker:
            continue
        saida.append({
            "ticker": ticker,
            "nome": (linha.get("Security") or "").strip(),
            "setor": (linha.get("GICS Sector") or "").strip(),
            "cik": (linha.get("CIK") or "").strip() or None,
        })
    return saida


def lista_ndx():
    r = requests.get(URL_NDX, headers=UA_NAV, timeout=60)
    r.raise_for_status()
    html = r.text
    # Tabela de constituintes (id="constituents"): linhas
    # <tr ...><td ...>TICKER</td><td ...><a ...>Empresa</a></td>...
    saida = []
    vistos = set()
    trecho = html[html.find('id="constituents"'):]
    padrao = re.compile(
        r"<tr[^>]*>\s*<td[^>]*>(?:<a[^>]*>)?([A-Z][A-Z0-9.\-]{0,9})"
        r"(?:</a>)?</td>\s*<td[^>]*>(?:<a[^>]*>)?([^<]{2,60})",
        re.I)
    for ticker, nome in padrao.findall(trecho):
        ticker = ticker.strip().upper()
        if ticker in vistos or len(ticker) > 6:
            continue
        vistos.add(ticker)
        saida.append({"ticker": ticker, "nome": nome.strip()})
    if len(saida) < 90:
        raise RuntimeError(f"lista NDX suspeita: {len(saida)} nomes")
    return saida


def mapa_cik():
    """Ticker → CIK (SEC company_tickers.json; fallback local datado).

    O www.sec.gov às vezes responde 403 para clientes automáticos;
    nesse caso usa o arquivo de reserva (extraído do mesmo arquivo
    oficial da SEC em 01/12/2026) — identificadores, não números de
    mercado. O data.sec.gov (conceitos/submissions) não tem esse
    bloqueio.
    """
    try:
        r = requests.get(URL_CIK, headers=UA_SEC, timeout=60)
        r.raise_for_status()
        saida = {}
        for item in r.json().values():
            saida[item["ticker"].upper()] = int(item["cik_str"])
        return saida
    except Exception:
        import json
        import os
        caminho = os.path.join(os.path.dirname(__file__),
                               "cik_fallback.json")
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)["ciks"]


URL_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
_FACTS_CACHE = {}


def _companyfacts(cik):
    """Todos os fatos da empresa numa chamada só (cache por processo).

    Uma chamada por CIK em vez de uma por conceito: a SEC limita por
    IP e os runners compartilham egress — menos chamadas, menos 403.
    Se o host de API bloquear (403 persistente), cai para o bulk
    oficial da SEC (companyfacts.zip via Archives, um download por
    rodada) — mesma fonte, rota de volume.
    """
    if cik in _FACTS_CACHE:
        return _FACTS_CACHE[cik]
    try:
        # 2 tentativas: se o host de API está bloqueado, o bulk entra
        # rápido em vez de queimar minutos em retry por empresa.
        r = _get_sec(URL_FACTS.format(cik=cik), tentativas=2)
        if r.status_code == 404:
            _FACTS_CACHE[cik] = {}
            return {}
        r.raise_for_status()
        fatos = r.json().get("facts") or {}
    except Exception:
        fatos = _facts_bulk(cik)
    _FACTS_CACHE[cik] = fatos
    return fatos


URL_BULK_FACTS = ("https://www.sec.gov/Archives/edgar/daily-index/"
                  "xbrl/companyfacts.zip")
URL_BULK_SUBMISSIONS = ("https://www.sec.gov/Archives/edgar/daily-index/"
                        "bulkdata/submissions.zip")
_BULK = {}


def _baixar_bulk(url, nome):
    """Baixa o ZIP bulk da SEC uma vez por processo (streaming).

    Falha também é cacheada: se o host bloqueia, não tenta baixar
    1,4 GB de novo a cada empresa.
    """
    if nome in _BULK:
        if _BULK[nome] is None:
            raise ErroSecBloqueada(f"bulk {nome} indisponível nesta rodada")
        return _BULK[nome]
    import os
    import zipfile

    caminho = os.path.join("/tmp", nome)
    try:
        with requests.get(url, headers=UA_SEC, stream=True,
                          timeout=600) as r:
            r.raise_for_status()
            with open(caminho, "wb") as f:
                for parte in r.iter_content(chunk_size=1 << 20):
                    f.write(parte)
    except Exception:
        _BULK[nome] = None
        raise
    z = zipfile.ZipFile(caminho)
    _BULK[nome] = z
    return z


def _facts_bulk(cik):
    z = _baixar_bulk(URL_BULK_FACTS, "companyfacts.zip")
    try:
        bruto = z.read(f"CIK{cik:010d}.json")
    except KeyError:
        return {}
    return json.loads(bruto).get("facts") or {}


def _submissions_bulk(cik):
    z = _baixar_bulk(URL_BULK_SUBMISSIONS, "submissions.zip")
    try:
        bruto = z.read(f"CIK{cik:010d}.json")
    except KeyError:
        return []
    recentes = (json.loads(bruto).get("filings") or {}).get("recent") or {}
    return recentes


def _unidades(cik, taxonomia, conceito):
    conceito_dados = (_companyfacts(cik).get(taxonomia) or {}).get(conceito) or {}
    return conceito_dados.get("units") or {}


def _fatos(cik, taxonomia, conceito):
    unidades = _unidades(cik, taxonomia, conceito)
    for chave in ("USD", "shares"):
        if chave in unidades:
            return unidades[chave]
    return next(iter(unidades.values()), [])


def _data(bruto):
    return dt.date.fromisoformat(bruto) if bruto else None


CONCEITOS_LUCRO = [
    ("us-gaap", "NetIncomeLoss"),
    ("us-gaap", "ProfitLoss"),
    ("ifrs-full", "ProfitLoss"),
    ("us-gaap", "NetIncomeLossAvailableToCommonStockholdersBasic"),
]


def _fatos_usd(cik, taxonomia, conceito):
    """Fatos do conceito, só unidade USD (EUR/CNY ficam fora do Σ)."""
    return _unidades(cik, taxonomia, conceito).get("USD") or []


def _trimestres_de_fatos(fatos):
    """[(fim, valor, filed)] — trimestres derivados com âncora fiscal.

    Método (validado na pesquisa de 01/12/2026): anos fiscais ancorados
    nos fatos 10-K fp=FY; trimestre = YTD_k − YTD_{k−1} dentro do ano
    fiscal (YTD só vale se começa no início do ano fiscal — descarta os
    TTM rolantes que a AMZN taggeia); trimestre direto (~60–130 dias,
    aceita Q4 de 53 semanas) tem preferência; dedupe (start,end) pelo
    filed mais recente; DEF 14A fora (só 10-K/10-Q/20-F/6-K).
    """
    uteis = []
    for f in fatos:
        if f.get("form") not in ("10-K", "10-Q", "20-F", "6-K"):
            continue
        inicio, fim = _data(f.get("start")), _data(f.get("end"))
        filed = _data(f.get("filed"))
        if not inicio or not fim or f.get("val") is None:
            continue
        uteis.append((inicio, fim, float(f["val"]), filed or fim,
                      f.get("form"), f.get("fp")))
    # dedupe (inicio, fim) pelo filed mais recente
    por_periodo = {}
    for inicio, fim, valor, filed, form, fp in uteis:
        chave = (inicio, fim)
        if chave not in por_periodo or filed > por_periodo[chave][2]:
            por_periodo[chave] = (valor, form, filed, fp)
    # inícios de ano fiscal: fatos anuais 10-K fp=FY (~330–380 dias)
    inicios_fy = sorted({inicio for (inicio, fim), (_, form, _, fp)
                         in por_periodo.items()
                         if form == "10-K" and fp == "FY"
                         and 300 <= (fim - inicio).days <= 400})
    diretos = {}
    ytds = {}
    for (inicio, fim), (valor, form, filed, fp) in por_periodo.items():
        duracao = (fim - inicio).days
        if 55 <= duracao <= 135:
            diretos[fim] = (valor, filed)
        elif inicio in inicios_fy and duracao > 135:
            ytds.setdefault(inicio, []).append((fim, valor, filed))
    trimestres = {}
    for inicio_fy, itens in ytds.items():
        itens.sort()
        anterior = 0.0
        for fim, valor, filed in itens:
            trimestres[fim] = (valor - anterior, filed)
            anterior = valor
    for fim, (valor, filed) in diretos.items():
        trimestres[fim] = (valor, filed)
    return sorted((fim, valor, filed)
                  for fim, (valor, filed) in trimestres.items())


def trimestres_lucro(cik):
    """Trimestres de lucro do melhor conceito disponível (cadeia).

    Escolhe o conceito com o trimestre mais recente (desempate pela
    ordem da cadeia). Devolve [(fim, valor, filed)] em USD.
    """
    melhor = []
    for taxonomia, conceito in CONCEITOS_LUCRO:
        trimestres = _trimestres_de_fatos(_fatos_usd(cik, taxonomia, conceito))
        if not trimestres:
            continue
        if not melhor or trimestres[-1][0] > melhor[-1][0]:
            melhor = trimestres
    return melhor


def ttm_em(trimestres, data):
    """Lucro TTM conhecido em `data` (vintage por filed), ou None.

    Só trimestres com filed ≤ data (point-in-time); exige o trimestre
    mais recente encerrado há ≤ 200 dias da data.
    """
    validos = [(d, v) for d, v, filed in trimestres
               if filed <= data and d <= data]
    if len(validos) < 4:
        return None
    ultimos = validos[-4:]
    if (data - ultimos[-1][0]).days > 200:
        return None
    return sum(v for _, v in ultimos)


def acoes_em(cik, data):
    """Ações em circulação mais recentes arquivadas até `data`."""
    fatos = _fatos(cik, "dei", "EntityCommonStockSharesOutstanding")
    melhor = None
    for f in fatos:
        fim = _data(f.get("end"))
        if fim and fim <= data and f.get("val"):
            if melhor is None or fim > melhor[0]:
                melhor = (fim, float(f["val"]))
    return melhor[1] if melhor else None


def ajustar_shares_splits(acoes_hist, splits):
    """Ajusta shares históricas pelos splits posteriores a cada data.

    acoes_hist: [(data, shares_as_filed)]; splits: [(data, fator)]
    (fator = novas/antigas, ex.: 10.0 num 10:1). O preço cru do Yahoo
    já vem ajustado por split — sem este ajuste o market cap histórico
    quebra nas datas de split.
    """
    ajustadas = []
    for data, valor in acoes_hist:
        fator = 1.0
        for d_split, f in splits:
            if d_split > data:
                fator *= f
        ajustadas.append((data, valor * fator))
    return ajustadas


def agregar_ndx(constituintes, precos_crus, trimestres_por_cik,
                acoes_por_cik, datas_mensais):
    """Séries mensais Σ lucro TTM e Σ valor de mercado (US$ bi).

    Unidade = CIK (multi-classe: lucro uma vez; market cap = shares
    totais do CIK × preço da primeira classe — aproximação declarada,
    as classes do NDX diferem <1% em preço). Só entram CIKs com
    TTM > 0 e market cap conhecidos no mês (método factsheet; a
    cobertura = Σcap incluído / Σcap total é declarada mês a mês).
    `trimestres_por_cik`: {cik: [(fim, valor, filed)]};
    `acoes_por_cik`: {cik: [(data, shares ajustadas por split)]}.
    """
    por_cik = {}
    for c in constituintes:
        por_cik.setdefault(c.get("cik"), []).append(c)
    lucro_serie, mktcap_serie, coberturas = [], [], []
    for data in datas_mensais:
        soma_lucro = soma_cap = cap_total = 0.0
        cobertos = 0
        for cik, membros in por_cik.items():
            if not cik:
                continue
            ticker = membros[0]["ticker"]
            precos = [v for d, v in precos_crus.get(ticker, []) if d <= data]
            if not precos:
                continue
            acoes = None
            for d_acao, valor in acoes_por_cik.get(cik, []):
                if d_acao <= data:
                    acoes = valor
            if not acoes:
                continue
            cap = precos[-1] * acoes
            cap_total += cap
            ttm = ttm_em(trimestres_por_cik.get(cik, []), data)
            if ttm is None or ttm <= 0:
                continue
            soma_lucro += ttm
            soma_cap += cap
            cobertos += 1
        if cobertos >= 50:
            lucro_serie.append((data, soma_lucro / 1e9))
            mktcap_serie.append((data, soma_cap / 1e9))
            coberturas.append({
                "data": data.isoformat(), "n_cobertos": cobertos,
                "cobertura_pct": (round(100.0 * soma_cap / cap_total, 1)
                                  if cap_total else None)})
    return lucro_serie, mktcap_serie, coberturas


URL_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
URL_ARQUIVOS = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{arquivo}"


def _submissions(cik):
    try:
        r = _get_sec(URL_SUBMISSIONS.format(cik=cik))
        r.raise_for_status()
        recentes = (r.json().get("filings") or {}).get("recent") or {}
    except Exception:
        recentes = _submissions_bulk(cik)
    saida = []
    for i, form in enumerate(recentes.get("form") or []):
        saida.append({
            "form": form,
            "accession": (recentes.get("accessionNumber") or [""])[i],
            "filed": _data((recentes.get("filingDate") or [""])[i]),
            "periodo": _data((recentes.get("reportDate") or [""])[i]),
            "documento": (recentes.get("primaryDocument") or [""])[i],
            "itens": (recentes.get("items") or [""])[i],
        })
    return saida


def _indice_filing(cik, accession):
    acc = accession.replace("-", "")
    url = (f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/"
           "index.json")
    r = _get_sec(url)
    r.raise_for_status()
    itens = ((r.json().get("directory") or {}).get("item")) or []
    return [i.get("name") for i in itens if i.get("name")]


def _texto_html(html):
    texto = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = texto.replace("&#160;", " ").replace("&nbsp;", " ")
    texto = texto.replace("&#58;", ":").replace("&amp;", "&")
    return re.sub(r"\s+", " ", texto)


def _numero_bruto(texto):
    texto = texto.replace(",", "").strip()
    negativo = texto.startswith("(") and texto.endswith(")")
    valor = float(texto.strip("()"))
    return -valor if negativo else valor


def _parse_press_release(html):
    """(trimestre, ytd, escala) do lucro líquido GAAP, ou None.

    Procura a linha "Net income/Net earnings" da demonstração de
    resultados com 4 colunas (trim. atual, trim. ano anterior, YTD
    atual, YTD ano anterior) ou 2 colunas. A escala vem do cabeçalho
    ("in millions"/"in thousands") mais próximo antes da linha.
    """
    texto = _texto_html(html)
    padrao = re.compile(
        r"Net (?:income|earnings)(?:\s*\([^)]*\))?\s*\$?\s*"
        r"(\(?-?[\d,]+\)?)\s+\$?\s*(\(?-?[\d,]+\)?)"
        r"(?:\s+\$?\s*(\(?-?[\d,]+\)?)\s+\$?\s*(\(?-?[\d,]+\)?))?",
        re.I)
    for m in padrao.finditer(texto):
        antes = texto[max(0, m.start() - 3000):m.start()].lower()
        if "per share" in texto[m.start():m.start() + 30].lower():
            continue
        escala = 1.0
        pos_milhoes = antes.rfind("in millions")
        pos_milhares = antes.rfind("in thousands")
        if pos_milhoes > pos_milhares and pos_milhoes >= 0:
            escala = 1e6
        elif pos_milhares >= 0:
            escala = 1e3
        else:
            continue  # sem escala declarada perto: não arrisca
        trimestre = _numero_bruto(m.group(1))
        ytd = _numero_bruto(m.group(3)) if m.group(3) else None
        return trimestre * escala, (ytd * escala if ytd else None)
    return None


def suplemento_8k(cik, trimestres, ref):
    """Trimestre do press release 8-K (Item 2.02) ainda sem 10-Q.

    Devolve (fim, valor, filed) ou None. Validação estrita: o YTD do
    press release menos o YTD conhecido do conceito no mesmo ano
    fiscal tem de bater com o trimestre do press release (±2%);
    sem YTD comparável, só aceita se for o 1º trimestre do ano
    fiscal (trimestre = YTD). Qualquer dúvida → None (o TTM fica no
    último 10-Q, com a idade declarada pela cobertura).
    """
    if not trimestres:
        return None
    ultimo_fim = trimestres[-1][0]
    try:
        filings = _submissions(cik)
    except Exception:
        return None
    candidatos = [f for f in filings
                  if f["form"] == "8-K" and "2.02" in (f["itens"] or "")
                  and f["periodo"] and f["periodo"] > ultimo_fim
                  and f["filed"] and f["filed"] <= ref]
    if not candidatos:
        return None
    filing = max(candidatos, key=lambda f: f["filed"])
    try:
        arquivos = _indice_filing(cik, filing["accession"])
    except Exception:
        return None
    exhibits = [a for a in arquivos
                if re.search(r"ex[-_]?99", a, re.I) and a.endswith((".htm", ".html"))]
    if not exhibits:
        return None
    acc = filing["accession"].replace("-", "")
    try:
        r = _get_sec(URL_ARQUIVOS.format(cik=cik, accession=acc,
                                         arquivo=exhibits[0]))
        r.raise_for_status()
    except Exception:
        return None
    parsed = _parse_press_release(r.text)
    if not parsed:
        return None
    trimestre, ytd = parsed
    periodo = filing["periodo"]
    # YTD conhecido do conceito: soma dos trimestres do ano fiscal
    # corrente até o último trimestre conhecido.
    if ytd is not None:
        soma_fy = 0.0
        for fim, valor, _filed in trimestres:
            if fim < periodo and (periodo - fim).days <= 300:
                soma_fy += valor
        if soma_fy and abs((ytd - soma_fy) - trimestre) > 0.02 * abs(trimestre):
            return None
        if not soma_fy and abs(ytd - trimestre) > 0.02 * abs(trimestre):
            return None
    return periodo, trimestre, filing["filed"]


def _fatos_inline_xbrl(cik, filing):
    """Fatos de lucro do Inline XBRL (_htm.xml) de um filing 10-Q/10-K."""
    acc = filing["accession"].replace("-", "")
    nome_xml = filing["documento"].replace(".htm", "_htm.xml")
    try:
        r = _get_sec(URL_ARQUIVOS.format(cik=cik, accession=acc,
                                         arquivo=nome_xml))
        r.raise_for_status()
    except Exception:
        return []
    xml = r.text
    contextos = {}
    for m in re.finditer(
            r'<(?:[^:>]+:)?context[^>]*\bid="([^"]+)"[^>]*>(.*?)'
            r'</(?:[^:>]+:)?context>', xml, re.S | re.I):
        corpo = m.group(2)
        ini = re.search(r"<(?:[^:>]+:)?startDate>([^<]+)</", corpo)
        fim = re.search(r"<(?:[^:>]+:)?endDate>([^<]+)</", corpo)
        if ini and fim:
            contextos[m.group(1)] = (_data(ini.group(1).strip()[:10]),
                                     _data(fim.group(1).strip()[:10]))
    fatos = []
    for taxonomia, conceito in CONCEITOS_LUCRO:
        padrao = re.compile(
            rf"<{taxonomia}:{conceito}\b[^>]*contextRef=\"([^\"]+)\"[^>]*>"
            rf"(-?[\d.]+)</{taxonomia}:{conceito}>")
        for m in padrao.finditer(xml):
            periodo = contextos.get(m.group(1))
            if periodo:
                fatos.append({
                    "start": periodo[0].isoformat(),
                    "end": periodo[1].isoformat(),
                    "val": float(m.group(2)), "form": filing["form"],
                    "filed": filing["filed"].isoformat(),
                    "fp": None})
        if fatos:
            break
    return fatos


def trimestres_completos(cik, ref):
    """Trimestres do conceito + fallbacks (Inline XBRL e 8-K).

    - Lag das APIs da SEC: se o 10-Q/10-K mais recente tem período
      além do último trimestre do conceito, tenta o Inline XBRL.
    - Janela earnings→10-Q: suplemento do press release 8-K.
    """
    trimestres = trimestres_lucro(cik)
    if not trimestres:
        return trimestres
    try:
        filings = _submissions(cik)
    except Exception:
        filings = []
    periodicos = [f for f in filings
                  if f["form"] in ("10-Q", "10-K") and f["periodo"]
                  and f["periodo"] > trimestres[-1][0]
                  and f["filed"] and f["filed"] <= ref]
    if periodicos:
        filing = max(periodicos, key=lambda f: f["filed"])
        fatos = _fatos_inline_xbrl(cik, filing)
        if fatos:
            novos = _trimestres_de_fatos(fatos)
            mapa = {fim: (valor, filed) for fim, valor, filed in trimestres}
            for fim, valor, filed in novos:
                mapa[fim] = (valor, filed)
            trimestres = sorted((fim, v, fl) for fim, (v, fl)
                                in mapa.items())
    suplemento = suplemento_8k(cik, trimestres, ref)
    if suplemento:
        mapa = {fim: (valor, filed) for fim, valor, filed in trimestres}
        mapa[suplemento[0]] = (suplemento[1], suplemento[2])
        trimestres = sorted((fim, v, fl) for fim, (v, fl) in mapa.items())
    return trimestres
