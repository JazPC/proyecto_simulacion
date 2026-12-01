"""Tests de la capa de contagio (issue #4)."""

import numpy as np
import pytest

from backend.contagio import (
    MODELOS,
    _vecinos_dispersos,
    fraccion_agrupada,
    fraccion_vecinos_dispersos,
    nueva_grilla,
    paso_grilla,
)

N = 30
PASOS = 200


def _correr(modelo: str, amenaza: float, p_inicial: float, semilla: int) -> float:
    rng = np.random.default_rng(semilla)
    grilla = nueva_grilla(N, p_inicial, rng)
    for _ in range(PASOS):
        grilla = paso_grilla(grilla, modelo, amenaza, rng)
    return fraccion_agrupada(grilla)


@pytest.mark.parametrize("modelo", MODELOS)
def test_sin_amenaza_queda_mayormente_agrupado(modelo: str) -> None:
    assert _correr(modelo, amenaza=0.0, p_inicial=0.5, semilla=1) > 0.7


@pytest.mark.parametrize("modelo", MODELOS)
def test_amenaza_sostenida_queda_mayormente_disperso(modelo: str) -> None:
    # Arranca todo agrupado: la amenaza tiene que desarmar el cardumen.
    assert _correr(modelo, amenaza=1.0, p_inicial=0.0, semilla=2) < 0.3


def test_vecinos_con_bordes_circulares() -> None:
    grilla = np.zeros((5, 5), dtype=np.int8)
    grilla[4, 4] = 1  # esquina opuesta: es vecina de (0, 0) por el borde circular
    grilla[0, 1] = 1
    assert fraccion_vecinos_dispersos(grilla, 0, 0) == pytest.approx(2 / 8)
    assert fraccion_vecinos_dispersos(grilla, 2, 2) == 0.0


def test_version_vectorizada_coincide_con_la_de_una_celda() -> None:
    grilla = nueva_grilla(7, 0.5, np.random.default_rng(3))
    todas = _vecinos_dispersos(grilla)
    for i in range(7):
        for j in range(7):
            assert todas[i, j] == pytest.approx(fraccion_vecinos_dispersos(grilla, i, j))


def test_fraccion_agrupada() -> None:
    assert fraccion_agrupada(nueva_grilla(10, 0.0)) == 1.0
    assert fraccion_agrupada(nueva_grilla(10, 1.0)) == 0.0


def test_paso_no_modifica_la_grilla_original() -> None:
    grilla = nueva_grilla(10, 0.5, np.random.default_rng(4))
    copia = grilla.copy()
    paso_grilla(grilla, "C", 1.0, np.random.default_rng(5))
    assert np.array_equal(grilla, copia)


def test_modelo_invalido() -> None:
    with pytest.raises(ValueError):
        paso_grilla(nueva_grilla(3, 0.5), "D", 0.5)


@pytest.mark.parametrize("modelo", MODELOS)
def test_lote_de_grillas_con_una_amenaza_por_grilla(modelo: str) -> None:
    from backend.contagio import fraccion_agrupada_lote

    rng = np.random.default_rng(6)
    grillas = np.stack([nueva_grilla(N, 0.5, rng), nueva_grilla(N, 0.0, rng)])
    amenazas = np.array([0.0, 1.0])
    for _ in range(PASOS):
        grillas = paso_grilla(grillas, modelo, amenazas, rng)
    tranquila, amenazada = fraccion_agrupada_lote(grillas)
    assert tranquila > 0.7
    assert amenazada < 0.3
