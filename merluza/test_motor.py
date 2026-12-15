"""Chequeos del motor. Uso: python -m pytest test_motor.py"""
import numpy as np
import pytest

import motor as m

CFG = m.cargar_config()
P = m.Parametros.desde_config(CFG)
T11, T12 = m.leer_tabla11(CFG), m.leer_tabla12(CFG)


def test_f_del_csv_coincide_con_encargo():
    encargo = [0.502, 0.512, 0.523, 0.480, 0.572, 0.529, 0.597, 0.574, 0.540, 0.543]
    assert [T12[a]["f"] for a in range(2015, 2025)] == encargo


def test_biomasa_de_tabla12_reproduce_tabla11():
    # ENCARGO: diferencia menor a 0,07% en 2015-2024
    for a in range(2015, 2025):
        assert abs(m.biomasa_total(T12[a]["N"], P) / T11[a]["BT"] - 1) < 7e-4
        assert abs(m.biomasa_reproductiva(T12[a]["N"], P) / T11[a]["BR"] - 1) < 7e-4


def test_selectividad_recalculada_coincide_con_encargo():
    med, _, _ = m.estimar_selectividad(T12, CFG["biologia"]["M_anual"], 2005, 2023)
    assert np.allclose(med, CFG["selectividad"]["mediana_por_edad"][:5], atol=0.005)


def test_sin_pesca_solo_actua_M():
    N0 = T12[2020]["N"]
    N1, _, C = m.simular_anio(N0, P, f_anual=0.0, reparto_mensual=np.full(12, 1 / 12))
    assert np.allclose(N1, N0 * np.exp(-CFG["biologia"]["M_anual"]))
    assert C.sum() == 0


def test_supervivencia_anual_no_depende_del_reparto_mensual():
    N0 = T12[2020]["N"]
    parejo = m.simular_anio(N0, P, 0.5, np.full(12, 1 / 12))[0]
    perfil = np.array(CFG["pesca"]["perfil_historico_pct"]); perfil = perfil / perfil.sum()
    assert np.allclose(parejo, m.simular_anio(N0, P, 0.5, perfil)[0])


def test_baranov_pesca_exactamente_la_captura_pedida():
    objetivo = np.full(12, 370000 / 12)
    _, F, C = m.simular_anio(T12[2024]["N"], P, captura_mensual_t=objetivo)
    assert np.allclose(C, objetivo, rtol=1e-9)
    assert (F > 0).all()


def test_captura_imposible_da_error():
    with pytest.raises(ValueError):
        m.resolver_F_mes(T12[2024]["N"], 1e9, P, 0)


def test_envejecer_y_grupo_plus():
    N = np.arange(1.0, 8.0)
    assert np.allclose(m.envejecer(N, 99.0), [99, 1, 2, 3, 4, 5, 6 + 7])


def test_pesos_interpolados():
    pe, pj = P.peso_enero, P.peso_julio
    assert np.allclose(m.peso_en(0, pe, pj), pe)
    assert np.allclose(m.peso_en(6, pe, pj), pj)
    assert np.allclose(m.peso_en(12, pe, pj)[:6], pe[1:])


def test_reclutamiento_ar1_media_desvio_y_autocorrelacion():
    r = CFG["reclutamiento"]
    rec = m.ReclutamientoAR1.desde_config(CFG, np.random.default_rng(1))
    lnR = np.log([rec.siguiente() for _ in range(200_000)])
    assert np.exp(lnR).mean() == pytest.approx(r["media_miles"], rel=0.01)
    assert lnR.std() == pytest.approx(r["sigma"], rel=0.02)
    assert np.corrcoef(lnR[:-1], lnR[1:])[0, 1] == pytest.approx(r["rho"], abs=0.01)
