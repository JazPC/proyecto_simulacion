"""Calendarios de pesca: fracción del cupo anual que se pesca cada mes (12 valores que suman 1).

Definiciones (ENCARGO, sección "Cupo y calendarios"):
  parejo               1/12 por mes.
  historico            perfil mensual de desembarques zona S 41.
  concentrado_sep_nov  60% en sep-nov con la forma histórica entre esos meses,
                       40% en los otros nueve meses también con la forma histórica.
  evitando_dic_ene     perfil histórico con dic y ene en cero, reescalado a 100%.
"""
from __future__ import annotations

import numpy as np

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
ETIQUETAS = {"parejo": "Parejo", "historico": "Histórico",
             "concentrado_sep_nov": "Concentrado sep-nov", "evitando_dic_ene": "Evitando dic-ene"}


def _mascara(meses_1a12) -> np.ndarray:
    m = np.zeros(12, bool)
    m[np.asarray(meses_1a12) - 1] = True
    return m


def construir(nombre: str, cfg: dict) -> np.ndarray:
    perfil = np.asarray(cfg["pesca"]["perfil_historico_pct"], float)
    perfil = perfil / perfil.sum()
    c = cfg["calendarios"]
    if nombre == "parejo":
        return np.full(12, 1 / 12)
    if nombre == "historico":
        return perfil
    if nombre == "concentrado_sep_nov":
        dentro = _mascara(c["concentrado_meses"])
        frac = c["concentrado_fraccion"]
        out = np.zeros(12)
        out[dentro] = frac * perfil[dentro] / perfil[dentro].sum()
        out[~dentro] = (1 - frac) * perfil[~dentro] / perfil[~dentro].sum()
        return out
    if nombre == "evitando_dic_ene":
        out = np.where(_mascara(c["evitar_meses"]), 0.0, perfil)
        return out / out.sum()
    raise ValueError(f"calendario desconocido: {nombre}")


def todos(cfg: dict) -> dict[str, np.ndarray]:
    return {n: construir(n, cfg) for n in cfg["calendarios"]["nombres"]}


def cupos(cfg: dict) -> dict[str, float]:
    """Cupo base y cupo +20%, en toneladas efectivamente pescadas."""
    c = cfg["cupo"]
    base = c["base_t"] * c["fraccion_pescada"]
    return {"base": base, "mas20": base * (1 + c["incremento_pct"] / 100)}
