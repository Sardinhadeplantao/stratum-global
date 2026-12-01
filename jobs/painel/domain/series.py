# -*- coding: utf-8 -*-
"""Helpers de séries temporais — regras puras, sem I/O.

Uma série é uma lista de (data, valor) ordenada por data, sem duplicatas.
Todas as funções aqui são determinísticas e testáveis com fixtures.
"""
import datetime as dt
import math

# Mínimo de observações para um percentil ser exibido (mesma régua do painel
# atual: abaixo disso o percentil não tem significado estatístico).
MIN_OBS_PERCENTIL = 252


def ordenar(serie):
    """Ordena por data e remove duplicatas (última ocorrência vence)."""
    por_data = {}
    for data, valor in serie:
        if valor is None:
            continue
        por_data[data] = float(valor)
    return sorted(por_data.items())


def ate(serie, data_limite):
    """Sub-série com observações até data_limite (inclusive)."""
    return [(d, v) for d, v in serie if d <= data_limite]


def ultimo(serie):
    """(data, valor) da observação mais recente, ou None."""
    return serie[-1] if serie else None


def valor_em(serie, data):
    """Valor na data exata, ou None."""
    for d, v in serie:
        if d == data:
            return v
    return None


def percentil_expansivo(valores, atual=None):
    """Percentil do valor atual contra a própria história (expansivo).

    Definição conferida contra a produção (01/12/2026):
    100 × (# observações ≤ atual) / N, incluindo o atual no denominador.
    Devolve None com menos de MIN_OBS_PERCENTIL observações.
    """
    if not valores:
        return None
    if atual is None:
        atual = valores[-1]
    n = len(valores)
    if n < MIN_OBS_PERCENTIL:
        return None
    abaixo_ou_igual = sum(1 for v in valores if v <= atual)
    return 100.0 * abaixo_ou_igual / n


def percentil_serie(serie, data_ref=None):
    """Percentil expansivo do último valor até data_ref (ou da série toda)."""
    s = ate(serie, data_ref) if data_ref else serie
    if not s:
        return None
    return percentil_expansivo([v for _, v in s])


def mediana(valores):
    if not valores:
        return None
    ordenados = sorted(valores)
    n = len(ordenados)
    meio = n // 2
    if n % 2 == 1:
        return ordenados[meio]
    return (ordenados[meio - 1] + ordenados[meio]) / 2.0


def quantil(valores, q):
    """Quantil com interpolação linear (método 'linear', tipo 7).

    Usado nas bandas de valuation (p25/mediana/p75 do P/E mensal).
    """
    if not valores:
        return None
    ordenados = sorted(valores)
    if len(ordenados) == 1:
        return ordenados[0]
    pos = q * (len(ordenados) - 1)
    baixo = int(math.floor(pos))
    alto = int(math.ceil(pos))
    if baixo == alto:
        return ordenados[baixo]
    fracao = pos - baixo
    return ordenados[baixo] * (1 - fracao) + ordenados[alto] * fracao


def variacao_pct(serie, passos):
    """Variação percentual do último valor contra o de `passos` observações atrás."""
    if len(serie) <= passos:
        return None
    atual = serie[-1][1]
    anterior = serie[-1 - passos][1]
    if anterior == 0:
        return None
    return (atual / anterior - 1.0) * 100.0


def variacao_abs(serie, passos):
    """Variação absoluta do último valor contra `passos` observações atrás."""
    if len(serie) <= passos:
        return None
    return serie[-1][1] - serie[-1 - passos][1]


def media_movel(serie, janela):
    """Média dos últimos `janela` valores (inclui o último)."""
    if len(serie) < janela:
        return None
    return sum(v for _, v in serie[-janela:]) / janela


def log_retornos(serie):
    """Log-retornos diários: lista de (data, retorno) a partir da 2ª observação."""
    saida = []
    for (d0, v0), (d1, v1) in zip(serie, serie[1:]):
        if v0 > 0 and v1 > 0:
            saida.append((d1, math.log(v1 / v0)))
    return saida


def desvio_amostral(valores):
    """Desvio-padrão amostral (n−1)."""
    n = len(valores)
    if n < 2:
        return None
    m = sum(valores) / n
    return math.sqrt(sum((v - m) ** 2 for v in valores) / (n - 1))


def desvio_populacional(valores):
    n = len(valores)
    if n < 1:
        return None
    m = sum(valores) / n
    return math.sqrt(sum((v - m) ** 2 for v in valores) / n)


def vol_realizada(serie, janela=21, amostral=True):
    """Volatilidade realizada anualizada (%) dos log-retornos, janela em sessões.

    Devolve série de (data, vol) — cada ponto usa os `janela` retornos que
    terminam naquela data. O VRP usa desvio amostral × √252 (método
    declarado da produção); FX e crédito usam desvio populacional
    (conferido número a número em 01/12/2026).
    """
    rets = log_retornos(serie)
    desvio = desvio_amostral if amostral else desvio_populacional
    saida = []
    for i in range(janela - 1, len(rets)):
        trecho = [r for _, r in rets[i - janela + 1:i + 1]]
        dp = desvio(trecho)
        if dp is not None:
            saida.append((rets[i][0], dp * math.sqrt(252) * 100.0))
    return saida


def vol_realizada_diferencas(serie, janela=21, amostral=False):
    """Vol realizada das variações absolutas (ex.: spread), anualizada.

    Desvio das diferenças diárias × √252, na unidade da série
    (para OAS em pp, multiplique por 100 para bp). Crédito usa desvio
    populacional (conferido com a produção).
    """
    difs = [(serie[i][0], serie[i][1] - serie[i - 1][1])
            for i in range(1, len(serie))]
    desvio = desvio_amostral if amostral else desvio_populacional
    saida = []
    for i in range(janela - 1, len(difs)):
        trecho = [v for _, v in difs[i - janela + 1:i + 1]]
        dp = desvio(trecho)
        if dp is not None:
            saida.append((difs[i][0], dp * math.sqrt(252)))
    return saida


def datas_comuns(series):
    """Interseção das datas de várias séries (grade comum dos termômetros)."""
    if not series:
        return []
    comum = set(d for d, _ in series[0])
    for s in series[1:]:
        comum &= set(d for d, _ in s)
    return sorted(comum)


def na_grade(serie, grade):
    """Valores da série restritos às datas da grade (na ordem da grade)."""
    mapa = dict(serie)
    return [mapa[d] for d in grade if d in mapa]


def razao(serie_a, serie_b):
    """Razão A/B nas datas comuns."""
    mapa_b = dict(serie_b)
    return [(d, v / mapa_b[d]) for d, v in serie_a if d in mapa_b and mapa_b[d] != 0]


def diferenca(serie_a, serie_b):
    """Diferença A−B nas datas comuns."""
    mapa_b = dict(serie_b)
    return [(d, v - mapa_b[d]) for d, v in serie_a if d in mapa_b]


def pico(serie):
    """(data, valor) do máximo da série."""
    if not serie:
        return None
    return max(serie, key=lambda x: x[1])


def arred(valor, casas):
    """Arredonda preservando None."""
    return None if valor is None else round(float(valor), casas)


def fmt_pt(valor, casas=2):
    """Formata número em pt-BR (vírgula decimal) para textos de leitura."""
    if valor is None:
        return "n/d"
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")
