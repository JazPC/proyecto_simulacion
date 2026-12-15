"""Chequeos de los calendarios. Uso: python -m pytest test_calendarios.py"""
import csv
from collections import defaultdict

import numpy as np

import calendarios as cal
import motor as m

CFG = m.cargar_config()
CALS = cal.todos(CFG)
PERFIL = np.array(CFG["pesca"]["perfil_historico_pct"]) / sum(CFG["pesca"]["perfil_historico_pct"])


def test_todos_suman_uno_y_no_negativos():
    for frac in CALS.values():
        assert np.isclose(frac.sum(), 1.0) and (frac >= 0).all()


def test_perfil_historico_sale_del_csv_2022_2025():
    tot = defaultdict(float)
    for r in m.leer_csv(m.ruta_dato(CFG, "desembarques")):
        if 2022 <= int(r["anio"]) <= 2025:
            tot[int(r["mes"])] += float(r["S41_t"])
    s = sum(tot.values())
    csv_pct = np.array([100 * tot[i] / s for i in range(1, 13)])
    assert np.allclose(csv_pct, CFG["pesca"]["perfil_historico_pct"], atol=0.15)


def test_concentrado_60_en_sep_nov_con_forma_historica():
    c = CALS["concentrado_sep_nov"]
    sep_nov = np.zeros(12, bool); sep_nov[[8, 9, 10]] = True
    assert np.isclose(c[sep_nov].sum(), 0.60)
    assert np.allclose(c[sep_nov] / c[sep_nov].sum(), PERFIL[sep_nov] / PERFIL[sep_nov].sum())
    assert np.allclose(c[~sep_nov] / c[~sep_nov].sum(), PERFIL[~sep_nov] / PERFIL[~sep_nov].sum())


def test_evitando_dic_ene_es_historico_reescalado():
    e = CALS["evitando_dic_ene"]
    assert e[0] == 0 and e[11] == 0
    assert np.allclose(e[1:11], PERFIL[1:11] / PERFIL[1:11].sum())


def test_solo_el_parejo_es_parejo():
    for n, frac in CALS.items():
        assert np.allclose(frac, 1 / 12) == (n == "parejo")


def test_cupos():
    c = cal.cupos(CFG)
    assert c["base"] == 370000 and np.isclose(c["mas20"], 444000)


def test_cada_calendario_se_pesca_entero_con_baranov():
    t12, p = m.leer_tabla12(CFG), m.Parametros.desde_config(CFG)
    for frac in CALS.values():
        for cupo in cal.cupos(CFG).values():
            _, _, C = m.simular_anio(t12[2024]["N"], p, captura_mensual_t=cupo * frac)
            assert np.isclose(C.sum(), cupo, rtol=1e-9)
