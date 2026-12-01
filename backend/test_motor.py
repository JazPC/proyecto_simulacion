"""Tests del motor poblacional (issue #3)."""

import pytest

from backend.motor import simular


def test_sin_pesca_ni_estres_converge_a_capacidad_de_carga() -> None:
    tray = simular(r0=0.5, p0=0.1, F=0.0, estres_max=0.0, w=0.5, horizonte=200)
    assert tray[-1] == pytest.approx(1.0, abs=1e-3)


def test_pesca_muy_alta_colapsa() -> None:
    tray = simular(r0=0.5, p0=0.8, F=5.0, estres_max=0.0, w=0.5, horizonte=200)
    assert tray[-1] == pytest.approx(0.0, abs=1e-6)


def test_trayectoria_arranca_en_p0_y_tiene_horizonte_mas_uno_valores() -> None:
    tray = simular(r0=0.5, p0=0.3, F=0.1, estres_max=0.5, w=0.5, horizonte=60)
    assert len(tray) == 61
    assert tray[0] == 0.3


def test_estres_es_progresivo() -> None:
    # En el primer paso el estrés efectivo es 0, así que da igual estres_max.
    con = simular(r0=0.5, p0=0.3, F=0.0, estres_max=1.0, w=1.0, horizonte=10)
    sin = simular(r0=0.5, p0=0.3, F=0.0, estres_max=0.0, w=1.0, horizonte=10)
    assert con[1] == sin[1]
    assert con[-1] < sin[-1]


def test_acepta_lista_de_fracciones() -> None:
    tray = simular(r0=0.5, p0=0.5, F=0.3, estres_max=0.0, w=0.5, horizonte=3,
                   fraccion_agrupado=[0.0, 0.5, 1.0])
    assert len(tray) == 4


def test_lista_de_fracciones_de_largo_incorrecto_falla() -> None:
    with pytest.raises(ValueError):
        simular(r0=0.5, p0=0.5, F=0.3, estres_max=0.0, w=0.5, horizonte=3,
                fraccion_agrupado=[0.5])
