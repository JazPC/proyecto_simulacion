"""Chequeos de otras remociones. Uso: python -m pytest test_otras_remociones.py"""
import numpy as np
import pytest

import calendarios as cal
import motor as m
import remociones as rem

CFG = m.cargar_config()
COMP = rem.leer_composicion(CFG)


def test_composicion_cierra_por_anio():
    for c in COMP.values():
        suma = c["otros_paises_t"] + c["descarte_t"] + c["bycatch_langostino_t"]
        assert abs(suma - c["remociones_fuera_del_desembarque_argentino_t"]) <= 1
        assert abs(c["desembarque_corregido_t"] + suma - c["captura_total_Tabla9_t"]) <= 1


def test_valor_base_es_promedio_2022_2024_y_coincide_con_encargo():
    esperado = np.mean([COMP[a]["remociones_fuera_del_desembarque_argentino_t"] for a in (2022, 2023, 2024)])
    base = rem.otras_remociones_base(CFG)
    assert base == pytest.approx(esperado)
    assert base == pytest.approx(CFG["otras_remociones"]["valor_encargo_t"], rel=0.001)


def test_fraccion_pescada_por_anio():
    assert rem.cupo_del_anio(CFG, 2024, 370000) == (319000, 0.92)
    assert rem.cupo_del_anio(CFG, 2025, 370000) == (339000, 0.86)
    for a in range(2026, 2036):
        assert rem.cupo_del_anio(CFG, a, 370000) == (370000, 1.0)


def test_fraccion_2024_sale_de_los_datos():
    assert COMP[2024]["desembarque_argentina_t"] / 319000 == pytest.approx(0.92, abs=0.005)


def test_remocion_mensual_suma_cupo_mas_otras():
    hist = cal.construir("historico", CFG)
    arg, otras = rem.remocion_mensual(CFG, 2030, hist, 444000, 225884)
    assert arg.sum() == pytest.approx(444000) and otras.sum() == pytest.approx(225884)
    assert np.allclose(otras, 225884 / 12)


def test_se_pesca_la_remocion_total_2024():
    t12, p = m.leer_tabla12(CFG), m.Parametros.desde_config(CFG)
    arg, otras = rem.remocion_mensual(CFG, 2024, cal.construir("historico", CFG), None, 213889)
    _, F, C = m.simular_anio(t12[2024]["N"], p, captura_mensual_t=arg + otras)
    assert C.sum() == pytest.approx(319000 * 0.92 + 213889, rel=1e-9)
    assert 0.4 < F.sum() < t12[2024]["f"]
