"""API HTTP del simulador (FastAPI).

Por ahora solo expone `/health`; los endpoints de simulación llegan en la issue #6.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Simulador de cardumen", version="0.1.0")

# El frontend se sirve aparte (archivo local o http.server), así que habilitamos CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    """Chequeo de vida: devuelve `{"status": "ok"}` si la API está andando."""
    return {"status": "ok"}
