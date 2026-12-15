"""Chequeos del agrupamiento al desovar. Uso: python -m pytest test_agrupamiento.py"""
import numpy as np

import calendarios as cal
import motor as m

CFG = m.cargar_config()
P = m.Parametros.desde_config(CFG)
N0 = m.leer_tabla12(CFG)[2024]["N"][None, :]
PEDIDO = 596000 * cal.construir("historico", CFG)
NOV_ABR = [10, 11, 0, 1, 2, 3]


def test_config_es_supuesto_con_los_valores_pedidos():
    ag = CFG["agrupamiento"]
    assert ag["multiplicadores"] == [1.0, 1.5, 2.0]
    assert ag["meses"] == [11, 12, 1, 2, 3, 4]


def test_matriz_todas_las_edades():
    M = m.multiplicador_agrupamiento(2.0, [11, 12, 1, 2, 3, 4], "todas", P.maduros)
    assert np.allclose(M[NOV_ABR], 2.0) and np.allclose(np.delete(M, NOV_ABR, axis=0), 1.0)


def test_matriz_solo_desovantes():
    M = m.multiplicador_agrupamiento(2.0, [11, 12, 1, 2, 3, 4], "desovantes", P.maduros)
    assert np.allclose(M[0], 1 + P.maduros)          # edad 1 (inmadura) queda en 1
    assert M[0, 0] == 1.0 and M[0, -1] == 2.0
    assert np.allclose(M[5], 1.0)                     # junio, fuera del desove


def test_multiplicador_uno_no_cambia_nada():
    a = m.simular_anio_vec(N0, P, PEDIDO)
    b = m.simular_anio_vec(N0, P, PEDIDO, mult_captura_mes=np.ones(12))
    assert np.allclose(a[0], b[0]) and np.allclose(a[1], b[1])


def test_todas_las_edades_mismo_stock_menos_esfuerzo():
    """Con toneladas fijas, si la capturabilidad sube para todas las edades, la F efectiva es la
    misma (el stock queda igual) y la F de esfuerzo baja en la proporción del multiplicador."""
    sin = m.simular_anio_vec(N0, P, PEDIDO)
    con = m.simular_anio_vec(N0, P, PEDIDO, mult_captura_mes=m.multiplicador_agrupamiento(
        2.0, CFG["agrupamiento"]["meses"], "todas", P.maduros))
    assert np.allclose(sin[0], con[0], rtol=1e-9)
    assert np.allclose(con[1][0, NOV_ABR], sin[1][0, NOV_ABR] / 2, rtol=1e-8)


def test_solo_desovantes_cambia_que_peces_se_pescan():
    """Si solo se agrupan los maduros, para las mismas toneladas se pescan menos inmaduros."""
    sin = m.simular_anio_vec(N0, P, PEDIDO)[0]
    con = m.simular_anio_vec(N0, P, PEDIDO, mult_captura_mes=m.multiplicador_agrupamiento(
        2.0, CFG["agrupamiento"]["meses"], "desovantes", P.maduros))[0]
    assert con[0, 0] > sin[0, 0]          # quedan más peces de edad 1 a fin de año
    assert con[0, -1] < sin[0, -1]        # y menos del 7+
