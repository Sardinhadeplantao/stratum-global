# -*- coding: utf-8 -*-
"""Conector Shiller — registro mensal público (shillerdata.com).

O arquivo atual vive em shillerdata.com (link versionado no HTML da
página, servido por CDN com URL relativa ao protocolo —
`//img1.wsimg.com/.../ie_data.xls`); a cópia antiga de Yale
(econ.yale.edu) parou em 2023 e só entra como última tentativa
registrada — a trava de sanidade do valuation (domain/valuation.py)
impede que um arquivo velho gere número corrente.

Planilha "Data": Date, P, D, E, CPI, ..., CAPE na coluna 12. Devolve
tuplas (data, preço, dividendo, lucro, cpi, cape_oficial) mensais
desde 1871. O CAPE oficial da coluna serve de conferência do cálculo
próprio.

Correção de 01/12/2026: a primeira rodada de produção caiu para Yale
porque o href extraído era relativo ao protocolo e o requests recusava
a URL sem esquema (MissingSchema). A extração agora absolutiza com
urljoin, tolera variações da página e registra cada tentativa.
"""
import datetime as dt
import re
import time
from urllib.parse import urljoin

import requests

UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
PAGINA = "https://shillerdata.com"
URL_RESERVA = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"

# href com aspas simples ou duplas, em qualquer ordem de atributos.
_PADRAO_HREF = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.I)
# URL solta no texto (sem href).
_PADRAO_URL_SOLTA = re.compile(r"""https?://[^\s"'<>]*ie_data\.xlsx?[^\s"'<>]*""", re.I)


class ErroShiller(Exception):
    """Falha total da coleta; carrega o diagnóstico das tentativas."""

    def __init__(self, mensagem, tentativas):
        super().__init__(mensagem)
        self.tentativas = tentativas


def _linhas_para_registro(linhas):
    """Linhas brutas (listas de células) → tuplas do registro.

    A planilha "Data" tem 8 linhas de cabeçalho; a data vem como
    AAAA.MM (ex.: 2026.09). Compartilhado entre .xls e .xlsx.
    """
    saida = []
    for linha in linhas[8:]:
        if not linha:
            continue
        data = linha[0]
        if not isinstance(data, (int, float)) or data < 1871:
            continue
        ano = int(data)
        mes = int(round((data - ano) * 100))
        if mes < 1 or mes > 12:
            continue

        def num(col):
            v = linha[col] if col < len(linha) else None
            return float(v) if isinstance(v, (int, float)) and v != "" else None

        saida.append((dt.date(ano, mes, 1), num(1), num(2), num(3),
                      num(4), num(12)))
    return saida


def parse_xls(conteudo):
    import xlrd
    wb = xlrd.open_workbook(file_contents=conteudo)
    ws = wb.sheet_by_name("Data")
    linhas = [[ws.cell_value(i, j) for j in range(ws.ncols)]
              for i in range(ws.nrows)]
    return _linhas_para_registro(linhas)


def parse_xlsx(conteudo):
    import io

    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(conteudo), read_only=True,
                                data_only=True)
    ws = wb["Data"]
    linhas = [list(linha) for linha in ws.iter_rows(values_only=True)]
    return _linhas_para_registro(linhas)


def parse_arquivo(conteudo, url=""):
    """Despacha pelo formato (assinatura do arquivo manda, não a URL)."""
    if conteudo[:2] == b"PK":  # zip = xlsx
        return parse_xlsx(conteudo)
    return parse_xls(conteudo)


def mes_lucro_mais_fresco(registro):
    """Data (dia 1) do lucro TTM mais fresco do registro, ou None."""
    meses = [r[0] for r in registro if r[3] and r[3] > 0]
    return max(meses) if meses else None


def _validar(registro):
    """O arquivo certo tem 150+ anos de linhas e lucro presente."""
    if len(registro) < 1000:
        raise ValueError(f"registro curto demais ({len(registro)} linhas)")
    if mes_lucro_mais_fresco(registro) is None:
        raise ValueError("registro sem nenhum lucro")
    return registro


def extrair_urls(html, base=PAGINA):
    """URLs candidatas do ie_data na página, absolutas e deduplicadas."""
    candidatas = []
    for m in _PADRAO_HREF.finditer(html):
        href = m.group(1).strip()
        if "ie_data" in href.lower() and ".xls" in href.lower():
            candidatas.append(urljoin(base, href))
    for m in _PADRAO_URL_SOLTA.finditer(html):
        candidatas.append(m.group(0))
    vistas = []
    for url in candidatas:
        if url not in vistas:
            vistas.append(url)
    return vistas


def _erro_curto(e):
    return f"{type(e).__name__}: {str(e)[:160]}"


def _tentar_shillerdata(sessao, tentativas):
    """Uma rodada em shillerdata.com: página → candidatos → download."""
    try:
        r = sessao.get(PAGINA, timeout=60)
        r.raise_for_status()
    except Exception as e:
        tentativas.append({"fonte": "shillerdata.com (página)",
                           "resultado": "falhou", "detalhe": _erro_curto(e)})
        raise
    urls = extrair_urls(r.text, r.url)
    if not urls:
        tentativas.append({"fonte": "shillerdata.com (página)",
                           "resultado": "falhou",
                           "detalhe": "link do ie_data não encontrado no HTML"})
        raise ValueError("link do ie_data não encontrado em shillerdata.com")
    ultimo = None
    for url in urls:
        try:
            resp = sessao.get(url, headers={"Referer": PAGINA}, timeout=120)
            resp.raise_for_status()
            registro = _validar(parse_arquivo(resp.content, url))
            mes = mes_lucro_mais_fresco(registro)
            tentativas.append({
                "fonte": "shillerdata.com (arquivo)",
                "resultado": "ok",
                "detalhe": (f"{len(resp.content)} bytes; lucro mais fresco "
                            f"{mes.year:04d}-{mes.month:02d}")})
            return registro
        except Exception as e:
            ultimo = e
            tentativas.append({"fonte": "shillerdata.com (arquivo)",
                               "resultado": "falhou",
                               "detalhe": _erro_curto(e)})
    raise ultimo


def registro_com_diagnostico():
    """Devolve (registro, tentativas). Falha total → ErroShiller.

    tentativas: lista de {fonte, resultado, detalhe} sem segredos —
    vai para o snapshot (avisos) e para o relatório da rodada.
    """
    tentativas = []
    sessao = requests.Session()
    sessao.headers.update(UA)
    ultimo = None
    for rodada in range(3):
        try:
            return _tentar_shillerdata(sessao, tentativas), tentativas
        except Exception as e:
            ultimo = e
            if rodada < 2:
                time.sleep(3 * (rodada + 1))
    # Última tentativa registrada: a cópia de Yale (parada em 2023).
    # Quem decide se ela pode gerar valuation é a trava de sanidade —
    # com lucro de 2023 ela nunca gera número corrente.
    try:
        r = sessao.get(URL_RESERVA, timeout=60)
        r.raise_for_status()
        registro = _validar(parse_arquivo(r.content, URL_RESERVA))
        mes = mes_lucro_mais_fresco(registro)
        tentativas.append({
            "fonte": "Yale (reserva, parada em 2023)",
            "resultado": "ok",
            "detalhe": (f"{len(r.content)} bytes; lucro mais fresco "
                        f"{mes.year:04d}-{mes.month:02d} — a trava de "
                        f"sanidade decide o uso")})
        return registro, tentativas
    except Exception as e:
        tentativas.append({"fonte": "Yale (reserva, parada em 2023)",
                           "resultado": "falhou", "detalhe": _erro_curto(e)})
    raise ErroShiller(f"Shiller indisponível: {_erro_curto(ultimo)}",
                      tentativas)


def registro():
    """Compatibilidade: só o registro (o robô usa a versão com diagnóstico)."""
    return registro_com_diagnostico()[0]
