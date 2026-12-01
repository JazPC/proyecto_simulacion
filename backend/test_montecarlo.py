"""Tests de Monte Carlo (issue #5)."""

import time

import numpy as np
import pytest

from backend.contagio import MODELOS
from backend.montecarlo import corrida_individual, correr_monte_carlo


@pytest.mark.parametrize("modelo", MODELOS)
def test_200_corridas_de_60_pasos_en_menos_de_1_5_segundos(modelo: str) -> None:
    inicio = time.perf_counter()
    correr_monte_carlo({"horizonte": 60, "semilla": 0}, modelo, 200)
    assert time.perf_counter() - inicio < 1.5


@pytest.mark.parametrize("modelo", MODELOS)
def test_pesca_alta_sube_la_probabilidad_de_colapso(modelo: str) -> None:
    sin_pesca = correr_monte_carlo({"F": 0.0, "semilla": 1}, modelo, 100)
    pesca_alta = correr_monte_carlo({"F": 2.0, "semilla": 1}, modelo, 100)
    assert sin_pesca["prob_colapso"] < 0.1
    assert pesca_alta["prob_colapso"] > 0.9


@pytest.mark.parametrize("modelo", MODELOS)
def test_percentiles_ordenados(modelo: str) -> None:
    res = correr_monte_carlo({"semilla": 2}, modelo, 100)
    assert len(res["p10"]) == len(res["p50"]) == len(res["p90"]) == 61
    for a, b, c in zip(res["p10"], res["p50"], res["p90"]):
        assert a <= b <= c


def test_resultados_comparables_entre_modelos() -> None:
    resultados = [correr_monte_carlo({"semilla": 3}, m, 50) for m in MODELOS]
    claves = set(resultados[0])
    for res in resultados:
        assert set(res) == claves
        assert 0.0 <= res["prob_colapso"] <= 1.0


def test_misma_semilla_mismo_resultado() -> None:
    a = correr_monte_carlo({"semilla": 4}, "C", 20)
    b = correr_monte_carlo({"semilla": 4}, "C", 20)
    assert a == b


def test_corrida_individual_devuelve_trayectoria_completa() -> None:
    tray = corrida_individual(
        r0=0.5, p0=0.8, F=0.2, estres_max=0.5, w=0.5, horizonte=30, modelo="B",
        n_grilla=10, p_inicial_disperso=0.2, freq_lances=5, rng=np.random.default_rng(5),
    )
    assert len(tray) == 31
    assert tray[0] == 0.8


def test_modelo_invalido() -> None:
    with pytest.raises(ValueError):
        correr_monte_carlo({}, "D", 10)
