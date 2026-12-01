"""Motor poblacional (Cap. 7 — Dinámica de Sistemas).

Modelo logístico con pesca, normalizado: la capacidad de carga K vale 1.0,
así que la población se expresa como fracción de K (0 = extinta, 1 = llena).

    dP/dt = r_ef * P * (1 - P) - q * F * P

donde r_ef es la tasa de crecimiento afectada por el estrés ambiental y q la
capturabilidad, que depende de qué tan agrupado está el cardumen.
"""

from __future__ import annotations

from collections.abc import Sequence

Q_DISPERSO: float = 0.5
"""Capturabilidad cuando todo el cardumen está disperso (más difícil de pescar)."""

Q_AGRUPADO: float = 1.0
"""Capturabilidad cuando todo el cardumen está agrupado (fácil de pescar)."""


def r_efectivo(r0: float, estres: float, w: float) -> float:
    """Tasa de crecimiento efectiva bajo estrés ambiental.

    Args:
        r0: tasa de crecimiento intrínseca sin estrés (por paso de tiempo).
        estres: intensidad del estrés ambiental, entre 0 (nada) y 1 (máximo).
        w: peso del estrés; cuánto le "pega" el estrés al crecimiento (0 a 1).

    Returns:
        r0 reducida linealmente por el estrés, nunca negativa.
    """
    return max(0.0, r0 * (1.0 - w * estres))


def capturabilidad(fraccion_agrupado: float) -> float:
    """Capturabilidad q según la fracción del cardumen que está agrupada.

    Un cardumen agrupado es más fácil de pescar con una sola red, así que q
    interpola linealmente entre Q_DISPERSO y Q_AGRUPADO.

    Args:
        fraccion_agrupado: fracción de subgrupos agrupados, entre 0 y 1.

    Returns:
        La capturabilidad q.
    """
    f = min(1.0, max(0.0, fraccion_agrupado))
    return Q_DISPERSO + (Q_AGRUPADO - Q_DISPERSO) * f


def paso_euler(p: float, r: float, F: float, q: float, dt: float = 1.0) -> float:
    """Avanza un paso del modelo logístico con pesca usando Euler explícito.

    Args:
        p: población actual como fracción de K.
        r: tasa de crecimiento efectiva (ver `r_efectivo`).
        F: esfuerzo de pesca.
        q: capturabilidad (ver `capturabilidad`).
        dt: tamaño del paso de tiempo.

    Returns:
        La población en el paso siguiente, recortada a 0 si da negativa.
    """
    dp = r * p * (1.0 - p) - q * F * p
    return max(0.0, p + dt * dp)


def simular(
    r0: float,
    p0: float,
    F: float,
    estres_max: float,
    w: float,
    horizonte: int,
    fraccion_agrupado: float | Sequence[float] = 1.0,
    dt: float = 1.0,
) -> list[float]:
    """Corre la simulación completa y devuelve cómo evoluciona la población.

    En cada paso t (de 0 a horizonte-1) el estrés va creciendo de a poco:
    arranca en 0 y se acerca a `estres_max` al final, como el cambio climático,
    que empeora con el tiempo en vez de pegar parejo desde el principio.

    Args:
        r0: qué tan rápido se reproducen los peces cuando no hay estrés.
        p0: población inicial, como fracción de la capacidad de carga (1.0 = lleno).
        F: cuánto se pesca (esfuerzo de pesca). 0 = no se pesca nada.
        estres_max: el estrés ambiental al que se llega al final (0 a 1).
        w: cuánto le afecta el estrés al crecimiento (0 = nada, 1 = mucho).
        horizonte: cantidad de pasos de tiempo a simular.
        fraccion_agrupado: qué parte del cardumen está agrupada (0 a 1). Puede ser
            un número fijo para toda la corrida, o una lista con un valor por paso
            (largo = horizonte), que es lo que va a dar la capa de contagio.
        dt: tamaño de cada paso de tiempo.

    Returns:
        La trayectoria de población: horizonte + 1 valores, empezando por p0.

    Raises:
        ValueError: si horizonte es negativo o la lista de fracciones no tiene
            un valor por paso.
    """
    if horizonte < 0:
        raise ValueError("horizonte no puede ser negativo")
    if isinstance(fraccion_agrupado, (int, float)):
        fracciones: Sequence[float] = [float(fraccion_agrupado)] * horizonte
    else:
        fracciones = fraccion_agrupado
        if len(fracciones) != horizonte:
            raise ValueError(
                f"fraccion_agrupado tiene {len(fracciones)} valores, se esperaban {horizonte}"
            )

    trayectoria = [p0]
    p = p0
    for t in range(horizonte):
        estres_efectivo = estres_max * (t / horizonte)
        r = r_efectivo(r0, estres_efectivo, w)
        q = capturabilidad(fracciones[t])
        p = paso_euler(p, r, F, q, dt)
        trayectoria.append(p)
    return trayectoria
