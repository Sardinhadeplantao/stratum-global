# -*- coding: utf-8 -*-
"""Testes do calendário NYSE e do refDate (caso Thanksgiving 2026)."""
import datetime as dt

from painel.domain import calendario as CAL


def test_thanksgiving_2026_nao_e_pregao():
    assert CAL.eh_pregao(dt.date(2026, 11, 26)) is False
    assert CAL.eh_pregao(dt.date(2026, 11, 25)) is True
    assert CAL.eh_pregao(dt.date(2026, 11, 27)) is True  # meio-pregão conta
    assert CAL.eh_meio_pregao(dt.date(2026, 11, 27)) is True


def test_refdate_no_feriado_fica_no_pregao_anterior():
    # 26/11/2026 (Thanksgiving): refDate = 25/11, mesmo com VIX noturno
    assert CAL.ref_date(dt.date(2026, 11, 26), dt.date(2026, 11, 25)) == dt.date(2026, 11, 25)
    assert CAL.ref_date(dt.date(2026, 12, 1), dt.date(2026, 11, 30)) == dt.date(2026, 11, 30)


def test_feriados_2026():
    feriados = CAL.feriados_nyse(2026)
    assert dt.date(2026, 1, 1) in feriados
    assert dt.date(2026, 7, 3) in feriados   # 04/07 sábado → sexta
    assert dt.date(2026, 12, 25) in feriados
    assert dt.date(2026, 6, 19) in feriados  # Juneteenth


def test_dias_uteis_entre():
    # obs 27/11 (sex), coleta 01/12 (ter) → 2 (conferido com a produção)
    assert CAL.dias_uteis_entre(dt.date(2026, 11, 27), dt.date(2026, 12, 1)) == 2
    # obs 20/11 (sex), coleta 01/12 → 7
    assert CAL.dias_uteis_entre(dt.date(2026, 11, 20), dt.date(2026, 12, 1)) == 7
    assert CAL.dias_uteis_entre(dt.date(2026, 12, 1), dt.date(2026, 12, 1)) == 0
