# Simulación de la merluza común: ¿en qué meses conviene pescar el cupo?

Proyecto de la materia Simulación. Modela el stock sur de 41° S de la merluza común (*Merluccius hubbsi*)
mes a mes y compara calendarios de pesca del cupo anual con un Monte Carlo.

**Pregunta central:** ¿en qué meses conviene pescar el cupo anual para ganar más sin que la biomasa
reproductiva caiga por debajo de 600.000 t?

Se comparan cuatro calendarios (parejo, histórico, concentrado en septiembre-noviembre y evitando
diciembre-enero) con el cupo 2026 (370.000 t) y con el cupo +20 %, en 2026-2035, con 1.000 repeticiones
y los mismos números aleatorios para todos los calendarios. Los resultados, con su fuente archivo por
archivo, están en [`merluza/RESULTADOS.md`](merluza/RESULTADOS.md).

> La versión anterior del repo (simulador de cardumen genérico, `backend/` y `frontend/`) quedó en la
> etiqueta **`cardumen-v1`**: `git checkout cardumen-v1`.

## Qué hay en cada carpeta

```
merluza/                      el proyecto
  config.toml                 todos los parámetros, cada uno con su fuente o la marca SUPUESTO
  motor.py, calendarios.py,   motor mensual por edad, calendarios de pesca, otras remociones
  remociones.py
  paso1_motor.py ... paso7_informe.py    un script por etapa (ver "Cómo correr el modelo")
  informe_agrupamiento.py     informe del agrupamiento al desovar (salidas/agrupamiento.md)
  test_*.py                   tests
  datos/                      datos de entrada (CSV, ver "De dónde salen los datos")
  salidas/                    lo que generan los pasos: CSV, tablas en Markdown y gráficos
  figuras_informe/            figuras PNG y capturas de la página para el informe y las diapositivas
  RESULTADOS.md               tabla maestra, supuestos, parámetros y validación
  ENCARGO_modelo_merluza.md   el encargo: datos, fuentes y supuestos pedidos
  web/                        la página (index.html), la API opcional y su exportador
docs/                         documentación y diapositivas de referencia
requirements.txt              dependencias de Python
```

## Instalación

Requiere Python 3.11 o superior.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

## Cómo correr el modelo

Todo se corre desde `merluza/`. Los resultados ya están guardados en `salidas/`, así que solo hace falta
volver a correr si cambia el modelo o `config.toml`. El orden importa: cada paso usa lo anterior.

```bash
cd merluza
python paso1_motor.py                 # demostración del motor mensual con reclutamiento aleatorio
python paso2_validacion.py            # biomasa del modelo contra INIDEP 2015-2024
python paso2b_validacion_captura.py   # captura del modelo contra la Tabla 9 del INIDEP
python paso3_calendarios.py           # los cuatro calendarios, toneladas por mes
python paso4_otras_remociones.py      # otras remociones: valor base y escenarios
python paso5_montecarlo.py            # Monte Carlo, 1.000 repeticiones (unos 30 s); --reps N para cambiarlo
python comparacion_inidep.py          # riesgo con el criterio del INIDEP (2029 y 2033): salidas/comparacion_inidep.md
python paso6_agrupamiento.py          # agrupamiento al desovar (unos 2 min)
python web/exportar_web.py            # datos de la página (unos 5 min)
python informe_agrupamiento.py        # salidas/agrupamiento.md (usa el paso 6 y los datos de la página)
python paso7_informe.py               # figuras_informe/, tabla maestra y RESULTADOS.md (no simula)
python -m pytest                      # todos los tests
```

Las capturas de la página (`figuras_informe/captura_*.png`) se hacen con `python web/capturas_pagina.py`,
que necesita `pip install playwright` aparte.

## Cómo abrir la página

Doble clic en `merluza/web/index.html`. No hace falta servidor ni conexión a la API: los resultados
precalculados vienen en `merluza/web/datos_web.js`. La página muestra el mapa animado mes a mes, el
abanico de biomasa reproductiva, la probabilidad de caer bajo el umbral, el margen, los colapsos de pesca
(repeticiones en las que no se pudo pescar el total) y el
gráfico de margen contra riesgo, para cada calendario y escenario. (Las tipografías se cargan de Google
Fonts; sin conexión se usan las del sistema.)

## API opcional para "Recalcular"

La página tiene un botón para correr el Monte Carlo con valores libres (cupo, otras remociones y
agrupamiento). Para usarlo hay que encender la API local:

- En Windows: doble clic en `merluza/web/iniciar_api_merluza.bat`.
- En cualquier sistema, desde `merluza/web`: `python -m uvicorn api:app --port 8001`.

La API queda en <http://localhost:8001> y la página la detecta sola y habilita el botón. Sin la API la
página funciona igual con los resultados precalculados.

## De dónde salen los datos

| Archivo en `merluza/datos/` | Fuente |
|---|---|
| `tabla11_efectivo_sur.csv` | INIDEP, Informe Técnico Oficial 047/25, Tabla 11: biomasa total y reproductiva, reclutamiento y f, 1986-2024 |
| `tabla12_numeros_edad_y_F.csv` | INIDEP ITO 047/25, Tabla 12: números por edad, 1986-2024 |
| `tabla9_captura_por_edad.csv` | INIDEP ITO 047/25, Tabla 9: captura total por edad, 2005-2024 |
| `captura_total_composicion.csv` | INIDEP ITO 047/25, Tablas 1, 4, 5 y 9: desembarque argentino, otros países, descarte e incidental de langostino |
| `desembarques_mensuales_merluza.csv` | MAGyP, desembarques mensuales por zona |

Otros valores (en `config.toml`): mortalidad natural y madurez de ITO 047/25 Tabla 6; pesos por edad de
Renzi y Santos (2018), INIDEP Informe de Investigación 012/18; cupo 2026 de la Resolución CFP 16/2025;
precios de exportación de MAGyP con datos del INDEC.

## Supuestos

La lista completa, con la fuente de cada uno o la marca "SUPUESTO sin fuente", está en
[`merluza/RESULTADOS.md`](merluza/RESULTADOS.md#supuestos). Los principales:

- Selectividad logística estimada por cálculo propio con las Tablas 11 y 12 (no es un dato publicado).
- El cupo se pesca entero en 2026-2035 (en 2024 se pescó el 92 % y en 2025 el 86 %).
- El calendario concentrado pone el 60 % del cupo en septiembre-noviembre (decisión de diseño).
- Otras remociones (otros países, descarte, incidental de langostino) constantes, iguales al promedio
  2022-2024 (225.884 t/año), repartidas parejo por mes; se prueban también en 0, la mitad y el doble.
- Agrupamiento al desovar: la capturabilidad de noviembre a abril se multiplica por 1,0, 1,5 o 2,0.
  **No tiene fuente**; son escenarios.
- Precio de muelle de 700 a 1.100 $/kg (fuentes del sector, no oficial) y costo de esfuerzo del 40 al
  60 % del ingreso del calendario parejo. La tripulación no está incluida en el costo.
- **Umbral de 600.000 t:** es la parte de biomasa del punto biológico de referencia objetivo (PBRO) del
  INIDEP para el efectivo sur: biomasa reproductiva mayor o igual a 600.000 t con grandes reproductores
  sobre reproductores no inferior a 18 % (ITO 047/25, CBA 2026; antecedente: ITO 32/2024, CBA 2025).
  El modelo usa solo la condición de biomasa, no la del 18 %. Es un **objetivo** de manejo, no un límite
  de colapso: quedar debajo no significa que el stock colapse. El INIDEP menciona además un PBRO
  alternativo de 810.000 t (30 % de la BRV) y el 20 % de la BRV (unas 540.000 t) como posible límite;
  el modelo no los usa.
- **"Colapsos"** (tarjeta de la página y columna de la tabla maestra): repeticiones en las que algún mes
  no se pudo pescar el total (cupo + otras remociones). Desde ese mes la remoción se limita a la f
  máxima histórica (0,910, de 1994). No es lo mismo que quedar bajo 600.000 t.

## Limitaciones del modelo

- **El reclutamiento no depende de la biomasa reproductiva.** Se sortea de una log-normal AR(1)
  ajustada a 1986-2024; si la biomasa cae, el modelo no baja el reclutamiento, así que puede subestimar
  el riesgo de los escenarios malos.
- **Otras remociones constantes.** No reaccionan a la biomasa ni al esfuerzo (por ejemplo, el descarte
  no crece con más pesca).
- **El agrupamiento no tiene fuente.** No hay ningún dato de cuánto aumenta la captura por unidad de
  esfuerzo en el desove; los multiplicadores son escenarios.
- **Precio y costo son supuestos.** El margen sirve para comparar calendarios dentro de un mismo
  escenario, no como pronóstico en pesos.
- No se representa la condición del INIDEP sobre la proporción de grandes reproductores.
- El mapa de la página es ilustrativo: la costa y la profundidad son reales, la ubicación de peces y
  barcos es un dibujo.
