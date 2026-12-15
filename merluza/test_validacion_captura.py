"""Validación de la captura contra la Tabla 9. Uso: python -m pytest test_validacion_captura.py
Tolerancias: elegidas para 2015-2024 a partir de los resultados observados (no son un criterio
publicado); su función es avisar si un cambio en el motor empeora el ajuste."""
import numpy as np

import motor as m
import paso2b_validacion_captura as v

CFG = m.cargar_config()
FILAS = v.comparar(CFG)


def test_tabla9_toneladas_coinciden_con_composicion():
    t9 = v.leer_tabla9(CFG)
    for r in m.leer_csv(m.ruta_dato(CFG, "composicion")):
        assert float(r["captura_total_Tabla9_t"]) == t9[int(r["anio"])]["t"]


def test_numero_de_peces_capturados_dentro_de_10pct():
    assert all(abs(r["numero_error_pct"]) <= 10 for r in FILAS)


def test_toneladas_capturadas_dentro_de_12pct():
    assert all(abs(r["captura_error_pct"]) <= 12 for r in FILAS)


def test_distribucion_por_edad_dentro_de_6_puntos():
    assert all(r["max_dif_proporcion_edad_pp"] <= 6 for r in FILAS)


def test_sesgo_medio_chico():
    assert abs(np.mean([r["numero_error_pct"] for r in FILAS])) < 5
    assert abs(np.mean([r["captura_error_pct"] for r in FILAS])) < 7
