"""Monte Carlo (Cap. 3/4 — riesgo de colapso).

Junta el motor poblacional con la capa de contagio y repite la simulación muchas
veces con parámetros aleatorizados, para estimar qué tan probable es que la
población colapse y cuánto varía su trayectoria.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from backend import contagio, motor

DECAIMIENTO_AMENAZA: float = 0.55
"""Después de un lance, la amenaza se multiplica por esto en cada paso (cae ~45 %)."""
AMENAZA_MINIMA: float = 0.01
"""Por debajo de este valor la amenaza se considera 0."""
AMENAZA_OLA: float = 0.8
"""Amenaza que fuerza una ola de calor."""

PROB_OLA: float = 0.08
"""Probabilidad de que en un paso haya una ola de calor."""
RUIDO_R0: float = 0.2
"""Variación máxima de r0 entre corridas (±20 %)."""
RUIDO_ESTRES: float = 0.3
"""Variación máxima de estres_max entre corridas (±30 %)."""
UMBRAL_COLAPSO: float = 0.2
"""Población (fracción de K) por debajo de la cual se considera colapso."""

PARAMETROS_POR_DEFECTO: dict[str, Any] = {
    "r0": 0.5,
    "p0": 0.8,
    "F": 0.2,
    "estres_max": 0.5,
    "w": 0.5,
    "horizonte": 60,
    "n_grilla": 20,
    "p_inicial_disperso": 0.2,
    "freq_lances": 6,
}


def corrida_individual(
    r0: float,
    p0: float,
    F: float,
    estres_max: float,
    w: float,
    horizonte: int,
    modelo: str,
    n_grilla: int,
    p_inicial_disperso: float,
    freq_lances: int,
    rng: np.random.Generator,
    olas: Sequence[bool] | None = None,
    devolver_grillas: bool = False,
) -> list[float] | dict[str, Any]:
    """Una simulación completa: contagio en la grilla + motor poblacional.

    En cada paso se calcula la amenaza de pesca: vale 1.0 cuando hay lance
    (cada `freq_lances` pasos, empezando por el paso 0) y después va cayendo
    ~45 % por paso hasta volverse 0. Si en ese paso hay ola de calor, la
    amenaza sube al menos a AMENAZA_OLA. Con esa amenaza se avanza la grilla y
    se guarda la fracción agrupada, que después usa el motor para la pesca.

    Args:
        r0, p0, F, estres_max, w, horizonte: igual que en `motor.simular`.
        modelo: modelo de contagio, "A", "B" o "C".
        n_grilla: lado de la grilla de subgrupos.
        p_inicial_disperso: probabilidad de que cada subgrupo arranque disperso.
        freq_lances: cada cuántos pasos hay un lance de pesca (0 = nunca).
        rng: generador aleatorio para la grilla.
        olas: un booleano por paso indicando si hay ola de calor (None = ninguna).
        devolver_grillas: si es True, devuelve también las grillas y las
            fracciones agrupadas de cada paso (para animar en el frontend).

    Returns:
        Si devolver_grillas es False: la trayectoria de población (horizonte + 1
        valores, empezando por p0).
        Si es True: un diccionario con
        - "trayectoria": lo mismo que arriba.
        - "grillas": horizonte grillas, la de después de cada paso, como listas
          de listas de 0/1 (0 = agrupado, 1 = disperso).
        - "fraccion_agrupada": horizonte valores, uno por grilla.
    """
    if olas is not None and len(olas) != horizonte:
        raise ValueError(f"olas tiene {len(olas)} valores, se esperaban {horizonte}")
    olas_lote = np.zeros((1, horizonte), dtype=bool) if olas is None else np.array([olas], dtype=bool)

    fracciones_lote, grillas_lote = _fracciones_en_lote(
        modelo, n_grilla, p_inicial_disperso, freq_lances, olas_lote, rng,
        guardar_grillas=devolver_grillas,
    )
    fracciones = fracciones_lote[0].tolist()
    trayectoria = motor.simular(r0, p0, F, estres_max, w, horizonte, fracciones)
    if not devolver_grillas:
        return trayectoria
    return {
        "trayectoria": trayectoria,
        "grillas": [g[0].tolist() for g in grillas_lote],
        "fraccion_agrupada": fracciones,
    }


def _fracciones_en_lote(
    modelo: str,
    n_grilla: int,
    p_inicial_disperso: float,
    freq_lances: int,
    olas: np.ndarray,
    rng: np.random.Generator,
    guardar_grillas: bool = False,
) -> tuple[np.ndarray, list[np.ndarray]]:
    """Corre la capa de contagio para k corridas a la vez.

    Avanzar las k grillas juntas como un array (k, n, n) es mucho más rápido que
    hacerlo una por una en un loop de Python.

    Args:
        olas: matriz booleana (k, horizonte): si hay ola de calor en cada paso.
        guardar_grillas: si es True, guarda el lote de grillas de cada paso.

    Returns:
        - Matriz (k, horizonte) con la fracción agrupada de cada corrida en cada paso.
        - Lista con el lote (k, n, n) de grillas después de cada paso (vacía si
          guardar_grillas es False).
    """
    k, horizonte = olas.shape
    grillas = (rng.random((k, n_grilla, n_grilla)) < p_inicial_disperso).astype(np.int8)
    fracciones = np.empty((k, horizonte))
    historial: list[np.ndarray] = []
    amenaza = np.zeros(k)
    for t in range(horizonte):
        if freq_lances > 0 and t % freq_lances == 0:
            amenaza[:] = 1.0
        amenaza = np.where(olas[:, t], np.maximum(amenaza, AMENAZA_OLA), amenaza)
        grillas = contagio.paso_grilla(grillas, modelo, amenaza, rng)
        fracciones[:, t] = contagio.fraccion_agrupada_lote(grillas)
        if guardar_grillas:
            historial.append(grillas)  # paso_grilla crea un array nuevo, no hace falta copiar
        amenaza = amenaza * DECAIMIENTO_AMENAZA
        amenaza[amenaza < AMENAZA_MINIMA] = 0.0
    return fracciones, historial


def correr_monte_carlo(
    parametros: dict[str, Any], modelo: str, n_corridas: int
) -> dict[str, Any]:
    """Repite la simulación n_corridas veces con parámetros aleatorizados.

    En cada corrida:
    - r0 se multiplica por un factor normal de media 1 y desvío 0.1, recortado
      a ±20 %.
    - estres_max se multiplica por un factor normal de media 1 y desvío 0.15,
      recortado a ±30 % (y después a [0, 1]).
    - En cada paso hay 8 % de probabilidad de ola de calor.

    Si `parametros` trae "semilla", los sorteos de r0, estrés y olas salen
    iguales para cualquier modelo (números aleatorios comunes): así la
    comparación A/B/C refleja el modelo y no la suerte de cada uno.

    Args:
        parametros: los de `corrida_individual` (los que falten toman el valor de
            PARAMETROS_POR_DEFECTO), más "semilla" opcional.
        modelo: "A", "B" o "C".
        n_corridas: cantidad de corridas.

    Returns:
        Diccionario con:
        - "modelo"
        - "p10", "p50", "p90": percentiles de población en cada paso (listas
          de horizonte + 1 valores).
        - "prob_colapso": fracción de corridas donde la población bajó de 0.2
          en algún momento.
        - "poblacion_final_promedio"
    """
    if modelo not in contagio.MODELOS:
        raise ValueError(f"modelo desconocido: {modelo!r} (tiene que ser A, B o C)")
    if n_corridas <= 0:
        raise ValueError("n_corridas tiene que ser positivo")

    p = {**PARAMETROS_POR_DEFECTO, **parametros}
    semilla = p.pop("semilla", None)
    horizonte = int(p["horizonte"])

    # Dos flujos aleatorios independientes: uno para los sorteos de parámetros
    # (compartido entre modelos) y otro para la grilla.
    flujo_param, flujo_grilla = np.random.SeedSequence(semilla).spawn(2)
    rng_param = np.random.default_rng(flujo_param)
    rng_grilla = np.random.default_rng(flujo_grilla)

    factores_r0 = np.clip(
        rng_param.normal(1.0, RUIDO_R0 / 2, n_corridas), 1 - RUIDO_R0, 1 + RUIDO_R0
    )
    factores_estres = np.clip(
        rng_param.normal(1.0, RUIDO_ESTRES / 2, n_corridas), 1 - RUIDO_ESTRES, 1 + RUIDO_ESTRES
    )
    olas = rng_param.random((n_corridas, horizonte)) < PROB_OLA

    # Equivale a llamar corrida_individual n_corridas veces, pero con todas las
    # grillas avanzando juntas (si no, B y C no entran en el tiempo pedido).
    fracciones, _ = _fracciones_en_lote(
        modelo,
        int(p["n_grilla"]),
        p["p_inicial_disperso"],
        int(p["freq_lances"]),
        olas,
        rng_grilla,
    )
    trayectorias = np.empty((n_corridas, horizonte + 1))
    for k in range(n_corridas):
        trayectorias[k] = motor.simular(
            r0=p["r0"] * factores_r0[k],
            p0=p["p0"],
            F=p["F"],
            estres_max=min(1.0, p["estres_max"] * factores_estres[k]),
            w=p["w"],
            horizonte=horizonte,
            fraccion_agrupado=fracciones[k].tolist(),
        )

    p10, p50, p90 = np.percentile(trayectorias, [10, 50, 90], axis=0)
    colapso = (trayectorias < UMBRAL_COLAPSO).any(axis=1)
    return {
        "modelo": modelo,
        "p10": p10.tolist(),
        "p50": p50.tolist(),
        "p90": p90.tolist(),
        "prob_colapso": float(colapso.mean()),
        "poblacion_final_promedio": float(trayectorias[:, -1].mean()),
    }
