"""API para el modo "Recalcular" de la página de merluza.

Corre el mismo Monte Carlo que exportar_web.py (mismas funciones, misma semilla) con valores libres:
cupo del horizonte, otras remociones y agrupamiento. Devuelve los cuatro calendarios con el mismo
formato que datos_web.json, para que la página los dibuje igual.

Arranque:  iniciar_api_merluza.bat   (o: python -m uvicorn api:app --port 8001, desde esta carpeta)
"""
from __future__ import annotations

import time
from functools import lru_cache

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import exportar_web as ex

app = FastAPI(title="Merluza: recalcular escenarios")
# La página se abre con doble clic (origen "null"), así que se permite cualquier origen.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

CFG = ex.m.cargar_config()


@lru_cache(maxsize=4)
def contexto(n_rep: int) -> ex.Contexto:
    return ex.Contexto(CFG, n_rep)


class Pedido(BaseModel):
    cupo_miles_t: float = Field(370, gt=0, le=1000, description="Cupo del horizonte 2026-2035, miles de t")
    otras_t: float = Field(225884, ge=0, le=1_000_000, description="Otras remociones por año, t")
    multiplicador: float = Field(1.0, ge=1.0, le=5.0, description="Capturabilidad nov-abr (SUPUESTO)")
    forma: str = Field("todas", pattern="^(todas|desovantes)$")
    repeticiones: int = Field(CFG["web"]["repeticiones_api"], ge=10, le=1000)


@app.get("/salud")
def salud():
    return {"ok": True, "repeticiones_por_defecto": CFG["web"]["repeticiones_api"],
            "semilla": CFG["montecarlo"]["semilla"]}


@app.post("/recalcular")
def recalcular(pedido: Pedido):
    t0 = time.perf_counter()
    ctx = contexto(pedido.repeticiones)
    res = ex.escenario_libre(ctx, pedido.cupo_miles_t * 1000, pedido.otras_t, pedido.forma, pedido.multiplicador)
    return {"pedido": pedido.model_dump(), "repeticiones": pedido.repeticiones,
            "segundos": round(time.perf_counter() - t0, 2), "anios_enero": ctx.anios_enero,
            "resultados": res}
