"""Capa de contagio de comportamiento (Cap. 6 — cadenas de Markov con vecinos).

El cardumen se representa como una grilla N×N de subgrupos. Cada celda está en
uno de dos estados:

    AGRUPADO = 0   (cardumen compacto: fácil de pescar)
    DISPERSO = 1   (cardumen desarmado: difícil de pescar)

En cada paso, cada celda cambia de estado con una probabilidad que depende solo
del estado actual de la grilla (propiedad de Markov): su propio estado, la
fracción de vecinos dispersos y la amenaza de pesca. La fracción agrupada que
resulta alimenta la capturabilidad del motor poblacional.

Tres modelos para comparar:

- A: sin contagio. Cada celda reacciona sola a la amenaza.
- B: contagio por mayoría. Mezcla la reacción individual con copiar lo que hace
  la mayoría de los vecinos (umbral del 50 %).
- C: contagio ponderado. La probabilidad de dispersarse es una sigmoide que
  suma el peso de los vecinos, la amenaza y la inercia del estado propio.
"""

from __future__ import annotations

import numpy as np

AGRUPADO: int = 0
DISPERSO: int = 1

MODELOS: tuple[str, ...] = ("A", "B", "C")

# Modelo A: reacción individual
P_DISPERSAR_BASE: float = 0.05
"""Probabilidad de que un grupo agrupado se disperse sin amenaza (ruido)."""
P_DISPERSAR_AMENAZA: float = 0.6
"""Cuánto suma la amenaza máxima a la probabilidad de dispersarse."""
P_REAGRUPAR_BASE: float = 0.3
"""Probabilidad de que un grupo disperso se reagrupe sin amenaza."""
P_REAGRUPAR_MIN: float = 0.02
"""Probabilidad mínima de reagruparse, incluso con amenaza máxima."""

# Modelo B: contagio por mayoría
PESO_MAYORIA: float = 0.5
"""Qué parte de la decisión se toma copiando a la mayoría (el resto es reacción individual)."""
UMBRAL_MAYORIA: float = 0.5
"""Fracción de vecinos dispersos por encima de la cual "la mayoría" está dispersa."""

# Modelo C: sigmoide
BETA_VECINOS: float = 4.0
"""Peso de la fracción de vecinos dispersos."""
BETA_AMENAZA: float = 8.0
"""Peso de la amenaza de pesca."""
BETA_INERCIA: float = 1.0
"""Tendencia a quedarse en el estado actual."""


def nueva_grilla(
    n: int, p_inicial_disperso: float, rng: np.random.Generator | None = None
) -> np.ndarray:
    """Crea una grilla N×N donde cada celda arranca dispersa con cierta probabilidad.

    Args:
        n: lado de la grilla (cantidad de subgrupos = n²).
        p_inicial_disperso: probabilidad de que cada celda arranque dispersa (0 a 1).
        rng: generador aleatorio; si no se pasa se crea uno nuevo.

    Returns:
        Matriz n×n de enteros (0 = agrupado, 1 = disperso).
    """
    if n <= 0:
        raise ValueError("n tiene que ser positivo")
    rng = rng if rng is not None else np.random.default_rng()
    return (rng.random((n, n)) < p_inicial_disperso).astype(np.int8)


def _vecinos_dispersos(grilla: np.ndarray) -> np.ndarray:
    """Fracción de vecinos dispersos para todas las celdas a la vez.

    Vecindad de Moore (8 vecinos) con bordes circulares: la grilla se "envuelve"
    como un toro, así ninguna celda tiene menos vecinos que otra. Acepta también
    un lote de grillas con forma (k, n, n): opera sobre los dos últimos ejes.
    """
    total = np.zeros(grilla.shape, dtype=np.int16)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            if di == 0 and dj == 0:
                continue
            total += np.roll(grilla, (di, dj), axis=(-2, -1))
    return total / 8.0


def fraccion_vecinos_dispersos(grilla: np.ndarray, i: int, j: int) -> float:
    """Fracción de los 8 vecinos de la celda (i, j) que están dispersos.

    Vecindad de Moore con bordes circulares (la fila -1 es la última, etc.).
    """
    n_filas, n_cols = grilla.shape
    total = 0
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            if di == 0 and dj == 0:
                continue
            total += int(grilla[(i + di) % n_filas, (j + dj) % n_cols])
    return total / 8.0


def _prob_individual(grilla: np.ndarray, amenaza: float | np.ndarray) -> np.ndarray:
    """Modelo A: probabilidad de estar disperso en el paso siguiente, sin mirar vecinos."""
    p_dispersar = P_DISPERSAR_BASE + P_DISPERSAR_AMENAZA * amenaza
    p_reagrupar = P_REAGRUPAR_MIN + (P_REAGRUPAR_BASE - P_REAGRUPAR_MIN) * (1.0 - amenaza)
    return np.where(grilla == DISPERSO, 1.0 - p_reagrupar, p_dispersar)


def _prob_mayoria(grilla: np.ndarray, amenaza: float | np.ndarray) -> np.ndarray:
    """Modelo B: mezcla la reacción individual con copiar a la mayoría de los vecinos."""
    f = _vecinos_dispersos(grilla)
    # Si hay empate exacto, la celda "copia" su propio estado.
    mayoria = np.where(
        f > UMBRAL_MAYORIA, 1.0, np.where(f < UMBRAL_MAYORIA, 0.0, grilla.astype(float))
    )
    return (1.0 - PESO_MAYORIA) * _prob_individual(grilla, amenaza) + PESO_MAYORIA * mayoria


def _prob_sigmoide(grilla: np.ndarray, amenaza: float | np.ndarray) -> np.ndarray:
    """Modelo C: sigmoide de vecinos + amenaza + inercia, centrada en 0.5."""
    f = _vecinos_dispersos(grilla)
    z = (
        BETA_VECINOS * (f - 0.5)
        + BETA_AMENAZA * (amenaza - 0.5)
        + BETA_INERCIA * (grilla - 0.5)
    )
    return 1.0 / (1.0 + np.exp(-z))


def paso_grilla(
    grilla: np.ndarray,
    modelo: str,
    amenaza: float | np.ndarray,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Avanza un paso de la cadena de Markov: todas las celdas se actualizan a la vez.

    Args:
        grilla: estado actual (0 = agrupado, 1 = disperso). También puede ser un
            lote de grillas con forma (k, n, n), que se avanzan todas juntas.
        modelo: "A" (sin contagio), "B" (mayoría) o "C" (sigmoide ponderada).
        amenaza: intensidad de la amenaza de pesca, entre 0 y 1. Con un lote
            puede ser un array de k valores, uno por grilla.
        rng: generador aleatorio; si no se pasa se crea uno nuevo.

    Returns:
        La grilla nueva (la original no se modifica).
    """
    amenaza = np.clip(amenaza, 0.0, 1.0)
    if amenaza.ndim == 1:
        amenaza = amenaza[:, None, None]  # una amenaza por grilla del lote
    if modelo == "A":
        p = _prob_individual(grilla, amenaza)
    elif modelo == "B":
        p = _prob_mayoria(grilla, amenaza)
    elif modelo == "C":
        p = _prob_sigmoide(grilla, amenaza)
    else:
        raise ValueError(f"modelo desconocido: {modelo!r} (tiene que ser A, B o C)")
    rng = rng if rng is not None else np.random.default_rng()
    return (rng.random(grilla.shape) < p).astype(np.int8)


def fraccion_agrupada(grilla: np.ndarray) -> float:
    """Fracción de celdas agrupadas (lo que usa `motor.capturabilidad`)."""
    return float(np.mean(grilla == AGRUPADO))


def fraccion_agrupada_lote(grillas: np.ndarray) -> np.ndarray:
    """Como `fraccion_agrupada`, pero para un lote (k, n, n): devuelve k valores."""
    return np.mean(grillas == AGRUPADO, axis=(-2, -1))
