"""Tests de la API de recálculo. Uso (desde merluza/web): python -m pytest test_api.py"""
import pytest
from fastapi.testclient import TestClient

import api
import exportar_web as ex

cliente = TestClient(api.app)


def test_salud():
    r = cliente.get("/salud")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["repeticiones_por_defecto"] == 200


def test_recalcular_devuelve_los_cuatro_calendarios():
    r = cliente.post("/recalcular", json={"cupo_miles_t": 370, "otras_t": 225884, "multiplicador": 1.0,
                                          "forma": "todas", "repeticiones": 20})
    assert r.status_code == 200
    j = r.json()
    assert set(j["resultados"]) == {"parejo", "historico", "concentrado_sep_nov", "evitando_dic_ene"}
    assert j["anios_enero"][0] == 2024 and j["anios_enero"][-1] == 2036
    for res in j["resultados"].values():
        assert 0 <= res["prob_bajo_umbral"] <= 1 and len(res["esfuerzo_mes"]) == 12


def test_recalcular_coincide_con_el_exportador():
    r = cliente.post("/recalcular", json={"cupo_miles_t": 300, "otras_t": 100000, "multiplicador": 1.5,
                                          "forma": "desovantes", "repeticiones": 20}).json()
    esperado = ex.escenario_libre(ex.Contexto(api.CFG, 20), 300000, 100000, "desovantes", 1.5)
    for cal, res in esperado.items():
        assert r["resultados"][cal]["prob_bajo_umbral"] == pytest.approx(res["prob_bajo_umbral"])
        assert r["resultados"][cal]["BR_percentiles_t"] == res["BR_percentiles_t"]


def test_menos_cupo_no_aumenta_el_riesgo():
    pedir = lambda c: cliente.post("/recalcular", json={"cupo_miles_t": c, "otras_t": 225884, "repeticiones": 30}).json()
    alto, bajo = pedir(444), pedir(250)
    for cal in alto["resultados"]:
        assert bajo["resultados"][cal]["prob_bajo_umbral"] <= alto["resultados"][cal]["prob_bajo_umbral"]


@pytest.mark.parametrize("cuerpo", [{"forma": "otra"}, {"cupo_miles_t": -5}, {"multiplicador": 0.5},
                                    {"repeticiones": 5000}])
def test_valores_invalidos_dan_422(cuerpo):
    assert cliente.post("/recalcular", json=cuerpo).status_code == 422


def test_cors_permite_la_pagina_abierta_como_archivo():
    r = cliente.options("/recalcular", headers={"Origin": "null", "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") in ("*", "null")
