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
    N_vec, F_vec, C_vec, col, _ = m.simular_anio_vec(np.repeat(N0[None, :], 3, axis=0), P, cap)
    assert not col.any()
    assert np.allclose(N_vec, N_esc[None, :], rtol=1e-9)
    assert np.allclose(F_vec, F_esc[None, :], rtol=1e-8)
    assert np.allclose(C_vec, cap[None, :], rtol=1e-9)


def test_colapso_limita_la_F_al_tope_y_sigue():
    N0 = np.repeat(T12[2024]["N"][None, :], 2, axis=0)
    N0[1] *= 1e-4   # la segunda repetición casi no tiene peces
    pedido = np.full(12, 40000.0)
    tope = mc.tope_mensual_tras_colapso(0.910, pedido)
    N, F, C, col, mes = m.simular_anio_vec(N0, P, pedido, F_tope_mensual=tope)
    assert col.tolist() == [False, True] and mes.tolist() == [-1, 0]
    assert np.allclose(F[1], tope)              # desde el colapso, F = tope
    assert np.allclose(C[0], pedido)            # la que no colapsa pesca todo
    assert np.all(np.isfinite(N)) and (N[1] > 0).all()


def test_tras_colapso_pesca_lo_pedido_si_alcanza_con_menos_que_el_tope():
    N0 = T12[2024]["N"][None, :]
    pedido = np.full(12, 1000.0)                # pedido chico
    N, F, C, col, _ = m.simular_anio_vec(N0, P, pedido, colapsado=np.array([True]),
                                         F_tope_mensual=mc.tope_mensual_tras_colapso(0.910, pedido))
    assert np.allclose(C[0], pedido) and (F[0] < 0.910 / 12).all()


def test_f_anual_a_F_mensual_conserva_la_mortalidad_anual():
    w = cal.construir("evitando_dic_ene", CFG)
    F = m.F_mensual_desde_f_anual(0.910, w)
    assert np.isclose(F.sum(), 0.910) and F[0] == 0 and F[11] == 0
    N0 = T12[2020]["N"][None, :]
    N1 = N0.copy()
    for mes in range(12):
        N1, _ = m.paso_mes_vec(N1, F[mes:mes + 1], P, mes)
    assert np.allclose(N1, N0 * np.exp(-(CFG["biologia"]["M_anual"] + 0.910 * P.selectividad)))


def test_f_max_historica_es_la_de_1994():
    assert mc.f_max_historica(CFG) == (0.910, 1994)


def test_probabilidad_y_errores():
    ind = np.array([1] * 300 + [0] * 700, bool)
    p, ee = mc.prob_y_ee(ind)
    assert p == 0.3 and np.isclose(ee, np.sqrt(0.3 * 0.7 / 1000))
    # dos calendarios que difieren en 10 repeticiones: el EE apareado es mucho menor que el binomial
    otro = ind.copy(); otro[300:310] = True
    assert mc.ee_diferencia_apareada(otro, ind) < ee / 3


def test_bajo_umbral_cuenta_desde_el_colapso():
    BR = np.full((2, 4), 900000.0)
    bajo = mc.bajo_umbral(BR, np.array([-1, 2027]), [2025, 2026, 2027, 2028], 600000)
    assert bajo.tolist() == [[False] * 4, [False, False, True, True]]


def test_misma_semilla_misma_serie_de_reclutamiento():
    _, R1, _ = mc.preparar(CFG, 20)
    _, R2, _ = mc.preparar(CFG, 20)
    assert np.array_equal(R1, R2)


def test_numeros_comunes_entre_calendarios():
    # Con la misma serie de R, 2024-2025 (antes del horizonte) son idénticos aunque cambie el calendario.
    N0, R, anios = mc.preparar(CFG, 30)
    a = mc.correr(CFG, P, N0, R, anios, cal.construir("parejo", CFG), 370000, 225884, 0.910)[0]
    b = mc.correr(CFG, P, N0, R, anios, cal.construir("concentrado_sep_nov", CFG), 370000, 225884, 0.910)[0]
    assert np.allclose(a[:, :3], b[:, :3])   # 1 de enero de 2024, 2025 y 2026


def test_series_ar1_media_desvio_y_autocorrelacion():
    r = CFG["reclutamiento"]
    R = m.series_reclutamiento(r["media_miles"], r["sigma"], r["rho"], np.random.default_rng(3),
                               20000, 30, np.log(r["media_miles"]) - r["sigma"] ** 2 / 2)
    lnR = np.log(R[:, 10:])   # descarta los primeros años (arrancan del valor dado)
    assert R[:, 10:].mean() == pytest.approx(r["media_miles"], rel=0.01)
    assert lnR.std() == pytest.approx(r["sigma"], rel=0.02)
    assert np.corrcoef(lnR[:, :-1].ravel(), lnR[:, 1:].ravel())[0, 1] == pytest.approx(r["rho"], abs=0.01)
