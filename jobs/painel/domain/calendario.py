# -*- coding: utf-8 -*-
"""Calendário NYSE e data de referência (refDate) do painel.

Regra do dono (correção de 27/11/2026): a data de referência só avança para
dia de pregão normal. No feriado de Thanksgiving (26/11/2026) o VIX noturno
existe (26,80), mas não é fechamento oficial — o refDate ficou em 25/11.
Meio-pregão (véspera de Natal etc.) conta como pregão.

Feriados NYSE gerados por regra (fixos + móveis) com observância de
sexta/segunda quando o feriado cai no fim de semana, mais a lista explícita
de fechamentos extraordinários conhecidos.
"""
import datetime as dt
from zoneinfo import ZoneInfo

FUSO_NY = ZoneInfo("America/New_York")

# Margem depois do fechamento para a barra do dia contar como fechamento
# (o Yahoo publica a barra parcial durante a sessão; ela só vira
# fechamento depois que a sessão encerra).
MARGEM_FECHAMENTO = dt.timedelta(minutes=5)

# Fechamentos extraordinários (luto nacional, eventos) — lista explícita.
FECHAMENTOS_EXTRA = {
    dt.date(2001, 9, 11), dt.date(2001, 9, 12), dt.date(2001, 9, 13),
    dt.date(2001, 9, 14),  # atentados de 11/09
    dt.date(2007, 1, 2),   # luto por Gerald Ford
    dt.date(2012, 10, 29), dt.date(2012, 10, 30),  # furacão Sandy
    dt.date(2018, 12, 5),  # luto por George H. W. Bush
    dt.date(2025, 1, 9),   # luto por Jimmy Carter
}


def _pascoa(ano):
    """Domingo de Páscoa (algoritmo de Computus gregoriano)."""
    a = ano % 19
    b, c = divmod(ano, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(ano, mes, dia)


def _n_esima_semana(ano, mes, dia_semana, n):
    """n-ésima ocorrência de dia_semana (0=seg) no mês; n=-1 = última."""
    if n > 0:
        primeiro = dt.date(ano, mes, 1)
        delta = (dia_semana - primeiro.weekday()) % 7
        return primeiro + dt.timedelta(days=delta + 7 * (n - 1))
    # última
    if mes == 12:
        ultimo = dt.date(ano, 12, 31)
    else:
        ultimo = dt.date(ano, mes + 1, 1) - dt.timedelta(days=1)
    delta = (ultimo.weekday() - dia_semana) % 7
    return ultimo - dt.timedelta(days=delta)


def _observado(data):
    """Feriado fixo em sábado → observado na sexta; em domingo → na segunda."""
    if data.weekday() == 5:
        return data - dt.timedelta(days=1)
    if data.weekday() == 6:
        return data + dt.timedelta(days=1)
    return data


def feriados_nyse(ano):
    """Conjunto de feriados da NYSE no ano (datas observadas)."""
    feriados = set()
    feriados.add(_observado(dt.date(ano, 1, 1)))                    # Ano Novo
    feriados.add(_n_esima_semana(ano, 1, 0, 3))                     # MLK Day
    feriados.add(_n_esima_semana(ano, 2, 0, 3))                     # Presidents' Day
    feriados.add(_pascoa(ano) - dt.timedelta(days=2))               # Sexta-feira Santa
    feriados.add(_n_esima_semana(ano, 5, 0, -1))                    # Memorial Day
    if ano >= 2022:
        feriados.add(_observado(dt.date(ano, 6, 19)))              # Juneteenth
    feriados.add(_observado(dt.date(ano, 7, 4)))                    # Independence Day
    feriados.add(_n_esima_semana(ano, 9, 0, 1))                     # Labor Day
    feriados.add(_n_esima_semana(ano, 11, 3, 4))                    # Thanksgiving
    feriados.add(_observado(dt.date(ano, 12, 25)))                  # Natal
    # Ano Novo do ano seguinte observado em 31/12 quando 01/01 é sábado
    feriados.add(_observado(dt.date(ano + 1, 1, 1)))
    return {d for d in feriados if d.year == ano} | {
        d for d in FECHAMENTOS_EXTRA if d.year == ano}


def eh_pregao(data):
    """True se a NYSE abre (pregão normal ou meio-pregão)."""
    if data.weekday() >= 5:
        return False
    return data not in feriados_nyse(data.year)


def ultimo_pregao(data):
    """Pregão mais recente até `data` (inclusive)."""
    d = data
    while not eh_pregao(d):
        d -= dt.timedelta(days=1)
    return d


def pregao_anterior(data):
    """Pregão imediatamente anterior a `data`."""
    return ultimo_pregao(data - dt.timedelta(days=1))


def eh_meio_pregao(data):
    """Meio-pregão: dia seguinte ao Thanksgiving, 24/12 e 03/07 (quando úteis)."""
    if not eh_pregao(data):
        return False
    thanksgiving = _n_esima_semana(data.year, 11, 3, 4)
    if data == thanksgiving + dt.timedelta(days=1):
        return True
    if data.month == 12 and data.day == 24:
        return True
    if data.month == 7 and data.day == 3:
        return True
    return False


def ref_date(hoje, ultima_data_com_dado=None, agora=None):
    """Data de referência do snapshot.

    O refDate é o último pregão ENCERRADO: com `agora` (datetime), a
    barra parcial da sessão corrente não avança a referência — ela só
    conta depois do fechamento (+ margem). Sem `agora`, vale a regra
    antiga por data (último pregão até hoje). Se a coleta ainda não tem
    dado do pregão encerrado, usa o pregão anterior com dado.
    """
    if agora is not None:
        candidato = ultimo_pregao_encerrado(agora)
    else:
        candidato = ultimo_pregao(hoje)
    if ultima_data_com_dado is not None and ultima_data_com_dado < candidato:
        candidato = ultimo_pregao(ultima_data_com_dado)
    return candidato


def _com_fuso(agora):
    """Datetime ingênuo é tratado como UTC (o robô sempre passa com fuso)."""
    return agora if agora.tzinfo is not None else agora.replace(
        tzinfo=dt.timezone.utc)


def horario_fechamento(data):
    """(hora, minuto) ET do fechamento: 13:00 em meio-pregão, 16:00 normal."""
    return (13, 0) if eh_meio_pregao(data) else (16, 0)


def sessao_encerrada(data, agora):
    """True se a sessão de `data` já encerrou (com margem) em `agora`.

    Dia sem pregão não tem barra parcial: conta como encerrado (o
    pregão anterior já fechou).
    """
    if not eh_pregao(data):
        return True
    hora, minuto = horario_fechamento(data)
    fechamento = dt.datetime(data.year, data.month, data.day, hora, minuto,
                             tzinfo=FUSO_NY) + MARGEM_FECHAMENTO
    return _com_fuso(agora).astimezone(FUSO_NY) >= fechamento


def ultimo_pregao_encerrado(agora):
    """Último pregão cuja sessão já encerrou no instante `agora`."""
    agora_ny = _com_fuso(agora).astimezone(FUSO_NY)
    d = ultimo_pregao(agora_ny.date())
    if not sessao_encerrada(d, agora):
        d = pregao_anterior(d)
    return d


def info_pregao(ref, hoje):
    """Bloco meta.pregao: último pregão, feriado e nota (formato da produção)."""
    feriado = None
    nota = ""
    if not eh_pregao(hoje):
        if hoje.weekday() >= 5:
            feriado = "fim de semana"
        else:
            feriado = "feriado NYSE"
        nota = (f"Hoje ({hoje.isoformat()}) não é pregão; a referência é o "
                f"último pregão normal ({ref.isoformat()}).")
    elif ref < hoje:
        nota = (f"Coleta anterior ao fechamento de hoje; referência no "
                f"pregão de {ref.isoformat()}.")
    return {
        "ultimo_pregoa": ref.isoformat(),
        "feriado": feriado,
        "nota": nota,
    }


def dias_uteis_entre(data_obs, data_coleta):
    """Dias de semana (seg–sex) depois de data_obs até data_coleta, inclusive.

    É a contagem do lag do selo de frescor (conferida com a produção:
    obs 27/11/2026, coleta 01/12/2026 → 2).
    """
    if data_coleta <= data_obs:
        return 0
    contagem = 0
    d = data_obs + dt.timedelta(days=1)
    while d <= data_coleta:
        if d.weekday() < 5:
            contagem += 1
        d += dt.timedelta(days=1)
    return contagem
