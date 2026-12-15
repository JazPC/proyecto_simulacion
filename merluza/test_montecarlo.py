"""Chequeos del Monte Carlo. Uso: python -m pytest test_montecarlo.py"""
import numpy as np
import pytest

import calendarios as cal
import motor as m
import paso5_montecarlo as mc

CFG = m.cargar_config()
P = m.Parametros.desde_config(CFG)
T12 = m.leer_tabla12(CFG)


def test_vectorizado_igual_al_escalar():
    frac = cal.construir("concentrado_sep_nov", CFG)
    cap = 500000 * frac
    N0 = T12[2024]["N"]
    N_esc, F_esc, C_esc = m.simular_anio(N0, P, captura_mensual_t=cap)
    N_vec, F_vec, C_vec, na = m.simular_anio_vec(np.repeat(N0[None, :], 3, axis=0), P, cap)
    assert not na.any()
    assert np.allclose(N_vec, N_esc[None, :], rtol=1e-9)
    assert np.allclose(F_vec, F_esc[None, :], rtol=1e-8)
    assert np.allclose(C_vec, cap[None, :], rtol=1e-9)


def test_captura_imposible_marca_colapso_y_sigue():
    N0 = np.repeat(T12[2024]["N"][None, :], 2, axis=0)
    N0[1] *= 1e-4   # la segunda repetición casi no tiene peces
    N, F, C, na = m.simular_anio_vec(N0, P, np.full(12, 40000.0))
    assert list(na) == [False, True]
    assert np.isclose(F[1].max(), P.F_mensual_max)
    assert np.all(np.isfinite(N))


def test_bajo_umbral_cuenta_desde_el_colapso():
    BR = np.full((2, 4), 900000.0)
    bajo = mc.bajo_umbral(BR, np.array([-1, 2027]), [2025, 2026, 2027, 2028], 600000)
    assert bajo.tolist() == [[False] * 4, [False, False, True, True]]


def test_misma_semilla_misma_serie_de_reclutamiento():
    _, R1, _ = mc.preparar(CFG, 20)
    _, R2, _ = mc.preparar(CFG, 20)
    assert np.array_equal(R1, R2)


def test_numeros_comunes_entre_calendarios():
    # Con la misma serie de R, sin pesca en el horizonte, todos los calendarios dan lo mismo;
    # y 2024-2025 (antes del horizonte) son idénticos aunque cambie el calendario.
    N0, R, anios = mc.preparar(CFG, 30)
    a = mc.correr(CFG, P, N0, R, anios, cal.construir("parejo", CFG), 370000, 225884)[0]
    b = mc.correr(CFG, P, N0, R, anios, cal.construir("concentrado_sep_nov", CFG), 370000, 225884)[0]
    assert np.allclose(a[:, :3], b[:, :3])   # 1 de enero de 2024, 2025 y 2026


def test_series_ar1_media_desvio_y_autocorrelacion():
    r = CFG["reclutamiento"]
    R = m.series_reclutamiento(r["media_miles"], r["sigma"], r["rho"], np.random.default_rng(3),
                               20000, 30, np.log(r["media_miles"]) - r["sigma"] ** 2 / 2)
    lnR = np.log(R[:, 10:])   # descarta los primeros años (arrancan del valor dado)
    assert R[:, 10:].mean() == pytest.approx(r["media_miles"], rel=0.01)
    assert lnR.std() == pytest.approx(r["sigma"], rel=0.02)
    assert np.corrcoef(lnR[:, :-1].ravel(), lnR[:, 1:].ravel())[0, 1] == pytest.approx(r["rho"], abs=0.01)
