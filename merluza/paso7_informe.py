"""Paso 7: figuras y resultados para el informe y las diapositivas.

No simula nada: lee lo que ya calcularon los pasos 2 a 6 y la página web, y lo deja listo para pegar.

Entradas (todas ya generadas):
  salidas/calendarios_toneladas.csv             (paso3_calendarios.py)
  salidas/validacion_2015_2024.csv              (paso2_validacion.py)
  salidas/validacion_captura.csv                (paso2b_validacion_captura.py)
  salidas/otras_remociones.csv                  (paso4_otras_remociones.py)
  salidas/montecarlo_1000/*.csv                 (paso5_montecarlo.py, 1.000 repeticiones)
  salidas/agrupamiento_1000/tabla_agrupamiento.csv  (paso6_agrupamiento.py)
  web/datos_web.json                            (web/exportar_web.py: toneladas y esfuerzo por mes)

Salidas:
  salidas/margen.csv            margen por combinación, precio y peso del costo (misma cuenta que web/app.js)
  salidas/tabla_maestra.csv     probabilidad, error, margen y colapsos por calendario y escenario
  salidas/parametros_modelo.csv parámetros del modelo con su fuente (incluye la selectividad ajustada)
  figuras_informe/0*.png        figuras con título, ejes con unidades y fuente al pie
  RESULTADOS.md                 tabla maestra, supuestos, parámetros y validación

Uso:  python paso7_informe.py
Las capturas de la página (figuras_informe/captura_*.png) las hace web/capturas_pagina.py.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import calendarios as cal
import motor as m

AQUI = Path(__file__).resolve().parent
SAL = AQUI / "salidas"
FIG = AQUI / "figuras_informe"
MC = SAL / "montecarlo_1000"
AG = SAL / "agrupamiento_1000"
WEB = AQUI / "web" / "datos_web.json"

CALS = ["parejo", "historico", "concentrado_sep_nov", "evitando_dic_ene"]
ETQ = cal.ETIQUETAS
OTRAS = ["cero", "mitad", "base", "doble"]
CUPOS = ["base", "mas20"]
ETQ_CUPO = {"base": "cupo base (370 mil t)", "mas20": "cupo +20 % (444 mil t)"}
PRECIOS = [700, 900, 1100]
PESOS = [0.40, 0.50, 0.60]
PRECIO_REF, PESO_REF = 900, 0.50
Z = 1.96

# Misma paleta que los pasos anteriores (skill dataviz, slots 1-4 fijos por calendario).
COLOR = {"parejo": "#257de0", "historico": "#f47230", "concentrado_sep_nov": "#00b894", "evitando_dic_ene": "#f2a600"}
MARCA = {"parejo": "o", "historico": "s", "concentrado_sep_nov": "^", "evitando_dic_ene": "D"}
TXT, TXT2, GRILLA = "#191919", "#666666", "#e6e6e6"
TAM = (13.33, 7.5)      # 16:9, a 200 dpi: 2666 x 1500 px
DPI = 200

F_INIDEP = "INIDEP ITO 047/25 (Tablas 6, 9, 11, 12)"
F_MC = ("Modelo propio sobre " + F_INIDEP + "; cupo Res. CFP 16/2025; perfil de desembarques MAGyP. "
        "1.000 repeticiones, semilla 20260101.")


# --------------------------------------------------------------------------- lectura
def leer_csv(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def coma(x: float, d: int = 1) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def clave_web(c, cupo, otras, forma, mult):
    return f"{c}|{cupo}|{otras}|{forma}|{mult:.1f}"


# --------------------------------------------------------------------------- margen
def margenes(datos: dict, cupo, otras, forma, mult, precio_kg, peso_costo) -> dict:
    """Ingreso, costo y margen anuales medios por calendario, en $. Misma cuenta que web/app.js sin
    estacionalidad: el costo por unidad de esfuerzo se fija con el parejo del mismo escenario."""
    r = {c: datos["resultados"][clave_web(c, cupo, otras, forma, mult)] for c in CALS}
    ing = {c: sum(r[c]["toneladas_arg_mes_t"]) * precio_kg * 1000 for c in CALS}
    esf = {c: sum(r[c]["esfuerzo_mes"]) for c in CALS}
    cu = peso_costo * ing["parejo"] / esf["parejo"]
    return {c: {"toneladas_t": sum(r[c]["toneladas_arg_mes_t"]), "ingreso": ing[c],
                "costo": cu * esf[c], "margen": ing[c] - cu * esf[c]} for c in CALS}


def tabla_margen(datos: dict) -> list[dict]:
    filas = []
    for k in sorted({k.split("|", 1)[1] for k in datos["resultados"]}):
        cupo, otras, forma, mult = k.split("|")
        for precio in PRECIOS:
            for peso in PESOS:
                mg = margenes(datos, cupo, otras, forma, float(mult), precio, peso)
                for c in CALS:
                    filas.append({"calendario": c, "cupo": cupo, "otras_remociones": otras, "forma_agrupamiento": forma,
                                  "multiplicador": mult, "precio_kg": precio, "peso_costo": peso,
                                  "toneladas_arg_t": round(mg[c]["toneladas_t"]),
                                  "ingreso_miles_M": round(mg[c]["ingreso"] / 1e9, 2),
                                  "costo_miles_M": round(mg[c]["costo"] / 1e9, 2),
                                  "margen_miles_M": round(mg[c]["margen"] / 1e9, 2)})
    return filas


# --------------------------------------------------------------------------- tabla maestra
def tabla_maestra(margen: list[dict]) -> list[dict]:
    """Una fila por calendario y escenario. Sin agrupamiento: paso 5. Agrupamiento x2,0 solo desovantes:
    paso 6. Margen: salidas/margen.csv (900 $/kg y 50 %, más el rango de 700-1.100 $/kg y 40-60 %)."""
    mg = {}
    for f in margen:
        mg.setdefault((f["calendario"], f["cupo"], f["otras_remociones"], f["forma_agrupamiento"], f["multiplicador"]),
                      {})[(f["precio_kg"], f["peso_costo"])] = f["margen_miles_M"]
    filas = []
    for r in leer_csv(MC / "resumen_combinaciones.csv"):
        filas.append({"calendario": r["calendario"], "cupo": r["cupo"], "otras_remociones": r["otras_remociones"],
                      "agrupamiento": "sin (x1,0)", "_forma": "todas", "_mult": "1.0",
                      "prob_bajo_umbral": float(r["prob_bajo_umbral_algun_anio"]), "ee_binomial": float(r["ee_binomial"]),
                      "colapsos_de_1000": int(r["repeticiones_colapsadas"]),
                      "fuente_prob": "salidas/montecarlo_1000/resumen_combinaciones.csv"})
    for r in leer_csv(AG / "tabla_agrupamiento.csv"):
        if r["forma"] == "desovantes" and r["multiplicador"] == "2.0" and r["calendario"] in CALS:
            filas.append({"calendario": r["calendario"], "cupo": r["cupo"], "otras_remociones": r["otras_remociones"],
                          "agrupamiento": "x2,0 solo desovantes", "_forma": "desovantes", "_mult": "2.0",
                          "prob_bajo_umbral": float(r["prob_bajo_umbral"]), "ee_binomial": float(r["ee_binomial"]),
                          "colapsos_de_1000": int(r["repeticiones_colapsadas"]),
                          "fuente_prob": "salidas/agrupamiento_1000/tabla_agrupamiento.csv"})
    for f in filas:
        v = mg[(f["calendario"], f["cupo"], f["otras_remociones"], f.pop("_forma"), f.pop("_mult"))]
        f["margen_900_50_miles_M"] = v[(PRECIO_REF, PESO_REF)]
        f["margen_min_miles_M"] = min(v.values())
        f["margen_max_miles_M"] = max(v.values())
        f["fuente_margen"] = "salidas/margen.csv"
    orden = {("sin (x1,0)", "base"): 0, ("sin (x1,0)", "mas20"): 1, ("x2,0 solo desovantes", "base"): 2,
             ("x2,0 solo desovantes", "mas20"): 3}
    filas.sort(key=lambda f: (orden[(f["agrupamiento"], f["cupo"])], OTRAS.index(f["otras_remociones"]),
                              CALS.index(f["calendario"])))
    return filas


def escribir_csv(ruta: Path, filas: list[dict]):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


# --------------------------------------------------------------------------- parámetros
def parametros(cfg: dict) -> list[dict]:
    b, rc, s, cu, mg = cfg["biologia"], cfg["reclutamiento"], cfg["selectividad"], cfg["cupo"], cfg["margen"]
    a50, delta = m.ajustar_logistica(s["mediana_por_edad"][:5])
    S = m.selectividad_desde_config(cfg)
    lista = lambda v, d=3: " / ".join(coma(x, d) for x in v)  # noqa: E731
    return [
        {"parametro": "Mortalidad natural M", "valor": "0,3 por año (0,025 por mes), todas las edades",
         "fuente": "INIDEP ITO 047/25, Tabla 6"},
        {"parametro": "Peso medio en enero por edad 1..7+ (kg)", "valor": lista(b["peso_enero"]),
         "fuente": "Renzi y Santos (2018), INIDEP II 012/18, promedio 1996-2011"},
        {"parametro": "Peso medio en julio por edad 1..7+ (kg)", "valor": lista(b["peso_julio"]),
         "fuente": "Renzi y Santos (2018), INIDEP II 012/18, promedio 1996-2011"},
        {"parametro": "Proporción de maduros por edad 1..7+", "valor": lista(b["maduros"]),
         "fuente": "INIDEP ITO 047/25, Tabla 6 (cita a Suby y Santos 2024)"},
        {"parametro": "Umbral de biomasa reproductiva (1 de enero)", "valor": "600.000 t",
         "fuente": "PBRO del INIDEP para el efectivo sur: ITO 047/25 (CBA 2026); antecedente ITO 32/2024 (CBA 2025). "
                   "Se usa solo la condición de biomasa, no la de grandes reproductores ≥ 18 %. Objetivo, no límite de colapso"},
        {"parametro": "Reclutamiento: media de R (edad 1)", "valor": "2.430 millones de peces",
         "fuente": "INIDEP ITO 047/25, Tabla 11 (1986-2024)"},
        {"parametro": "Reclutamiento: desvío de ln R", "valor": coma(rc["sigma"], 2), "fuente": "INIDEP ITO 047/25, Tabla 11"},
        {"parametro": "Reclutamiento: autocorrelación de ln R (rezago 1)", "valor": coma(rc["rho"], 2),
         "fuente": "INIDEP ITO 047/25, Tabla 11"},
        {"parametro": "Selectividad, mediana por edad 1..5", "valor": lista(s["mediana_por_edad"][:5], 2),
         "fuente": "CÁLCULO PROPIO con Tablas 11 y 12 (2005-2023); no es un dato publicado"},
        {"parametro": "Selectividad logística ajustada (a50, delta)", "valor": f"{coma(a50, 3)} años, {coma(delta, 3)}",
         "fuente": "CÁLCULO PROPIO (mínimos cuadrados, motor.ajustar_logistica)"},
        {"parametro": "Selectividad usada por edad 1..7+", "valor": lista(S, 3),
         "fuente": "CÁLCULO PROPIO; edades 6 y 7+ no estimables (SUPUESTO: 1,00)"},
        {"parametro": "Estructura inicial (enero 2024)", "valor": "números por edad de la Tabla 12",
         "fuente": "INIDEP ITO 047/25, Tabla 12"},
        {"parametro": "Perfil mensual de desembarques zona S 41 (% ene..dic)", "valor": lista(cfg["pesca"]["perfil_historico_pct"], 1),
         "fuente": "CÁLCULO PROPIO con desembarques MAGyP"},
        {"parametro": "Cupo 2026 (CMP)", "valor": f"{coma(cu['base_t'], 0)} t; +20 %: {coma(cu['base_t'] * 1.2, 0)} t",
         "fuente": "Resolución CFP 16/2025; el +20 % es escenario del ENCARGO"},
        {"parametro": "Cupos 2024 y 2025 y fracción desembarcada", "valor": "319.000 t (0,92) y 339.000 t (0,86)",
         "fuente": "ENCARGO; fracción: desembarques MAGyP zona S 41"},
        {"parametro": "Otras remociones base", "valor": "225.884 t/año (escenarios x0 / x0,5 / x1 / x2)",
         "fuente": "CÁLCULO PROPIO, promedio 2022-2024 de captura_total_composicion.csv (ITO 047/25 Tablas 1, 4, 5, 9)"},
        {"parametro": "f máxima tras un colapso", "valor": "0,910 (1994)", "fuente": "INIDEP ITO 047/25, Tabla 12"},
        {"parametro": "Concentrado sep-nov", "valor": "60 % del cupo en sep-nov", "fuente": "SUPUESTO de diseño (ENCARGO)"},
        {"parametro": "Multiplicador de agrupamiento nov-abr", "valor": "1,0 / 1,5 / 2,0", "fuente": "SUPUESTO sin fuente"},
        {"parametro": "Precio de muelle", "valor": "700 / 900 / 1.100 $/kg",
         "fuente": "Fuentes del sector, no oficial; 900 es punto intermedio (SUPUESTO)"},
        {"parametro": "Peso del costo de esfuerzo", "valor": "40 / 50 / 60 % del ingreso del parejo", "fuente": "SUPUESTO sin fuente (ENCARGO)"},
        {"parametro": "Precio de exportación 2025 por mes (USD/t)",
         "valor": " / ".join("s/d" if v == "" else coma(v, 0) for v in mg["precio_exportacion_2025_usd_t"]),
         "fuente": "MAGyP, Informes de Coyuntura (datos INDEC); enero de otra serie; solo sensibilidad"},
        {"parametro": "Monte Carlo", "valor": "1.000 repeticiones, semilla 20260101, horizonte 2026-2035",
         "fuente": "Decisión de método (ENCARGO); números aleatorios comunes entre calendarios"},
    ]


# --------------------------------------------------------------------------- figuras
def estilo():
    plt.rcParams.update({"font.size": 13, "axes.edgecolor": TXT2, "axes.labelcolor": TXT, "xtick.color": TXT2,
                         "ytick.color": TXT2, "text.color": TXT, "font.family": "DejaVu Sans"})


def limpiar(ax):
    ax.grid(axis="y", color=GRILLA, lw=1)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def cerrar(fig, titulo, fuente, ruta, sub=None, rect_top=0.89):
    # primero se acomodan los ejes en el rectángulo libre; después se ponen título, subtítulo y fuente
    fig.tight_layout(rect=(0, 0.05, 1, rect_top))
    fig.suptitle(titulo, x=0.01, y=0.985, ha="left", fontsize=18, fontweight="bold")
    if sub:
        fig.text(0.01, 0.945, sub, fontsize=12.5, color=TXT2, ha="left", va="top")
    fig.text(0.01, 0.012, "Fuente: " + fuente, fontsize=10, color=TXT2, ha="left", wrap=True)
    fig.savefig(ruta, dpi=DPI, facecolor="white")
    plt.close(fig)
    return ruta


def fig_calendarios(ruta):
    filas = [r for r in leer_csv(SAL / "calendarios_toneladas.csv") if r["cupo"] == "base"]
    meses = list(filas[0])[3:]
    fig, ejes = plt.subplots(2, 2, figsize=TAM, sharex=True, sharey=True)
    tope = max(float(r[mm]) for r in filas for mm in meses) / 1000 * 1.18
    for ax, r in zip(ejes.flat, filas):
        t = np.array([float(r[mm]) for mm in meses]) / 1000
        ax.bar(range(12), t, color=COLOR[r["calendario"]], width=0.78)
        for i, v in enumerate(t):
            ax.text(i, v + tope * 0.01, f"{v:.0f}", ha="center", va="bottom", fontsize=9.5, color=TXT2)
        ax.set_title(ETQ[r["calendario"]], loc="left", fontsize=14)
        ax.set_xticks(range(12), meses)
        ax.set_ylim(0, tope)
        limpiar(ax)
    for ax in ejes[:, 0]:
        ax.set_ylabel("Miles de t por mes")
    return cerrar(fig, "Calendarios de pesca: cuántas toneladas del cupo se pescan cada mes",
                  "perfil de desembarques zona S 41 (cálculo propio, datos MAGyP); cupo Res. CFP 16/2025; "
                  "concentrado 60 % en sep-nov = supuesto de diseño. Archivo: salidas/calendarios_toneladas.csv",
                  ruta, sub="Cupo base 370 mil t. Con cupo +20 % cada barra se multiplica por 1,2.")


def fig_validacion_biomasa(ruta):
    filas = leer_csv(SAL / "validacion_2015_2024.csv")
    a = [int(r["anio"]) for r in filas]
    fig, ejes = plt.subplots(2, 2, figsize=TAM, sharex=True, gridspec_kw={"height_ratios": [2.3, 1]})
    for col, k, tit in [(0, "BT", "Biomasa total"), (1, "BR", "Biomasa reproductiva")]:
        ax, axe = ejes[0, col], ejes[1, col]
        obs = np.array([float(r[f"{k}_INIDEP_t"]) for r in filas]) / 1000
        mod = np.array([float(r[f"{k}_modelo_t"]) for r in filas]) / 1000
        ax.plot(a, obs, lw=0, marker="o", ms=13, color="#f47230", alpha=0.85, label="INIDEP (Tabla 11)")
        ax.plot(a, mod, lw=2, marker="s", ms=6, color="#257de0", label="Modelo, arranque enero 2015")
        if k == "BR":
            ax.axhline(600, color=TXT2, lw=1, ls=":")
            ax.text(a[-1], 594, "umbral 600 mil t", color=TXT2, fontsize=10.5, va="top", ha="right")
        ax.set_title(f"{tit} al 1 de enero", loc="left", fontsize=14)
        ax.set_ylabel("Miles de t")
        err = [float(r[f"{k}_error_pct"]) for r in filas]
        efm = [(int(r["anio"]), float(r[f"{k}_fuera_muestra_error_pct"])) for r in filas if r[f"{k}_fuera_muestra_error_pct"]]
        axe.axhline(0, color=TXT2, lw=1)
        axe.plot(a, err, lw=2, marker="s", ms=6, color="#257de0")
        if efm:
            axe.plot(*zip(*efm), lw=2, ls="--", marker="^", ms=7, color="#00b894", label="Fuera de muestra (S 2005-2019, arranque 2020)")
        axe.set_ylim(-1, 1)
        axe.set_ylabel("Error (%)")
        axe.set_xlabel("Año")
        axe.set_xticks(a)
        for x in (ax, axe):
            limpiar(x)
    h1, l1 = ejes[0, 0].get_legend_handles_labels()
    h2, l2 = ejes[1, 0].get_legend_handles_labels()
    fig.legend(h1 + h2, l1 + l2, loc="upper left", bbox_to_anchor=(0.01, 0.94), ncol=3, frameon=False, fontsize=11)
    return cerrar(fig, "Validación: el modelo reproduce la biomasa del INIDEP 2015-2024 (error menor a 0,3 %)",
                  "INIDEP ITO 047/25, Tablas 11 y 12; modelo propio con la f real de cada año. "
                  "Archivo: salidas/validacion_2015_2024.csv", ruta, rect_top=0.88)


def fig_validacion_captura(ruta):
    filas = leer_csv(SAL / "validacion_captura.csv")
    a = np.array([int(r["anio"]) for r in filas])
    fig, ejes = plt.subplots(1, 2, figsize=TAM)
    for ax, (k_obs, k_mod, k_err, tit, esc, uni) in zip(ejes, [
            ("captura_T9_t", "captura_modelo_t", "captura_error_pct", "Captura total en toneladas", 1000, "Miles de t por año"),
            ("numero_T9_miles", "numero_modelo_miles", "numero_error_pct", "Captura total en número de peces", 1000, "Millones de peces por año")]):
        obs = np.array([float(r[k_obs]) for r in filas]) / esc
        mod = np.array([float(r[k_mod]) for r in filas]) / esc
        ax.bar(a - 0.2, obs, width=0.4, color="#f47230", label="INIDEP (Tabla 9)")
        ax.bar(a + 0.2, mod, width=0.4, color="#257de0", label="Modelo")
        for x, v, e in zip(a, np.maximum(obs, mod), [float(r[k_err]) for r in filas]):
            ax.text(x, v * 1.01, f"{e:+.1f}%".replace(".", ","), ha="center", va="bottom", fontsize=9.5, color=TXT2)
        ax.set_title(tit, loc="left", fontsize=14)
        ax.set_ylabel(uni)
        ax.set_xlabel("Año")
        ax.set_xticks(a)
        ax.tick_params(axis="x", labelrotation=45)
        ax.set_ylim(0, max(np.maximum(obs, mod)) * 1.22)
        limpiar(ax)
    ejes[0].legend(frameon=False, loc="upper left", ncol=2, fontsize=11)
    pm = lambda k: (coma(min(float(r[k]) for r in filas), 2), coma(max(float(r[k]) for r in filas), 2))  # noqa: E731
    (mo0, mo1), (t0, t1) = pm("peso_medio_modelo_kg"), pm("peso_medio_T9_kg")
    return cerrar(fig, "Validación de la captura: modelo contra la captura total del INIDEP, 2015-2024",
                  "INIDEP ITO 047/25, Tabla 9 (captura total por edad); modelo propio con la f de la Tabla 11. "
                  "Archivo: salidas/validacion_captura.csv", ruta,
                  sub=f"Sobre cada par: error del modelo. El modelo da más toneladas por pez (peso medio {mo0}-{mo1} kg contra {t0}-{t1} kg en la Tabla 9).")


def fig_bandas(ruta):
    filas = [r for r in leer_csv(MC / "percentiles_biomasa.csv")
             if r["cupo"] == "base" and r["otras_remociones"] == "base" and r["variable"] == "BR"]
    fig, ejes = plt.subplots(2, 2, figsize=TAM, sharex=True, sharey=True)
    for ax, c in zip(ejes.flat, CALS):
        rr = [r for r in filas if r["calendario"] == c]
        a = [int(r["anio_1_enero"]) for r in rr]
        P = {k: np.array([float(r[k]) for r in rr]) / 1000 for k in ("p10", "p25", "p50", "p75", "p90")}
        ax.fill_between(a, P["p10"], P["p90"], color=COLOR[c], alpha=0.22, lw=0, label="p10-p90 (80 % de las repeticiones)")
        ax.fill_between(a, P["p25"], P["p75"], color=COLOR[c], alpha=0.45, lw=0, label="p25-p75 (50 %)")
        ax.plot(a, P["p50"], color=COLOR[c], lw=2.5, label="Mediana")
        ax.axhline(600, color=TXT, lw=1.2, ls="--")
        ax.text(a[0] + 0.1, 620, "umbral 600 mil t", fontsize=10, color=TXT, va="bottom")
        ax.axvspan(2026 - 0.5, 2035.5, color="#000000", alpha=0.03, lw=0)
        ax.set_title(ETQ[c], loc="left", fontsize=14)
        limpiar(ax)
    for ax in ejes[:, 0]:
        ax.set_ylabel("Miles de t")
    for ax in ejes[1]:
        ax.set_xlabel("1 de enero de cada año")
    ejes[0, 0].legend(frameon=False, fontsize=10, loc="upper right")
    return cerrar(fig, "Biomasa reproductiva al 1 de enero por calendario: cupo base, otras remociones base",
                  F_MC + " Archivo: salidas/montecarlo_1000/percentiles_biomasa.csv", ruta,
                  sub="Cupo 370 mil t, otras remociones 226 mil t/año, sin agrupamiento. Sombreado gris: horizonte 2026-2035.")


def fig_riesgo_otras(ruta):
    filas = leer_csv(MC / "resumen_combinaciones.csv")
    x_t = {r["otras_remociones"]: float(r["otras_t"]) / 1000 for r in filas}
    fig, ejes = plt.subplots(1, 2, figsize=TAM, sharey=True)
    for ax, cupo in zip(ejes, CUPOS):
        for i, c in enumerate(CALS):
            rr = sorted([r for r in filas if r["cupo"] == cupo and r["calendario"] == c], key=lambda r: OTRAS.index(r["otras_remociones"]))
            x = np.array([x_t[r["otras_remociones"]] for r in rr]) + (i - 1.5) * 4
            p = np.array([float(r["prob_bajo_umbral_algun_anio"]) for r in rr]) * 100
            e = np.array([float(r["ee_binomial"]) for r in rr]) * 100 * Z
            ax.errorbar(x, p, yerr=e, color=COLOR[c], marker=MARCA[c], ms=7, lw=2, capsize=3, label=ETQ[c])
        ax.set_xticks([x_t[o] for o in OTRAS], [f"{o}\n{x_t[o]:.0f}".replace(".", ",") for o in OTRAS])
        ax.set_title(ETQ_CUPO[cupo].capitalize(), loc="left", fontsize=14)
        ax.set_xlabel("Otras remociones (miles de t por año)")
        ax.set_ylim(-3, 103)
        limpiar(ax)
    ejes[0].set_ylabel("Probabilidad de BR < 600 mil t algún año 2026-2035 (%)")
    ejes[0].legend(frameon=False, loc="upper left", fontsize=11)
    return cerrar(fig, "El riesgo depende sobre todo de las otras remociones, no del calendario",
                  F_MC + " Archivo: salidas/montecarlo_1000/resumen_combinaciones.csv", ruta,
                  sub="Sin agrupamiento. Barras: ± 1,96 errores estándar binomiales. Puntos corridos un poco en x para que no se tapen.")


def fig_margen_riesgo(ruta, maestra):
    paneles = [("base", "sin (x1,0)", "Cupo base\nsin agrupamiento"),
               ("base", "x2,0 solo desovantes", "Cupo base\nagrupamiento x2,0 solo desovantes"),
               ("mas20", "sin (x1,0)", "Cupo +20 %\nsin agrupamiento")]
    fig, ejes = plt.subplots(1, 3, figsize=TAM, sharey=True)
    for ax, (cupo, ag, tit) in zip(ejes, paneles):
        for f in maestra:
            if f["cupo"] == cupo and f["agrupamiento"] == ag and f["otras_remociones"] == "base":
                c = f["calendario"]
                p, e = f["prob_bajo_umbral"] * 100, f["ee_binomial"] * 100 * Z
                ax.errorbar(p, f["margen_900_50_miles_M"], xerr=e, color=COLOR[c], marker=MARCA[c], ms=10, lw=2,
                            capsize=4, label=ETQ[c])
        ax.set_title(tit, loc="left", fontsize=13)
        ax.set_xlabel("Probabilidad de BR < 600 mil t (%)")
        # si dos calendarios caen casi en el mismo punto, se avisa con texto (si no, uno tapa al otro)
        pts = [(f["calendario"], f["prob_bajo_umbral"] * 100, f["margen_900_50_miles_M"]) for f in maestra
               if f["cupo"] == cupo and f["agrupamiento"] == ag and f["otras_remociones"] == "base"]
        notas = [f"{ETQ[a]} y {ETQ[b]} casi coinciden:\n{coma(pa, 1)} % / {coma(ma, 1)} y {coma(pb, 1)} % / {coma(mb, 1)}"
                 for i, (a, pa, ma) in enumerate(pts) for (b, pb, mb) in pts[i + 1:] if abs(pa - pb) < 0.5 and abs(ma - mb) < 1.0]
        if notas:
            ax.text(0.03, 0.03, "\n".join(notas), transform=ax.transAxes, fontsize=10, color=TXT2, va="bottom")
        limpiar(ax)
        ax.grid(axis="x", color=GRILLA, lw=1)
    lo = min(f["margen_900_50_miles_M"] for f in maestra if f["otras_remociones"] == "base") - 8
    hi = max(f["margen_900_50_miles_M"] for f in maestra if f["otras_remociones"] == "base") + 8
    ejes[0].set_ylim(lo, hi)
    ejes[0].set_ylabel("Margen (miles de millones de $ por año)")
    ejes[0].legend(frameon=False, loc="lower left", fontsize=10.5)
    for ax in ejes:   # marca de corte del eje y
        ax.plot([-0.012, 0.012], [0.0, 0.025], transform=ax.transAxes, color="#b8561f", lw=2, clip_on=False)
    return cerrar(fig, "Margen contra riesgo por calendario (otras remociones base)",
                  F_MC + " Margen: precio 900 $/kg y costo de esfuerzo 50 % del ingreso del parejo (SUPUESTOS), "
                  "sin tripulación. Archivos: salidas/tabla_maestra.csv y salidas/margen.csv", ruta,
                  sub="EJE DEL MARGEN CORTADO: no arranca en 0. Barras: ± 1,96 EE binomial.\n"
                      "Los márgenes se comparan dentro de cada panel (el costo se fija con el parejo de cada escenario).",
                  rect_top=0.86)


def fig_agrupamiento(ruta):
    filas = [r for r in leer_csv(AG / "tabla_agrupamiento.csv")
             if r["cupo"] == "base" and r["otras_remociones"] == "base" and r["calendario"] in CALS]
    sel = {("todas", "1.0"): ("Sin agrupamiento (x1,0)", "#9aa5ad"), ("desovantes", "2.0"): ("x2,0 solo desovantes", "#257de0")}
    fig, ax = plt.subplots(figsize=TAM)
    x = np.arange(len(CALS))
    for j, ((forma, mult), (etq, col)) in enumerate(sel.items()):
        rr = {r["calendario"]: r for r in filas if r["forma"] == forma and r["multiplicador"] == mult}
        p = np.array([float(rr[c]["prob_bajo_umbral"]) for c in CALS]) * 100
        e = np.array([float(rr[c]["ee_binomial"]) for c in CALS]) * 100 * Z
        ax.bar(x + (j - 0.5) * 0.38, p, width=0.36, color=col, yerr=e, capsize=4, label=etq)
        for xi, v, ei in zip(x + (j - 0.5) * 0.38, p, e):
            ax.text(xi, v + ei + 1.2, coma(v, 1) + " %", ha="center", va="bottom", fontsize=11, color=TXT)
    ax.set_xticks(x, [ETQ[c] for c in CALS])
    ax.set_ylabel("Probabilidad de BR < 600 mil t algún año 2026-2035 (%)")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, loc="upper right", fontsize=12)
    limpiar(ax)
    return cerrar(fig, "Agrupamiento al desovar: baja el riesgo de todos los calendarios, no cambia el mejor",
                  F_MC + " Multiplicador de agrupamiento: SUPUESTO SIN FUENTE. "
                  "Archivo: salidas/agrupamiento_1000/tabla_agrupamiento.csv", ruta,
                  sub="Cupo base, otras remociones base. Barras de error: ± 1,96 EE binomial. "
                      "Con 'todas las edades' el riesgo no cambia (ver salidas/agrupamiento.md).")


# --------------------------------------------------------------------------- RESULTADOS.md
SUPUESTOS_MD = [
    ("Selectividad logística estimada de las Tablas 11 y 12 (mediana 2005-2023)", "CÁLCULO PROPIO, no publicado; no coincide con la edad de primera captura de 2,5 años que cita el ITO 047/25"),
    ("Selectividad de las edades 6 y 7+ igual a 1,00", "SUPUESTO sin fuente (no se pueden estimar: 7+ es grupo plus)"),
    ("Pesos por edad iguales todos los años, interpolados linealmente entre enero y julio", "Pesos: Renzi y Santos (2018); interpolación: SUPUESTO de modelo (ENCARGO)"),
    ("Proporción de maduros de la Tabla 6 para ambos sexos", "ITO 047/25, Tabla 6; no se pudo confirmar si es de hembras o de ambos sexos"),
    ("Reclutamiento log-normal AR(1), que NO depende de la biomasa reproductiva", "Parámetros: ITO 047/25, Tabla 11; la independencia de la biomasa es SUPUESTO sin fuente (limitación)"),
    ("El cupo se pesca entero en 2026-2035", "SUPUESTO de diseño (ENCARGO); en 2024 se pescó 92 % y en 2025 86 % (MAGyP)"),
    ("Calendario concentrado: 60 % del cupo en sep-nov", "SUPUESTO de diseño (ENCARGO)"),
    ("Otras remociones constantes, iguales al promedio 2022-2024 (225.884 t/año)", "Valor: CÁLCULO PROPIO con ITO 047/25 Tablas 1, 4, 5 y 9; que sean constantes es SUPUESTO (ENCARGO)"),
    ("Otras remociones repartidas parejo por mes y con la misma selectividad que la pesca argentina", "SUPUESTO sin fuente (no hay reparto mensual publicado)"),
    ("El descarte no crece con el esfuerzo", "SUPUESTO sin fuente (ENCARGO lo declara)"),
    ("\"Colapso\" = repetición en la que algún mes no se puede pescar el total (cupo + otras remociones); desde ahí la remoción se limita a f = 0,910 y la repetición cuenta bajo el umbral desde ese año. No es lo mismo que quedar bajo 600.000 t", "Valor: ITO 047/25 Tabla 12 (máximo de 1994); la regla es SUPUESTO de modelo"),
    ("Agrupamiento al desovar: capturabilidad x1,0 / x1,5 / x2,0 en nov-abr", "SUPUESTO sin fuente"),
    ("Agrupamiento 'solo desovantes': 1 + (mult − 1) × proporción de maduros", "SUPUESTO de modelo, sin fuente"),
    ("Precio de muelle 700 / 900 / 1.100 $/kg, fijo durante los 10 años", "Rango: fuentes del sector, no oficial; 900 y precio constante: SUPUESTO sin fuente"),
    ("Costo de esfuerzo = 40 / 50 / 60 % del ingreso del parejo; esfuerzo ∝ t / (capturabilidad × biomasa)", "SUPUESTO sin fuente (ENCARGO)"),
    ("Tripulación NO incluida en el costo", "No hay datos firmes (el sector cita ~60 % de la facturación contra 35 % de referencia). En el caso base no cambia el orden de los calendarios; fuera de él puede cambiarlo (web/test_exportar.py)"),
    ("Precio estacional solo como sensibilidad", "MAGyP/INDEC, un solo año (2025), sin feb-may; es precio de exportación, no de muelle"),
    ("Umbral de 600.000 t de biomasa reproductiva al 1 de enero (solo la condición de biomasa)",
     "Parte de biomasa del punto biológico de referencia objetivo (PBRO) del INIDEP para el efectivo sur: biomasa "
     "reproductiva mayor o igual a 600.000 t con grandes reproductores sobre reproductores no inferior a 18 % "
     "(ITO 047/25, CBA 2026; antecedente: ITO 32/2024, CBA 2025). El modelo usa solo la condición de biomasa, no la "
     "del 18 %. Es un objetivo de manejo, no un límite de colapso: quedar debajo no significa que el stock colapse. "
     "El INIDEP menciona además un PBRO alternativo de 810.000 t (30 % de la BRV) y el 20 % de la BRV "
     "(unas 540.000 t) como posible límite; el modelo no los usa."),
    ("Mapa de la página: posiciones de peces y barcos", "Ilustrativo; costa y profundidad: Natural Earth"),
]


def ee_exacto(p: float, n: int = 1000) -> float:
    """Error binomial desde la proporción (los CSV lo guardan redondeado a 4 decimales)."""
    return (p * (1 - p) / n) ** 0.5


def md_tabla(enc: list[str], filas: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(enc) + " |", "|" + "---|" * len(enc)] + ["| " + " | ".join(f) + " |" for f in filas]


def resultados_md(maestra, params) -> str:
    L = ["# Resultados: calendarios de pesca de la merluza común (stock sur de 41° S)", "",
         "Generado por `paso7_informe.py` a partir de `salidas/`. Cada cifra dice de qué archivo sale; "
         "nada de este archivo se escribe a mano. Para regenerarlo: `python paso7_informe.py`.", "",
         "Pregunta: ¿en qué meses conviene pescar el cupo anual para ganar más sin que la biomasa reproductiva "
         "caiga por debajo de 600.000 t?", "",
         "## Tabla maestra", "",
         "Probabilidad de que la biomasa reproductiva al 1 de enero quede bajo 600.000 t en algún año 2026-2035, "
         "con ± 1,96 × error estándar binomial (1.000 repeticiones, semilla 20260101, mismos números aleatorios "
         "para los cuatro calendarios). Margen en miles de millones de $ por año, promedio 2026-2035, con 900 $/kg y "
         "costo de esfuerzo 50 % del ingreso del parejo; entre corchetes, el rango con 700-1.100 $/kg y 40-60 % "
         "(SUPUESTOS, sin tripulación). Colapsos: repeticiones de 1.000 en las que algún mes no se pudo pescar el total "
         "(cupo + otras remociones). No es lo mismo que quedar bajo 600.000 t: ese umbral es un objetivo del INIDEP "
         "(PBRO), no un límite de colapso.", "",
         "Fuentes: probabilidad, error y colapsos sin agrupamiento de `salidas/montecarlo_1000/resumen_combinaciones.csv`; "
         "con agrupamiento de `salidas/agrupamiento_1000/tabla_agrupamiento.csv`; margen de `salidas/margen.csv`. "
         "Todo junto en `salidas/tabla_maestra.csv`.", ""]
    filas = []
    for f in maestra:
        filas.append([f["agrupamiento"], ETQ_CUPO[f["cupo"]], f["otras_remociones"], ETQ[f["calendario"]],
                      f"{coma(100 * f['prob_bajo_umbral'], 1)} % (± {coma(100 * Z * ee_exacto(f['prob_bajo_umbral']), 1)})",
                      f"{coma(f['margen_900_50_miles_M'], 1)} [{coma(f['margen_min_miles_M'], 1)} a {coma(f['margen_max_miles_M'], 1)}]",
                      str(f["colapsos_de_1000"])])
    L += md_tabla(["Agrupamiento", "Cupo", "Otras remociones", "Calendario", "Prob. BR < 600 mil t", "Margen [rango]", "Colapsos"], filas)
    otras_t = {r["escenario"]: coma(float(r["otras_t"]), 0) for r in leer_csv(SAL / "otras_remociones.csv")}
    L += ["", "Otras remociones (t/año, `salidas/otras_remociones.csv`): " +
          ", ".join(f"{k} {v}" for k, v in otras_t.items()) + ".", "",
          "Lectura: el riesgo lo decide sobre todo el nivel de otras remociones; entre calendarios la diferencia es de pocos "
          "puntos. La diferencia peor − mejor con su error apareado está en `salidas/montecarlo_1000/resultados.md` y "
          "`salidas/agrupamiento.md`. Los márgenes se comparan entre calendarios del mismo escenario, no entre escenarios, "
          "porque el costo por unidad de esfuerzo se fija con el parejo de cada escenario.", "",
          "## Supuestos", ""]
    L += md_tabla(["#", "Supuesto", "Fuente o marca"], [[str(i), s, f] for i, (s, f) in enumerate(SUPUESTOS_MD, 1)])
    L += ["", "## Parámetros del modelo", "", "Valores de `config.toml`; la selectividad ajustada se calcula con `motor.py`. "
          "Copia en `salidas/parametros_modelo.csv`.", ""]
    L += md_tabla(["Parámetro", "Valor", "Fuente"], [[p["parametro"], p["valor"], p["fuente"]] for p in params])
    L += validacion_md()
    L += ["", "## Figuras", "", "En `figuras_informe/`: las `0*.png` las genera este script; las `captura_*.png`, "
          "`web/capturas_pagina.py` (página a 1920 x 1080).", ""]
    L += [f"- `{f.name}`" for f in sorted(FIG.glob("*.png"))]
    return "\n".join(L) + "\n"


def validacion_md() -> list[str]:
    vb = leer_csv(SAL / "validacion_2015_2024.csv")
    vc = leer_csv(SAL / "validacion_captura.csv")
    abs_ = lambda k, rr: [abs(float(r[k])) for r in rr if r[k] != ""]  # noqa: E731
    v16 = [r for r in vb if int(r["anio"]) >= 2016]
    L = ["", "## Validación", "",
         "### Biomasa 2015-2024 (`salidas/validacion_2015_2024.csv`, paso 2)", "",
         "Modelo arrancado en enero de 2015 con la f real de cada año (Tabla 11), contra la biomasa del INIDEP al 1 de enero.", ""]
    L += md_tabla(["Año", "BT INIDEP (t)", "BT modelo (t)", "Error BT", "BR INIDEP (t)", "BR modelo (t)", "Error BR"],
                  [[r["anio"], coma(float(r["BT_INIDEP_t"]), 0), coma(float(r["BT_modelo_t"]), 0), coma(float(r["BT_error_pct"]), 2) + " %",
                    coma(float(r["BR_INIDEP_t"]), 0), coma(float(r["BR_modelo_t"]), 0), coma(float(r["BR_error_pct"]), 2) + " %"] for r in vb])
    L += ["", f"Error absoluto medio 2016-2024: BT {coma(np.mean(abs_('BT_error_pct', v16)), 2)} %, "
          f"BR {coma(np.mean(abs_('BR_error_pct', v16)), 2)} %. Máximo 2015-2024: BT {coma(max(abs_('BT_error_pct', vb)), 2)} %, "
          f"BR {coma(max(abs_('BR_error_pct', vb)), 2)} %. Fuera de muestra (selectividad estimada con 2005-2019, arranque 2020): "
          f"error máximo BT {coma(max(abs_('BT_fuera_muestra_error_pct', vb)), 2)} %, BR {coma(max(abs_('BR_fuera_muestra_error_pct', vb)), 2)} %.",
          "", "### Captura 2015-2024 (`salidas/validacion_captura.csv`, paso 2b)", "",
          "Captura del modelo contra la captura total de la Tabla 9 (desembarque argentino corregido + otros países + descarte "
          "+ incidental de langostino).", ""]
    L += md_tabla(["Año", "Captura T9 (t)", "Captura modelo (t)", "Error t", "Peces T9 (miles)", "Peces modelo (miles)", "Error número"],
                  [[r["anio"], coma(float(r["captura_T9_t"]), 0), coma(float(r["captura_modelo_t"]), 0), coma(float(r["captura_error_pct"]), 1) + " %",
                    coma(float(r["numero_T9_miles"]), 0), coma(float(r["numero_modelo_miles"]), 0), coma(float(r["numero_error_pct"]), 1) + " %"] for r in vc])
    et = [float(r["captura_error_pct"]) for r in vc]
    en = [float(r["numero_error_pct"]) for r in vc]
    L += ["", f"Error medio: toneladas {coma(np.mean(et), 1)} % (rango {coma(min(et), 1)} a {coma(max(et), 1)}), número de peces "
          f"{coma(np.mean(en), 1)} % (rango {coma(min(en), 1)} a {coma(max(en), 1)}). El modelo da más toneladas porque su peso medio "
          "por pez es mayor que el de la Tabla 9 (usa el peso a mitad de mes de Renzi y Santos 2018).",
          "", "### Riesgo con el criterio del INIDEP (`salidas/comparacion_inidep.md`)", "",
          "Probabilidad de BR < 600.000 t en 2029 y 2033 (criterio del ITO 047/25) junto a la de \"algún año\" "
          "2026-2035; son criterios distintos. Generado por `comparacion_inidep.py`; datos en "
          "`salidas/comparacion_inidep.csv`."]
    return L


# --------------------------------------------------------------------------- main
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    FIG.mkdir(exist_ok=True)
    datos = json.loads(WEB.read_text(encoding="utf-8"))
    mg = tabla_margen(datos)
    escribir_csv(SAL / "margen.csv", mg)
    maestra = tabla_maestra(mg)
    escribir_csv(SAL / "tabla_maestra.csv", maestra)
    params = parametros(cfg)
    escribir_csv(SAL / "parametros_modelo.csv", params)
    estilo()
    figs = [fig_calendarios(FIG / "01_calendarios.png"),
            fig_validacion_biomasa(FIG / "02_validacion_biomasa_2015_2024.png"),
            fig_validacion_captura(FIG / "03_validacion_captura_2015_2024.png"),
            fig_bandas(FIG / "04_bandas_biomasa_por_calendario.png"),
            fig_riesgo_otras(FIG / "05_riesgo_vs_otras_remociones.png"),
            fig_margen_riesgo(FIG / "06_margen_vs_riesgo.png", maestra),
            fig_agrupamiento(FIG / "07_agrupamiento_riesgo_por_calendario.png")]
    (AQUI / "RESULTADOS.md").write_text(resultados_md(maestra, params), encoding="utf-8")
    for f in figs:
        print(f"Figura: {f.relative_to(AQUI)}")
    print("Tablas: salidas/margen.csv, salidas/tabla_maestra.csv, salidas/parametros_modelo.csv; RESULTADOS.md")


if __name__ == "__main__":
    main()
