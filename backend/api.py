"""API HTTP del simulador (FastAPI).

Endpoints:
- GET  /health      chequeo de vida.
- POST /simular     una corrida con las grillas paso a paso (para animar).
- POST /montecarlo  muchas corridas de un modelo: percentiles y riesgo de colapso.
- POST /comparar    Monte Carlo de los modelos A, B y C con los mismos sorteos.

La documentación interactiva queda en /docs (Swagger).
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.contagio import MODELOS
from backend.montecarlo import PARAMETROS_POR_DEFECTO as D
from backend.montecarlo import corrida_individual, correr_monte_carlo

app = FastAPI(title="Simulador de cardumen", version="0.2.0")

# El frontend se sirve aparte (archivo local o http.server), así que habilitamos CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

Modelo = Literal["A", "B", "C"]


# ---------- Modelos de request ----------

class Parametros(BaseModel):
    """Parámetros de la simulación. Los que no se manden toman el valor por defecto."""

    r0: float = Field(D["r0"], ge=0, le=5, description="Tasa de crecimiento sin estrés.")
    p0: float = Field(D["p0"], ge=0, le=1, description="Población inicial (fracción de K).")
    F: float = Field(D["F"], ge=0, le=10, description="Esfuerzo de pesca.")
    estres_max: float = Field(D["estres_max"], ge=0, le=1, description="Estrés al final del horizonte.")
    w: float = Field(D["w"], ge=0, le=1, description="Cuánto afecta el estrés al crecimiento.")
    horizonte: int = Field(D["horizonte"], ge=1, le=500, description="Cantidad de pasos.")
    n_grilla: int = Field(D["n_grilla"], ge=2, le=50, description="Lado de la grilla de subgrupos.")
    p_inicial_disperso: float = Field(
        D["p_inicial_disperso"], ge=0, le=1, description="Probabilidad de arrancar disperso."
    )
    freq_lances: int = Field(
        D["freq_lances"], ge=0, le=500, description="Cada cuántos pasos hay lance (0 = nunca)."
    )
    semilla: int | None = Field(
        None, ge=0, description="Semilla para repetir resultados (vacío = al azar)."
    )


class PedidoSimular(Parametros):
    modelo: Modelo = Field(description="Modelo de contagio: A, B o C.")


class PedidoComparar(Parametros):
    n_corridas: int = Field(200, ge=1, le=2000, description="Cantidad de corridas por modelo.")


class PedidoMonteCarlo(PedidoComparar):
    modelo: Modelo = Field(description="Modelo de contagio: A, B o C.")


# ---------- Modelos de respuesta ----------

class RespuestaSimular(BaseModel):
    trayectoria: list[float] = Field(description="Población en cada paso (horizonte + 1 valores).")
    grillas: list[list[list[int]]] = Field(
        description="Grilla después de cada paso (0 = agrupado, 1 = disperso)."
    )
    fraccion_agrupada: list[float] = Field(description="Fracción agrupada en cada paso.")


class RespuestaMonteCarlo(BaseModel):
    modelo: Modelo
    p10: list[float]
    p50: list[float]
    p90: list[float]
    prob_colapso: float
    poblacion_final_promedio: float


# ---------- Endpoints ----------
# Son funciones normales (no async): FastAPI las corre en un thread aparte, así
# un cálculo pesado no bloquea al resto de los pedidos.

@app.get("/health")
def health() -> dict[str, str]:
    """Chequeo de vida: devuelve `{"status": "ok"}` si la API está andando."""
    return {"status": "ok"}


@app.post("/simular", response_model=RespuestaSimular)
def simular(pedido: PedidoSimular) -> dict:
    """Una corrida completa, con la grilla de cada paso para animar el cardumen."""
    datos = pedido.model_dump(exclude={"semilla"})
    return corrida_individual(
        **datos, rng=np.random.default_rng(pedido.semilla), devolver_grillas=True
    )


@app.post("/montecarlo", response_model=RespuestaMonteCarlo)
def montecarlo(pedido: PedidoMonteCarlo) -> dict:
    """Monte Carlo de un modelo: percentiles de población y probabilidad de colapso."""
    parametros = pedido.model_dump(exclude={"modelo", "n_corridas"})
    return correr_monte_carlo(parametros, pedido.modelo, pedido.n_corridas)


@app.post("/comparar", response_model=list[RespuestaMonteCarlo])
def comparar(pedido: PedidoComparar) -> list[dict]:
    """Monte Carlo de A, B y C con los mismos sorteos de r0, estrés y olas.

    Si no viene semilla se sortea una igual, y se usa la misma para los tres
    modelos: así la comparación es justa aunque cada llamada dé distinto.
    """
    parametros = pedido.model_dump(exclude={"n_corridas"})
    if parametros["semilla"] is None:
        parametros["semilla"] = int(np.random.SeedSequence().entropy % 2**32)
    return [correr_monte_carlo(parametros, m, pedido.n_corridas) for m in MODELOS]
