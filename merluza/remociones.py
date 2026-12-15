"""Remoción total de cada mes = desembarque argentino (cupo x fracción pescada x calendario)
+ otras remociones (otros países, descarte, captura incidental de langostino), que no dependen
del cupo. Las dos se pescan con la misma selectividad (Baranov sobre el total)."""
from __future__ import annotations

import numpy as np

import motor as m


def leer_composicion(cfg) -> dict[int, dict]:
    return {int(r["anio"]): {k: float(v) for k, v in r.items() if k != "anio"}
            for r in m.leer_csv(m.ruta_dato(cfg, "composicion"))}


def otras_remociones_base(cfg) -> float:
    """Promedio de las remociones fuera del desembarque argentino en los años de config."""
    comp = leer_composicion(cfg)
    a0, a1 = cfg["otras_remociones"]["anios_promedio"]
    return float(np.mean([comp[a]["remociones_fuera_del_desembarque_argentino_t"]
                          for a in range(a0, a1 + 1)]))


def reparto_otras(cfg) -> np.ndarray:
    if cfg["otras_remociones"]["reparto"] == "parejo":
        return np.full(12, 1 / 12)
    raise ValueError(f"reparto desconocido: {cfg['otras_remociones']['reparto']}")


def cupo_del_anio(cfg, anio: int, cupo_horizonte_t: float) -> tuple[float, float]:
    """(cupo, fracción pescada) de un año: los reales en 2024-2025, el del escenario después."""
    c = cfg["cupo"]
    if str(anio) in c["historicos_t"]:
        return c["historicos_t"][str(anio)], c["fraccion_pescada_historica"][str(anio)]
    return cupo_horizonte_t, c["fraccion_pescada"]


def remocion_mensual(cfg, anio, calendario, cupo_horizonte_t, otras_anual_t):
    """Devuelve (desembarque argentino por mes, otras remociones por mes), en toneladas."""
    cupo, frac = cupo_del_anio(cfg, anio, cupo_horizonte_t)
    return cupo * frac * np.asarray(calendario), otras_anual_t * reparto_otras(cfg)
