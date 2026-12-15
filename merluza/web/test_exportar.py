"""Tests del exportador de la web. Uso (desde merluza/web): python -m pytest test_exportar.py"""
import json

import numpy as np
import pytest

import exportar_web as ex

CFG = ex.m.cargar_config()
CAMPOS = {"prob_bajo_umbral", "ee_binomial", "prob_por_anio", "BR_percentiles_t", "colapsos",
          "colapso_anio_mediana", "toneladas_arg_mes_t", "esfuerzo_mes", "desembarque_arg_anual_medio_t"}


@pytest.fixture(scope="module")
def datos():
    return json.loads((ex.AQUI / "datos_web.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ctx():
    return ex.Contexto(CFG, 30)


def test_json_tiene_todas_las_combinaciones(datos):
    for cal in ["parejo", "historico", "concentrado_sep_nov", "evitando_dic_ene"]:
        for cupo in ["base", "mas20"]:
            for otras in ["cero", "mitad", "base", "doble"]:
                for forma in ["todas", "desovantes"]:
                    for mult in [1.0, 1.5, 2.0]:
                        r = datos["resultados"][ex.clave(cal, cupo, otras, forma, mult)]
                        assert CAMPOS <= set(r)
                        assert 0 <= r["prob_bajo_umbral"] <= 1
                        P = r["BR_percentiles_t"]
                        assert all(P["p10"][i] <= P["p25"][i] <= P["p50"][i] <= P["p75"][i] <= P["p90"][i]
                                   for i in range(len(P["p50"])))
                        assert len(r["toneladas_arg_mes_t"]) == 12 and len(r["esfuerzo_mes"]) == 12


def test_json_coincide_con_el_monte_carlo_del_paso5(datos):
    """La combinación base del JSON tiene que dar lo mismo que salidas/montecarlo_1000."""
    import csv
    ruta = ex.AQUI.parent / "salidas" / "montecarlo_1000" / "resumen_combinaciones.csv"
    filas = {(r["calendario"], r["cupo"], r["otras_remociones"]): float(r["prob_bajo_umbral_algun_anio"])
             for r in csv.DictReader(open(ruta, encoding="utf-8"))}
    assert datos["meta"]["repeticiones"] == 1000
    for (cal, cupo, otras), p in filas.items():
        assert datos["resultados"][ex.clave(cal, cupo, otras, "todas", 1.0)]["prob_bajo_umbral"] == pytest.approx(p, abs=1e-4)


def test_trayectorias_mensuales_2024_2035(datos):
    for cal, lista in datos["trayectorias"].items():
        assert len(lista) == 3
        reps = [t["repeticion"] for t in lista]
        assert reps == [t["repeticion"] for t in datos["trayectorias"]["parejo"]]   # mismas repeticiones
        for t in lista:
            assert len(t["meses"]) == 144 and t["meses"][0] == "2024-01" and t["meses"][-1] == "2035-12"
            assert len(t["toneladas_arg_t"]) == len(t["BR_mes_t"]) == len(t["BT_mes_t"]) == 144
            assert all(br <= bt for br, bt in zip(t["BR_mes_t"], t["BT_mes_t"]))
            assert all(a <= b + 1e-6 for a, b in zip(t["toneladas_arg_t"], t["toneladas_total_t"]))


def test_toneladas_por_mes_de_cada_calendario(datos):
    for cal, c in datos["calendarios"].items():
        assert sum(c["toneladas_mes_t"]["base"]) == pytest.approx(370000, abs=12)
        assert sum(c["toneladas_mes_t"]["mas20"]) == pytest.approx(444000, abs=12)


def test_supuestos_declarados(datos):
    texto = " ".join(datos["meta"]["supuestos"]).lower()
    for palabra in ["selectividad", "otras remociones", "agrupamiento", "precio", "costo", "ilustrativ"]:
        assert palabra in texto


def test_sin_colapsos_el_esfuerzo_y_las_toneladas_cierran(ctx):
    """Sin otras remociones y cupo base no hay colapsos: las toneladas argentinas por mes son el cupo
    por la fracción del calendario, y el agrupamiento (todas las edades) baja el esfuerzo nov-abr."""
    cupo = ex.cal.cupos(CFG)["base"]
    r1 = ex.correr_combinacion(ctx, "historico", cupo, 0.0, "todas", 1.0)[0]
    r2 = ex.correr_combinacion(ctx, "historico", cupo, 0.0, "todas", 2.0)[0]
    assert r1["colapsos"] == 0
    assert np.allclose(r1["toneladas_arg_mes_t"], cupo * ex.cal.construir("historico", CFG), rtol=1e-4)
    assert np.allclose(r2["toneladas_arg_mes_t"], r1["toneladas_arg_mes_t"], rtol=1e-4)
    nov_abr = [10, 11, 0, 1, 2, 3]
    assert np.allclose(np.array(r2["esfuerzo_mes"])[nov_abr], np.array(r1["esfuerzo_mes"])[nov_abr] / 2, rtol=1e-3)


def test_guardar_escribe_json_y_js_iguales(tmp_path):
    datos = {"a": [1, 2], "b": "ñ"}
    ex.guardar(datos, tmp_path)
    js = (tmp_path / "datos_web.js").read_text(encoding="utf-8")
    assert js.startswith("window.DATOS_MERLUZA = ")
    assert json.loads(js[len("window.DATOS_MERLUZA = "):].rstrip().rstrip(";")) == datos
    assert json.loads((tmp_path / "datos_web.json").read_text(encoding="utf-8")) == datos


def test_supuestos_del_json_al_dia(datos):
    assert datos["meta"]["supuestos"] == ex.SUPUESTOS
    assert any("Tripulación NO incluida" in s for s in ex.SUPUESTOS)


def _orden_por_margen(datos, resto, precio_kg, peso, estacional, tripulacion):
    """Mismo margen que app.js, restando además la tripulación como porcentaje del ingreso."""
    mg = datos["margen"]
    idx = [1 if v is None else v / mg["precio_exportacion_2025_promedio"] for v in mg["precio_exportacion_2025_usd_t"]]
    if not estacional:
        idx = [1] * 12
    R = {c: datos["resultados"][f"{c}|{resto}"] for c in datos["calendarios"]}
    I = {c: sum(t * precio_kg * 1000 * idx[m] for m, t in enumerate(r["toneladas_arg_mes_t"])) for c, r in R.items()}
    E = {c: sum(r["esfuerzo_mes"]) for c, r in R.items()}
    cu = peso * I["parejo"] / E["parejo"]
    return sorted(R, key=lambda c: -(I[c] * (1 - tripulacion) - cu * E[c]))


def test_tripulacion_no_cambia_el_orden_en_el_caso_base(datos):
    """Respalda el supuesto de la página: en el caso base, sumar la tripulación (35% o 60% del ingreso)
    no cambia el orden de los calendarios, para todo precio y peso del costo de los deslizadores."""
    for precio in range(700, 1101, 50):
        for peso in (0.40, 0.45, 0.50, 0.55, 0.60):
            for est in (False, True):
                sin = _orden_por_margen(datos, "base|base|todas|1.0", precio, peso, est, 0.0)
                for trip in (0.35, 0.60):
                    assert _orden_por_margen(datos, "base|base|todas|1.0", precio, peso, est, trip) == sin


def test_tripulacion_puede_cambiar_el_orden_fuera_del_caso_base(datos):
    """La salvedad del supuesto: con otras remociones dobles sí puede cambiar."""
    resto = "base|doble|todas|1.0"
    assert any(_orden_por_margen(datos, resto, 900, peso, False, 0.60) != _orden_por_margen(datos, resto, 900, peso, False, 0.0)
               for peso in (0.40, 0.45, 0.50, 0.55, 0.60))
