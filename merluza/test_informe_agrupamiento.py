"""Tests de informe_agrupamiento.py (no simulan las 20 combinaciones: usan lo precalculado)."""
import math

import pytest

import informe_agrupamiento as ia
import motor as m


@pytest.fixture(scope="module")
def todo():
    cfg = m.cargar_config()
    datos, filas = ia.cargar()
    # errores apareados del CSV del paso 6 (redondeados), para armar el informe sin simular
    ee = {(o, cu, f, mu): ia.diferencia_apareada(filas, o, cu, f, mu)
          for o, cu in ia.ESCENARIOS for f, mu in ia.COLUMNAS}
    return cfg, datos, filas, ee


def test_json_y_paso6_coinciden(todo):
    _, datos, filas, _ = todo
    assert ia.comprobar(datos, filas) == 96


def test_margen_del_parejo_es_la_parte_no_gastada_del_ingreso(todo):
    _, datos, _, _ = todo
    for f, mu in ia.COLUMNAS:
        mg = ia.margenes(datos, "base", "base", f, mu, 900, 0.5)
        r = datos["resultados"][ia.clave("parejo", "base", "base", f, mu)]
        ingreso = sum(r["toneladas_arg_mes_t"]) * 900 * 1000
        assert math.isclose(mg["parejo"], 0.5 * ingreso, rel_tol=1e-12)


def test_margen_escala_con_el_precio(todo):
    _, datos, _, _ = todo
    a = ia.margenes(datos, "base", "base", "desovantes", 2.0, 700, 0.5)
    b = ia.margenes(datos, "base", "base", "desovantes", 2.0, 1100, 0.5)
    for c in ia.CALENDARIOS:
        assert math.isclose(b[c] / a[c], 1100 / 700, rel_tol=1e-12)


def test_extremos_muestra_empates():
    assert ia.extremos({"a": 0.1, "b": 0.1, "c": 0.3}) == (["a", "b"], ["c"])


def test_error_apareado_exacto_coincide_con_paso6(todo):
    cfg, datos, filas, _ = todo
    pedido = [p for p in ia.pedidos_de(datos) if p[:4] == ("base", "mas20", "todas", 1.0)]
    ee = ia.ee_apareados(cfg, datos["meta"]["repeticiones"], pedido)
    ia.comprobar_apareados(ee, filas)
    d, e = ee[("base", "mas20", "todas", 1.0)]
    assert d == pytest.approx(0.008) and 0.0028 <= e < 0.00285


def test_informe_tiene_lo_pedido(todo):
    cfg, datos, _, ee = todo
    t = ia.informe(datos, ee, cfg)
    assert "SUPUESTO SIN FUENTE" in t
    assert t.count("## Otras remociones") == 4
    assert t.count("**Peor − mejor**") == 4 and t.count("**Mejor calendario**") == 4
    assert "## Margen anual promedio" in t and "## Conclusión" in t
    assert "83,9 % (± 2,3)" in t          # parejo, otras base, cupo base, x1,0 (paso 5)


def test_coma():
    assert ia.coma(1234.56) == "1.234,6" and ia.coma(0.5, 0) == "0"
