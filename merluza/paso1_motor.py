"""Paso 1: demostración del motor mensual con reclutamiento aleatorio AR(1).

Parte del vector de enero de 2024 (Tabla 12), aplica el f de 2024 (Tabla 11) repartido según el
perfil histórico de desembarques, y proyecta 10 años con 5 series de reclutamiento aleatorio.
Solo muestra que el motor funciona: NO es todavía la corrida de calendarios (paso 3).
Uso:  python paso1_motor.py
"""
import sys

import numpy as np

import motor as m

ANIO_BASE, N_ANIOS, N_SERIES = 2024, 10, 5


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    t11, t12 = m.leer_tabla11(cfg), m.leer_tabla12(cfg)
    p = m.Parametros.desde_config(cfg)
    perfil = np.array(cfg["pesca"]["perfil_historico_pct"]) / sum(cfg["pesca"]["perfil_historico_pct"])
    f = t12[ANIO_BASE]["f"]
    anios = list(range(ANIO_BASE, ANIO_BASE + N_ANIOS))
    rng = np.random.default_rng(cfg["simulacion"]["semilla"])
    print(f"Proyección desde enero {ANIO_BASE}, f = {f} todos los años, R aleatorio AR(1)\n")
    print("serie | " + " | ".join(str(a) for a in anios))
    for s in range(N_SERIES):
        rec = m.ReclutamientoAR1.desde_config(cfg, rng, ln_R_previo=np.log(t11[ANIO_BASE]["R"]))
        res = m.proyectar(t12[ANIO_BASE]["N"], p, anios, reclutas=lambda _a: rec.siguiente(),
                          f_por_anio={a: f for a in anios}, reparto_mensual=perfil)
        print(f"BR {s + 1} (mil t) | " + " | ".join(f"{r['BR'] / 1000:.0f}" for r in res))


if __name__ == "__main__":
    main()
