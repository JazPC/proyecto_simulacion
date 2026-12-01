# Simulador de cardumen

Proyecto de la materia Simulación. Modela una población de peces sometida a
pesca y estrés ambiental, combinando:

- **Dinámica de Sistemas** (Cap. 7): crecimiento logístico con pesca (`backend/motor.py`).
- **Cadenas de Markov con vecinos** (Cap. 6): contagio de comportamiento
  agrupado/disperso en una grilla, que cambia cuán fácil es pescar (`backend/contagio.py`).
- **Monte Carlo** (Cap. 3/4): muchas corridas aleatorias para estimar el riesgo de
  colapso (`backend/montecarlo.py`).

El backend es una API en FastAPI y el frontend es HTML + JS plano que la consume.

## Estructura

```
backend/    motor.py, contagio.py, montecarlo.py, api.py
frontend/   index.html, app.js, charts.js
docs/       documentación del proyecto
```

## Instalación

Requiere Python 3.10 o superior.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

## Cómo correrlo

Desde la raíz del repo:

```bash
python -m uvicorn backend.api:app --reload
```

En Windows también se puede levantar la API haciendo doble clic en `iniciar_api.bat`,
como alternativa al comando manual.

- Chequeo de vida: <http://localhost:8000/health> → `{"status":"ok"}`
- Documentación interactiva (Swagger): <http://localhost:8000/docs>

## Cómo abrir el frontend

Con la API corriendo, en otra terminal:

```bash
python -m http.server 5500 --directory frontend
```

y abrí <http://localhost:5500>. También se puede abrir `frontend/index.html`
directamente con doble clic. La página muestra "API conectada ✔" si encuentra
el backend.
