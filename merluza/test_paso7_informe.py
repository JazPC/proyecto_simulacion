"""Tests de paso7_informe.py: que cada cifra de la tabla maestra salga de su archivo de salidas/."""
import csv
import json

import pytest

import paso7_informe as p7


@pytest.fixture(scope="module")
def datos():
    return json.loads(p7.WEB.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def maestra(datos):
    return p7.tabla_maestra(p7.tabla_margen(datos))


def test_margen_igual_al_de_la_pagina(datos):
    """146,0 es lo que muestra la página para histórico, cupo base, otras base, 900 $/kg y 50 %."""
    mg = p7.margenes(datos, "base", "base", "todas", 1.0, 900, 0.50)
    assert round(mg["historico"]["margen"] / 1e9, 1) == 146.0
    # el parejo gasta exactamente el peso del costo de su ingreso
    assert mg["parejo"]["costo"] == pytest.approx(0.50 * mg["parejo"]["ingreso"])


def test_tabla_maestra_coincide_con_el_paso5(maestra):
    filas = p7.leer_csv(p7.MC / "resumen_combinaciones.csv")
    assert len(filas) == 32
    por_clave = {(f["calendario"], f["cupo"], f["otras_remociones"]): f for f in maestra if f["agrupamiento"] == "sin (x1,0)"}
    for r in filas:
        f = por_clave[(r["calendario"], r["cupo"], r["otras_remociones"])]
        assert f["prob_bajo_umbral"] == float(r["prob_bajo_umbral_algun_anio"])
        assert f["colapsos_de_1000"] == int(r["repeticiones_colapsadas"])


def test_tabla_maestra_coincide_con_el_paso6(maestra):
    ag = [f for f in maestra if f["agrupamiento"] == "x2,0 solo desovantes"]
    assert len(ag) == 16
    filas = {(r["calendario"], r["cupo"], r["otras_remociones"]): r for r in p7.leer_csv(p7.AG / "tabla_agrupamiento.csv")
             if r["forma"] == "desovantes" and r["multiplicador"] == "2.0"}
    for f in ag:
        r = filas[(f["calendario"], f["cupo"], f["otras_remociones"])]
        assert f["prob_bajo_umbral"] == float(r["prob_bajo_umbral"])
        assert f["colapsos_de_1000"] == int(r["repeticiones_colapsadas"])


def test_probabilidades_del_json_y_del_csv_coinciden(datos, maestra):
    for f in maestra:
        forma, mult = ("todas", 1.0) if f["agrupamiento"] == "sin (x1,0)" else ("desovantes", 2.0)
        r = datos["resultados"][p7.clave_web(f["calendario"], f["cupo"], f["otras_remociones"], forma, mult)]
        assert r["prob_bajo_umbral"] == pytest.approx(f["prob_bajo_umbral"], abs=1e-4)
        assert r["colapsos"] == f["colapsos_de_1000"]


def test_rango_de_margen_contiene_el_valor_central(maestra):
    for f in maestra:
        assert f["margen_min_miles_M"] <= f["margen_900_50_miles_M"] <= f["margen_max_miles_M"]


def test_archivos_generados_al_dia(maestra):
    """salidas/tabla_maestra.csv y RESULTADOS.md tienen que estar regenerados (python paso7_informe.py)."""
    with open(p7.SAL / "tabla_maestra.csv", encoding="utf-8") as fh:
        guardada = list(csv.DictReader(fh))
    assert len(guardada) == len(maestra)
    for g, f in zip(guardada, maestra):
        assert float(g["prob_bajo_umbral"]) == f["prob_bajo_umbral"]
        assert float(g["margen_900_50_miles_M"]) == f["margen_900_50_miles_M"]
    md = (p7.AQUI / "RESULTADOS.md").read_text(encoding="utf-8")
    assert "| sin (x1,0) | cupo base (370 mil t) | base | Histórico | 82,6 % (± 2,3) | 146,0 [" in md
    assert md.count("SUPUESTO sin fuente") >= 5


def test_figuras_existen():
    nombres = {f.name for f in p7.FIG.glob("*.png")}
    for n in ["01_calendarios", "02_validacion_biomasa_2015_2024", "03_validacion_captura_2015_2024",
              "04_bandas_biomasa_por_calendario", "05_riesgo_vs_otras_remociones", "06_margen_vs_riesgo",
              "07_agrupamiento_riesgo_por_calendario"]:
        assert f"{n}.png" in nombres
    assert sum(n.startswith("captura_") for n in nombres) == 6
