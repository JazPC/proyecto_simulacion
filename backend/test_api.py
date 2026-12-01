"""Tests de la API (issue #6)."""

import pytest
from fastapi.testclient import TestClient

from backend.api import app

cliente = TestClient(app)

CLAVES_MONTECARLO = {"modelo", "p10", "p50", "p90", "prob_colapso", "poblacion_final_promedio"}

PEDIDO_SIMULAR = {
    "r0": 0.5, "p0": 0.8, "F": 0.2, "estres_max": 0.5, "w": 0.5, "horizonte": 30,
    "modelo": "B", "n_grilla": 10, "p_inicial_disperso": 0.2, "freq_lances": 6, "semilla": 1,
}


def test_health() -> None:
    resp = cliente.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_simular() -> None:
    resp = cliente.post("/simular", json=PEDIDO_SIMULAR)
    assert resp.status_code == 200
    datos = resp.json()
    assert len(datos["trayectoria"]) == 31
    assert len(datos["grillas"]) == 30
    assert len(datos["fraccion_agrupada"]) == 30
    assert len(datos["grillas"][0]) == 10 and len(datos["grillas"][0][0]) == 10


def test_simular_con_semilla_es_repetible() -> None:
    a = cliente.post("/simular", json=PEDIDO_SIMULAR).json()
    b = cliente.post("/simular", json=PEDIDO_SIMULAR).json()
    assert a == b


def test_montecarlo() -> None:
    resp = cliente.post("/montecarlo", json={"modelo": "A", "n_corridas": 50, "semilla": 2})
    assert resp.status_code == 200
    datos = resp.json()
    assert set(datos) == CLAVES_MONTECARLO
    assert datos["modelo"] == "A"
    assert len(datos["p50"]) == 61  # horizonte por defecto = 60


def test_comparar() -> None:
    resp = cliente.post("/comparar", json={"n_corridas": 50, "horizonte": 30})
    assert resp.status_code == 200
    datos = resp.json()
    assert [r["modelo"] for r in datos] == ["A", "B", "C"]
    for r in datos:
        assert set(r) == CLAVES_MONTECARLO
        assert len(r["p50"]) == 31


def test_simular_modelo_invalido_da_422() -> None:
    resp = cliente.post("/simular", json={**PEDIDO_SIMULAR, "modelo": "D"})
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "campo, valor",
    [("horizonte", 0), ("horizonte", 501), ("n_grilla", 1), ("n_grilla", 51), ("p0", 1.5), ("F", -1)],
)
def test_valores_fuera_de_rango_dan_422(campo: str, valor: float) -> None:
    resp = cliente.post("/simular", json={**PEDIDO_SIMULAR, campo: valor})
    assert resp.status_code == 422


def test_montecarlo_sin_modelo_da_422() -> None:
    assert cliente.post("/montecarlo", json={"n_corridas": 10}).status_code == 422
