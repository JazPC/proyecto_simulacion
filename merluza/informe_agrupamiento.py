"""Informe del agrupamiento al desovar: salidas/agrupamiento.md.

No simula nada: usa lo ya calculado con 1.000 repeticiones (semilla 20260101).
  - web/datos_web.json: probabilidades, error binomial, toneladas y esfuerzo por mes (para el margen).
  - salidas/agrupamiento_1000/tabla_agrupamiento.csv (paso 6): diferencia peor - mejor y su error
    estándar apareado, pero redondeado a 4 decimales (al multiplicar por 1,96 puede cambiar el
    decimal que se muestra).
Antes de escribir comprueba que las probabilidades de las dos fuentes sean idénticas.

Lo único que se vuelve a correr es lo que falta: el error apareado sin redondear necesita las
repeticiones una por una, que no se guardaron. Se corren solo el peor y el mejor calendario de
cada combinación (misma semilla y mismas repeticiones que el paso 6) y se comprueba que la
diferencia dé igual y que el error, redondeado a 4 decimales, sea el del CSV.

Margen (igual que en la página, app.js), por año, promedio de repeticiones y de 2026-2035:
  ingreso(cal) = sum_mes toneladas(cal, mes) x precio [$/kg] x 1000
  costo por unidad de esfuerzo = peso_costo x ingreso(parejo) / esfuerzo(parejo)      (SUPUESTO)
  margen(cal) = ingreso(cal) - costo por unidad x esfuerzo(cal)
"""
from __future__ import annotations

import csv
import json
import math
import sys
import time
import tomllib
from pathlib import Path

import numpy as np

import calendarios as cal
import motor as m
import paso5_montecarlo as mc
import remociones as rem

AQUI = Path(__file__).resolve().parent
CALENDARIOS = ["parejo", "historico", "concentrado_sep_nov", "evitando_dic_ene"]
# columnas de las tablas: (forma, multiplicador). Con x1,0 las dos formas son el mismo cálculo.
COLUMNAS = [("todas", 1.0), ("todas", 1.5), ("todas", 2.0), ("desovantes", 1.5), ("desovantes", 2.0)]
TITULO_COL = ["x1,0 (sin agrupamiento)", "x1,5 todas las edades", "x2,0 todas las edades",
              "x1,5 solo desovantes", "x2,0 solo desovantes"]
ESCENARIOS = [("base", "base"), ("base", "mas20"), ("mitad", "base"), ("mitad", "mas20")]   # (otras, cupo)


def coma(x: float, d: int = 1) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def clave(cal, cupo, otras, forma, mult):
    return f"{cal}|{cupo}|{otras}|{forma}|{mult:.1f}"


def cargar(raiz: Path = AQUI):
    datos = json.loads((raiz / "web" / "datos_web.json").read_text(encoding="utf-8"))
    filas = list(csv.DictReader((raiz / "salidas" / "agrupamiento_1000" / "tabla_agrupamiento.csv")
                                .open(encoding="utf-8")))
    return datos, filas


def comprobar(datos, filas):
    """Las probabilidades del JSON y del CSV del paso 6 tienen que ser las mismas."""
    n = 0
    for f in filas:
        if f["calendario"] == "peor_menos_mejor":
            continue
        k = clave(f["calendario"], f["cupo"], f["otras_remociones"], f["forma"], float(f["multiplicador"]))
        if abs(datos["resultados"][k]["prob_bajo_umbral"] - float(f["prob_bajo_umbral"])) > 1e-12:
            raise ValueError(f"{k}: el JSON y el CSV del paso 6 no coinciden; regenerá con exportar_web.py")
        n += 1
    return n


def diferencia_apareada(filas, otras, cupo, forma, mult):
    for f in filas:
        if (f["calendario"] == "peor_menos_mejor" and f["otras_remociones"] == otras and f["cupo"] == cupo
                and f["forma"] == forma and float(f["multiplicador"]) == mult):
            return float(f["prob_bajo_umbral"]), float(f["ee_binomial"])
    raise KeyError((otras, cupo, forma, mult))


def ee_apareados(cfg, n_rep, pedidos):
    """Diferencia peor - mejor y su EE apareado sin redondear, corriendo solo esos dos calendarios.
    pedidos: lista de (otras, cupo, forma, mult, peor, mejor). Devuelve {(otras, cupo, forma, mult): (d, ee)}."""
    p = m.Parametros.desde_config(cfg)
    N0, R, anios = mc.preparar(cfg, n_rep)
    anios_enero = anios + [anios[-1] + 1]
    h0, h1 = cfg["montecarlo"]["horizonte"]
    en_h = np.array([h0 <= a <= h1 for a in anios_enero])
    umbral = cfg["biologia"]["umbral_BR_t"]
    base = rem.otras_remociones_base(cfg)
    factor = {nombre: f for f, nombre in mc.ETIQ_OTRAS.items()}       # "mitad" -> 0.5, etc.
    f_tope, _ = mc.f_max_historica(cfg)
    cals, cupos = cal.todos(cfg), cal.cupos(cfg)
    meses = cfg["agrupamiento"]["meses"]
    out = {}
    for otras, cupo, forma, mult, peor, mejor in pedidos:
        mult_mes = m.multiplicador_agrupamiento(mult, meses, forma, p.maduros)
        ind = {}
        for c in (peor, mejor):
            BR, _, ac, _ = mc.correr(cfg, p, N0, R, anios, cals[c], cupos[cupo], base * factor[otras], f_tope, mult_mes)
            ind[c] = mc.bajo_umbral(BR, ac, anios_enero, umbral)[:, en_h].any(axis=1)
        d = float(ind[peor].mean() - ind[mejor].mean())
        out[(otras, cupo, forma, mult)] = (d, mc.ee_diferencia_apareada(ind[peor], ind[mejor]) if d > 0 else 0.0)
    return out


def pedidos_de(datos):
    """(otras, cupo, forma, mult, peor, mejor) de cada combinación de las tablas."""
    out = []
    for otras, cupo in ESCENARIOS:
        for forma, mult in COLUMNAS:
            probs = {c: datos["resultados"][clave(c, cupo, otras, forma, mult)]["prob_bajo_umbral"] for c in CALENDARIOS}
            mej, peo = extremos(probs)
            out.append((otras, cupo, forma, mult, peo[0], mej[0]))
    return out


def comprobar_apareados(ee, filas):
    """La diferencia tiene que ser la del paso 6 y el EE, redondeado a 4 decimales, el del CSV."""
    for (otras, cupo, forma, mult), (d, e) in ee.items():
        d6, e6 = diferencia_apareada(filas, otras, cupo, forma, mult)
        if abs(d - d6) > 1e-9 or round(e, 4) != e6:
            raise ValueError(f"{otras}/{cupo}/{forma}/x{mult}: ({d}, {e}) no coincide con el paso 6 ({d6}, {e6})")


def extremos(probs: dict[str, float]):
    """(mejores, peores): listas, para mostrar empates."""
    lo, hi = min(probs.values()), max(probs.values())
    return [c for c in probs if probs[c] == lo], [c for c in probs if probs[c] == hi]


def margenes(datos, cupo, otras, forma, mult, precio_kg, peso_costo):
    """Margen anual medio por calendario, en $ (misma cuenta que app.js, sin estacionalidad)."""
    r = {c: datos["resultados"][clave(c, cupo, otras, forma, mult)] for c in CALENDARIOS}
    ingreso = {c: sum(r[c]["toneladas_arg_mes_t"]) * precio_kg * 1000 for c in CALENDARIOS}
    esfuerzo = {c: sum(r[c]["esfuerzo_mes"]) for c in CALENDARIOS}
    costo_unidad = peso_costo * ingreso["parejo"] / esfuerzo["parejo"]
    return {c: ingreso[c] - costo_unidad * esfuerzo[c] for c in CALENDARIOS}


def informe(datos, ee_ap, cfg) -> str:
    z = cfg["montecarlo"]["z_intervalo"]
    n = datos["meta"]["repeticiones"]
    etiq = {c: datos["calendarios"][c]["etiqueta"] for c in CALENDARIOS}
    precio = cfg["margen"]["precios_kg"][1]
    peso = cfg["margen"]["pesos_costo"][1]
    nombres = lambda cs: " y ".join(etiq[c] for c in cs)
    L = [
        "# Agrupamiento al desovar: riesgo y margen por calendario",
        "",
        f"Resultados ya calculados con {coma(n, 0)} repeticiones, semilla {datos['meta']['semilla']} "
        "(los de la página web y del paso 6). Probabilidades y márgenes no se vuelven a simular; solo se "
        "recalcula el error apareado de la diferencia peor − mejor (ver Fuentes al final).",
        "",
        "**SUPUESTO SIN FUENTE: el multiplicador de agrupamiento.** El ENCARGO no da ningún valor; "
        "1,0, 1,5 y 2,0 son escenarios para ver la sensibilidad. Multiplica la capturabilidad en "
        "noviembre-abril de dos formas: *todas las edades* (igual para todas) o *solo desovantes* "
        "(1 + (multiplicador − 1) × proporción de maduros de cada edad). Con x1,0 las dos formas son "
        "el mismo cálculo, por eso hay una sola columna.",
        "",
        f"Probabilidad de que la biomasa reproductiva al 1 de enero quede bajo 600.000 t en algún año "
        f"2026-2035. ± = {coma(z, 2)} × error estándar: binomial en cada probabilidad, apareado (las "
        "mismas repeticiones y la misma serie de reclutamiento para los cuatro calendarios) en la "
        "diferencia peor − mejor. pp = puntos porcentuales.",
    ]
    resumen = []    # para la conclusión
    for otras, cupo in ESCENARIOS:
        L += ["", f"## Otras remociones {otras} ({coma(datos['otras_remociones_t'][otras], 0)} t/año), "
                  f"cupo {'base' if cupo == 'base' else '+20 %'} ({coma(datos['cupos_t'][cupo], 0)} t)", "",
              "| Calendario | " + " | ".join(TITULO_COL) + " |", "|---" * (len(COLUMNAS) + 1) + "|"]
        probs_col = []
        for forma, mult in COLUMNAS:
            probs_col.append({c: datos["resultados"][clave(c, cupo, otras, forma, mult)] for c in CALENDARIOS})
        for c in CALENDARIOS:
            celdas = []
            for pc in probs_col:
                p = pc[c]["prob_bajo_umbral"]
                ee = math.sqrt(p * (1 - p) / n)
                celdas.append(f"{coma(100 * p)} % (± {coma(100 * z * ee)})")
            L.append(f"| {etiq[c]} | " + " | ".join(celdas) + " |")
        dif, mejor = [], []
        for (forma, mult), pc in zip(COLUMNAS, probs_col):
            d, ee = ee_ap[(otras, cupo, forma, mult)]
            mej, peo = extremos({c: pc[c]["prob_bajo_umbral"] for c in CALENDARIOS})
            supera = d > z * ee
            dif.append(f"{coma(100 * d)} pp (± {coma(100 * z * ee)})")
            mejor.append(f"{nombres(mej)} (peor: {nombres(peo)})")
            resumen.append({"otras": otras, "cupo": cupo, "forma": forma, "mult": mult,
                            "mejor": mej, "dif": d, "ee": ee, "supera": supera})
        L.append("| **Peor − mejor** | " + " | ".join(dif) + " |")
        L.append("| **Mejor calendario** | " + " | ".join(mejor) + " |")

    L += ["", f"## Margen anual promedio (miles de millones de $ por año)", "",
          f"Caso base: cupo base ({coma(datos['cupos_t']['base'], 0)} t), otras remociones base "
          f"({coma(datos['otras_remociones_t']['base'], 0)} t/año). Precio de muelle {coma(precio, 0)} $/kg, "
          f"costo de esfuerzo fijado en el {coma(100 * peso, 0)} % del ingreso del calendario parejo de la "
          "misma columna (SUPUESTOS, ver config.toml [margen]); sin estacionalidad de precio. Promedio de "
          "las repeticiones y de los años 2026-2035, la misma cuenta que la página web. Es un promedio: "
          "no tiene error calculado porque las repeticiones no se guardaron una por una.", "",
          "| Calendario | " + " | ".join(TITULO_COL) + " |", "|---" * (len(COLUMNAS) + 1) + "|"]
    mg_col = [margenes(datos, "base", "base", f, m, precio, peso) for f, m in COLUMNAS]
    for c in CALENDARIOS:
        L.append(f"| {etiq[c]} | " + " | ".join(coma(mg[c] / 1e9) for mg in mg_col) + " |")
    mejor_mg = [max(mg, key=mg.get) for mg in mg_col]
    L.append("| **Mayor margen** | " + " | ".join(etiq[c] for c in mejor_mg) + " |")

    # conclusión, con los números de arriba
    mejores = {tuple(r["mejor"]) for r in resumen}
    todas_superan = all(r["supera"] for r in resumen)
    no_superan = [r for r in resumen if not r["supera"]]
    iguales_todas = all(
        datos["resultados"][clave(c, cu, o, "todas", m)]["prob_bajo_umbral"]
        == datos["resultados"][clave(c, cu, o, "todas", 1.0)]["prob_bajo_umbral"]
        for c in CALENDARIOS for o, cu in ESCENARIOS for m in (1.5, 2.0))
    L += ["", "## Conclusión", ""]
    if len(mejores) == 1:
        L.append(f"- **El mejor calendario no cambia con el agrupamiento:** {nombres(list(mejores)[0])} tiene "
                 "el menor riesgo en las 20 combinaciones (4 escenarios × 5 columnas).")
    else:
        L.append("- **El mejor calendario cambia con el agrupamiento:** ver la fila \"Mejor calendario\".")
    if iguales_todas:
        L.append("- **Agrupamiento de todas las edades:** no cambia ninguna probabilidad. Con las toneladas "
                 "fijas, más capturabilidad solo baja el esfuerzo necesario para pescarlas; la mortalidad "
                 "por edad es la misma.")
    desov = [r for r in resumen if r["forma"] == "desovantes" and r["mult"] == 2.0]
    baja = all(
        datos["resultados"][clave(c, cu, o, "desovantes", 2.0)]["prob_bajo_umbral"]
        < datos["resultados"][clave(c, cu, o, "desovantes", 1.5)]["prob_bajo_umbral"]
        < datos["resultados"][clave(c, cu, o, "desovantes", 1.0)]["prob_bajo_umbral"]
        for c in CALENDARIOS for o, cu in ESCENARIOS)
    L.append("- **Agrupamiento de solo desovantes:** " +
             ("baja el riesgo de los cuatro calendarios en los cuatro escenarios, más con x2,0 que con x1,5. "
              if baja else "") +
             "Con x2,0 la diferencia peor − mejor queda en " +
             "; ".join(f"{coma(100 * r['dif'])} pp (otras {r['otras']}, cupo "
                       f"{'base' if r['cupo'] == 'base' else '+20 %'})" for r in desov) + ".")
    if todas_superan:
        L.append(f"- **Las diferencias superan el ruido:** en las 20 combinaciones la diferencia peor − mejor "
                 f"es mayor que {coma(z, 2)} veces su error apareado.")
    else:
        L.append(f"- **Las diferencias superan el ruido en {len(resumen) - len(no_superan)} de "
                 f"{len(resumen)} combinaciones.** No lo superan: " +
                 "; ".join(f"otras {r['otras']}, cupo {'base' if r['cupo'] == 'base' else '+20 %'}, "
                           f"{r['forma']} x{coma(r['mult'])} ({coma(100 * r['dif'])} ± {coma(100 * z * r['ee'])} pp)"
                           for r in no_superan) + ".")
    L.append(f"- **Margen:** el mayor es el de {nombres(sorted(set(mejor_mg), key=CALENDARIOS.index))} en "
             "todas las columnas del caso base." if len(set(mejor_mg)) == 1 else
             "- **Margen:** el calendario de mayor margen cambia según la columna (ver la tabla).")
    L.append("- **Los márgenes se comparan dentro de cada columna, no entre columnas:** el costo por unidad "
             "de esfuerzo se fija de nuevo en cada columna con el parejo de esa columna, así que el "
             "agrupamiento cambia también la vara de medir.")
    L += ["", "Fuentes: probabilidades, toneladas y esfuerzo de web/datos_web.json (exportar_web.py), "
              "comprobadas contra salidas/agrupamiento_1000/tabla_agrupamiento.csv (paso6_agrupamiento.py). "
              "El error apareado se recalculó sin redondear corriendo solo el peor y el mejor calendario "
              "de cada combinación con las mismas repeticiones; redondeado a 4 decimales coincide con el "
              "del paso 6. Generado por informe_agrupamiento.py.", ""]
    return "\n".join(L)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = tomllib.loads((AQUI / "config.toml").read_text(encoding="utf-8"))
    datos, filas = cargar()
    n = comprobar(datos, filas)
    t0 = time.perf_counter()
    ee = ee_apareados(cfg, datos["meta"]["repeticiones"], pedidos_de(datos))
    comprobar_apareados(ee, filas)
    texto = informe(datos, ee, cfg)
    (AQUI / "salidas" / "agrupamiento.md").write_text(texto, encoding="utf-8")
    print(f"{n} probabilidades comprobadas contra el paso 6; {len(ee)} diferencias apareadas recalculadas "
          f"({time.perf_counter() - t0:.0f} s) y comprobadas; salidas/agrupamiento.md escrito")


if __name__ == "__main__":
    main()
