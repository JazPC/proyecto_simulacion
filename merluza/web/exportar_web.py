"""Genera los datos de la página web de merluza (datos_web.json y datos_web.js) a partir del modelo.

Corre el Monte Carlo para todas las combinaciones que la página permite elegir:
  calendario (4) x cupo (base, +20%) x otras remociones (cero, mitad, base, doble)
  x agrupamiento (1,0; 1,5 y 2,0, aplicado a todas las edades o solo a desovantes).
Guarda para cada una: probabilidad de BR bajo 600.000 t (y su error), probabilidad por año,
percentiles de BR por año, colapsos, y las toneladas y el esfuerzo medios por mes que usa el margen.
Además, 3 trayectorias de ejemplo por calendario con resolución mensual.

datos_web.js tiene lo mismo que el JSON, para que la página funcione abierta con doble clic
(los navegadores no dejan leer un .json local desde file://).

Se vuelve a correr cuando cambia el modelo:   python exportar_web.py [--reps N]
Si solo cambia la lista de supuestos:        python exportar_web.py --solo-supuestos
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

import calendarios as cal  # noqa: E402
import motor as m  # noqa: E402
import paso5_montecarlo as mc  # noqa: E402
import remociones as rem  # noqa: E402

ETIQ_OTRAS = {0.0: "cero", 0.5: "mitad", 1.0: "base", 2.0: "doble"}


# Supuestos que la página lista al pie (se declaran en la presentación).
SUPUESTOS = [
    "Selectividad logística estimada de la Tabla 12 (cálculo propio, no publicado).",
    "El cupo se pesca entero desde 2026 (en 2024 fue 92% y en 2025 86%).",
    "Otras remociones constantes, iguales al promedio 2022-2024 (cálculo propio), repartidas parejo por mes.",
    "Colapsos (tarjeta): repeticiones en las que algún mes no se pudo pescar el total (cupo + otras remociones); "
    "desde ahí la remoción se limita a f = 0,910 (máximo histórico, 1994). No es lo mismo que quedar bajo 600.000 t.",
    "Agrupamiento al desovar: multiplicador de capturabilidad nov-abr sin fuente (1,0 / 1,5 / 2,0).",
    "Precio de muelle 700 / 900 / 1.100 $/kg: fuentes del sector, no oficial; 900 es punto intermedio.",
    "Peso del costo 40-60% del ingreso del calendario parejo; esfuerzo proporcional a F de esfuerzo.",
    "Tripulación NO incluida en el costo: no hay datos firmes (el sector cita cerca de 60% de la facturación "
    "frente a 35% de referencia). Como sería un porcentaje del ingreso, en el caso base (cupo base, otras remociones "
    "base, sin agrupamiento) no cambia el orden de los calendarios con 35% ni con 60%; con otras remociones dobles, "
    "agrupamiento o cupo +20% puede invertir calendarios de margen parecido (comprobado con los tests de la página).",
    "Estacionalidad del precio: un solo año de exportación (2025), sin datos de feb-may; solo sensibilidad.",
    "Umbral de 600.000 t de biomasa reproductiva al 1 de enero: objetivo de manejo del INIDEP (PBRO del efectivo sur; "
    "ITO 047/25, CBA 2026; antes ITO 32/2024, CBA 2025), no un límite de colapso. El modelo usa solo la condición de "
    "biomasa, no la de grandes reproductores ≥ 18 %.",
    "Mapa, costa, plataforma y posiciones de peces y barcos: ilustrativos.",
]


def clave(calendario, cupo, otras, forma, mult) -> str:
    return f"{calendario}|{cupo}|{otras}|{forma}|{mult:.1f}"


class Contexto:
    """Todo lo que no cambia entre combinaciones: parámetros, estado inicial y reclutamientos."""

    def __init__(self, cfg, n_rep):
        self.cfg = cfg
        self.n_rep = n_rep
        self.p = m.Parametros.desde_config(cfg)
        self.N0, self.R, self.anios = mc.preparar(cfg, n_rep)
        self.anios_enero = self.anios + [self.anios[-1] + 1]
        h0, h1 = cfg["montecarlo"]["horizonte"]
        self.h0, self.h1 = h0, h1
        self.en_h = np.array([h0 <= a <= h1 for a in self.anios_enero])
        self.umbral = cfg["biologia"]["umbral_BR_t"]
        self.otras_base = rem.otras_remociones_base(cfg)
        self.f_tope, _ = mc.f_max_historica(cfg)
        self.cals = cal.todos(cfg)


def correr_combinacion(ctx: Contexto, nombre_cal, cupo_t, otras_t, forma, mult, registrar_N=False):
    """Corre una combinación y devuelve (resumen para la página, registro mensual crudo, BR)."""
    mult_mes = m.multiplicador_agrupamiento(mult, ctx.cfg["agrupamiento"]["meses"], forma, ctx.p.maduros)
    registro = []
    BR, _, ac, desemb = mc.correr(ctx.cfg, ctx.p, ctx.N0, ctx.R, ctx.anios, ctx.cals[nombre_cal], cupo_t,
                                  otras_t, ctx.f_tope, mult_mes, registro=registro, registrar_N=registrar_N)
    return resumir(ctx, BR, ac, desemb, registro), registro, BR


def resumir(ctx: Contexto, BR, anio_colapso, desemb, registro) -> dict:
    bajo = mc.bajo_umbral(BR, anio_colapso, ctx.anios_enero, ctx.umbral)
    pr, ee = mc.prob_y_ee(bajo[:, ctx.en_h].any(axis=1))
    col = anio_colapso[(anio_colapso >= ctx.h0) & (anio_colapso <= ctx.h1)]
    # toneladas argentinas y esfuerzo por mes, promedio sobre repeticiones y años del horizonte
    reg_h = [r for r in registro if ctx.h0 <= r["anio"] <= ctx.h1]
    T = np.mean([(r["captura_t"] * r["parte_arg"][None, :]).mean(axis=0) for r in reg_h], axis=0)
    E = np.mean([(r["F_esfuerzo"] * r["parte_arg"][None, :]).mean(axis=0) for r in reg_h], axis=0)
    q = np.percentile(BR, [10, 25, 50, 75, 90], axis=0)
    return {
        "prob_bajo_umbral": round(pr, 4),
        "ee_binomial": round(ee, 4),
        "prob_por_anio": [round(float(x), 4) for x in bajo.mean(axis=0)],
        "BR_percentiles_t": {f"p{k}": [round(float(v)) for v in fila] for k, fila in zip((10, 25, 50, 75, 90), q)},
        "colapsos": int(col.size),
        "colapso_anio_mediana": float(np.median(col)) if col.size else None,
        "toneladas_arg_mes_t": [round(float(x), 1) for x in T],
        "esfuerzo_mes": [round(float(x), 6) for x in E],
        "desembarque_arg_anual_medio_t": round(float(desemb[:, [ctx.h0 <= a <= ctx.h1 for a in ctx.anios]].mean())),
    }


def escenario_libre(ctx: Contexto, cupo_t, otras_t, forma, mult) -> dict:
    """Los cuatro calendarios con valores libres (lo usa la API)."""
    return {nc: correr_combinacion(ctx, nc, cupo_t, otras_t, forma, mult)[0] for nc in ctx.cals}


def trayectorias(ctx: Contexto) -> dict:
    """3 trayectorias de ejemplo por calendario, mes a mes, en el escenario de config [web].
    BR_mes_t y BT_mes_t usan el peso interpolado al inicio de cada mes; la proporción de maduros es la
    de la edad al 1 de enero, por eso la BR mensual salta cada enero (al cambiar de edad). La BR
    "oficial" del modelo es la del 1 de enero (meses 2024-01, 2025-01, ...)."""
    w = ctx.cfg["web"]
    esc = w["escenario_trayectorias"]
    cupo_t = cal.cupos(ctx.cfg)[esc["cupo"]]
    otras_t = ctx.otras_base * esc["otras"]
    j35 = ctx.anios_enero.index(ctx.h1)
    # se eligen con el parejo y se usan las MISMAS repeticiones en todos los calendarios
    _, _, BR_parejo = correr_combinacion(ctx, "parejo", cupo_t, otras_t, "todas", esc["multiplicador"])
    orden = np.argsort(BR_parejo[:, j35])
    reps = [int(orden[min(len(orden) - 1, int(round(k / 100 * (len(orden) - 1))))])
            for k in w["percentiles_trayectorias"]]
    pesos_mes = np.array([m.peso_en(mes, ctx.p.peso_enero, ctx.p.peso_julio) for mes in range(12)])
    out = {}
    for nc in ctx.cals:
        _, registro, _ = correr_combinacion(ctx, nc, cupo_t, otras_t, "todas", esc["multiplicador"], registrar_N=True)
        lista = []
        for k, rep in zip(w["percentiles_trayectorias"], reps):
            meses, t_arg, t_tot, br, bt = [], [], [], [], []
            for r in registro:
                for mes in range(12):
                    meses.append(f"{r['anio']}-{mes + 1:02d}")
                    t_tot.append(round(float(r["captura_t"][rep, mes]), 1))
                    t_arg.append(round(float(r["captura_t"][rep, mes] * r["parte_arg"][mes]), 1))
                    br.append(round(float(np.sum(r["N_mes"][rep, mes] * pesos_mes[mes] * ctx.p.maduros))))
                    bt.append(round(float(np.sum(r["N_mes"][rep, mes] * pesos_mes[mes]))))
            lista.append({"percentil_BR_2035_parejo": k, "repeticion": rep, "meses": meses,
                          "toneladas_arg_t": t_arg, "toneladas_total_t": t_tot, "BR_mes_t": br, "BT_mes_t": bt})
        out[nc] = lista
    return out


def construir(n_rep: int) -> dict:
    cfg = m.cargar_config()
    ctx = Contexto(cfg, n_rep)
    ag = cfg["agrupamiento"]
    cupos = cal.cupos(cfg)
    resultados = {}
    for fac in [0.0, 0.5, 1.0, 2.0]:
        for ncu, cupo_t in cupos.items():
            for nc in ctx.cals:
                base = correr_combinacion(ctx, nc, cupo_t, ctx.otras_base * fac, "todas", 1.0)[0]
                for forma in ag["formas"]:           # con x1,0 las dos formas son lo mismo
                    resultados[clave(nc, ncu, ETIQ_OTRAS[fac], forma, 1.0)] = base
                for forma in ag["formas"]:
                    for mult in ag["multiplicadores"]:
                        if mult == 1.0:
                            continue
                        resultados[clave(nc, ncu, ETIQ_OTRAS[fac], forma, mult)] = correr_combinacion(
                            ctx, nc, cupo_t, ctx.otras_base * fac, forma, mult)[0]
    mg = cfg["margen"]
    precio_exp = [None if v == "" else v for v in mg["precio_exportacion_2025_usd_t"]]
    return {
        "meta": {
            "generado": datetime.now().isoformat(timespec="seconds"),
            "repeticiones": n_rep, "semilla": cfg["montecarlo"]["semilla"],
            "horizonte": cfg["montecarlo"]["horizonte"], "umbral_BR_t": ctx.umbral,
            "anios_enero": ctx.anios_enero,
            "fuentes": "INIDEP ITO 047/25 (Tablas 6, 9, 11, 12); Renzi y Santos (2018); Res. CFP 16/2025; "
                       "desembarques MAGyP; precios de exportación MAGyP/INDEC 2025.",
            "supuestos": SUPUESTOS,
        },
        "calendarios": {nc: {"etiqueta": cal.ETIQUETAS[nc], "fraccion_mes": [round(float(x), 5) for x in fr],
                             "toneladas_mes_t": {ncu: [round(float(x * c)) for x in fr] for ncu, c in cupos.items()}}
                        for nc, fr in ctx.cals.items()},
        "cupos_t": {k: round(v) for k, v in cupos.items()},
        "otras_remociones_t": {ETIQ_OTRAS[f]: round(ctx.otras_base * f) for f in [0.0, 0.5, 1.0, 2.0]},
        "agrupamiento": {"multiplicadores": ag["multiplicadores"], "formas": ag["formas"], "meses": ag["meses"]},
        "margen": {"precios_kg": mg["precios_kg"], "pesos_costo": mg["pesos_costo"],
                   "precio_exportacion_2025_usd_t": precio_exp,
                   "precio_exportacion_2025_promedio": mg["precio_exportacion_2025_promedio"]},
        "resultados": resultados,
        "trayectorias": trayectorias(ctx),
        "escenario_trayectorias": cfg["web"]["escenario_trayectorias"],
    }


def guardar(datos: dict, carpeta: Path = AQUI):
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    (carpeta / "datos_web.json").write_text(texto, encoding="utf-8")
    (carpeta / "datos_web.js").write_text("window.DATOS_MERLUZA = " + texto + ";\n", encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=cfg["web"]["repeticiones"])
    ap.add_argument("--solo-trayectorias", action="store_true",
                    help="rehace solo las trayectorias sobre el datos_web.json existente")
    ap.add_argument("--solo-supuestos", action="store_true",
                    help="actualiza solo la lista de supuestos del datos_web.json existente (sin correr el modelo)")
    args = ap.parse_args()
    n = args.reps
    t0 = time.perf_counter()
    if args.solo_supuestos:
        datos = json.loads((AQUI / "datos_web.json").read_text(encoding="utf-8"))
        n = datos["meta"]["repeticiones"]
        datos["meta"]["supuestos"] = SUPUESTOS
    elif args.solo_trayectorias:
        datos = json.loads((AQUI / "datos_web.json").read_text(encoding="utf-8"))
        n = datos["meta"]["repeticiones"]
        datos["trayectorias"] = trayectorias(Contexto(cfg, n))
    else:
        datos = construir(n)
    guardar(datos)
    kb = (AQUI / "datos_web.json").stat().st_size / 1024
    print(f"{len(datos['resultados'])} combinaciones, {n} repeticiones, {time.perf_counter() - t0:.0f} s, "
          f"datos_web.json {kb:.0f} KB")


if __name__ == "__main__":
    main()
