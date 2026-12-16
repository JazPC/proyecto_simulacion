"""Comparación con el criterio de riesgo del INIDEP (ITO 047/25): probabilidad de no cumplir
BR >= 600.000 t en dos años puntuales, corto plazo (1 de enero de 2029) y mediano plazo (1 de enero
de 2033), con la exigencia de que sea de 10 % o menos. Nuestro criterio es otro: BR < 600.000 t en
ALGÚN 1 de enero de 2026 a 2035, más exigente.

Corre lo mínimo: cupo base, otras remociones cero / mitad / base / doble, los cuatro calendarios,
sin agrupamiento, con las mismas repeticiones y semilla que el paso 5 (config.toml [montecarlo]).
Para cada año puntual da dos versiones:
  - "solo BR": BR < 600.000 t ese 1 de enero (lo más parecido al criterio del INIDEP);
  - "modelo": además cuenta bajo el umbral las repeticiones que colapsaron antes (no pudieron pescar
    el total), que es la regla del paso 5 y la de "algún año".
Comprueba que "modelo" y "algún año" coinciden con salidas/montecarlo_1000/.

Salidas: salidas/comparacion_inidep.csv y salidas/comparacion_inidep.md
Uso:  python comparacion_inidep.py
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np

import calendarios as cal
import motor as m
import paso5_montecarlo as mc
import remociones as rem

ANIOS_INIDEP = (2029, 2033)
LIMITE_INIDEP = 0.10
OTRAS = {"cero": 0.0, "mitad": 0.5, "base": 1.0, "doble": 2.0}
SAL = Path(__file__).resolve().parent / "salidas"


def calcular(cfg):
    n_rep = cfg["montecarlo"]["repeticiones"]
    p = m.Parametros.desde_config(cfg)
    N0, R, anios = mc.preparar(cfg, n_rep)
    anios_enero = anios + [anios[-1] + 1]
    umbral = cfg["biologia"]["umbral_BR_t"]
    base = rem.otras_remociones_base(cfg)
    f_tope, _ = mc.f_max_historica(cfg)
    h0, h1 = cfg["montecarlo"]["horizonte"]
    en_h = np.array([h0 <= a <= h1 for a in anios_enero])
    cupo = cal.cupos(cfg)["base"]
    filas = []
    for no, fac in OTRAS.items():
        for nc, frac in cal.todos(cfg).items():
            BR, _, ac, _ = mc.correr(cfg, p, N0, R, anios, frac, cupo, base * fac, f_tope)
            bajo = mc.bajo_umbral(BR, ac, anios_enero, umbral)
            f = {"otras_remociones": no, "otras_t": round(base * fac), "calendario": nc, "repeticiones": n_rep}
            for a in ANIOS_INIDEP:
                j = anios_enero.index(a)
                f[f"p_solo_BR_{a}"] = float(np.mean(BR[:, j] < umbral))
                f[f"p_modelo_{a}"] = float(np.mean(bajo[:, j]))
            f["p_algun_anio_2026_2035"] = float(np.mean(bajo[:, en_h].any(axis=1)))
            f["colapsadas_hasta_2033"] = int(np.sum((ac >= 0) & (ac <= 2033)))
            filas.append(f)
    return filas


def comprobar(filas, cfg):
    """'modelo' y 'algún año' tienen que dar lo mismo que lo guardado por el paso 5."""
    n = cfg["montecarlo"]["repeticiones"]
    carpeta = SAL / f"montecarlo_{n}"
    por_anio = {(r["calendario"], r["otras_remociones"], int(r["anio_1_enero"])): float(r["prob_bajo_umbral"])
                for r in csv.DictReader(open(carpeta / "prob_bajo_umbral_por_anio.csv", encoding="utf-8")) if r["cupo"] == "base"}
    resumen = {(r["calendario"], r["otras_remociones"]): float(r["prob_bajo_umbral_algun_anio"])
               for r in csv.DictReader(open(carpeta / "resumen_combinaciones.csv", encoding="utf-8")) if r["cupo"] == "base"}
    for f in filas:
        k = (f["calendario"], f["otras_remociones"])
        for a in ANIOS_INIDEP:
            assert abs(f[f"p_modelo_{a}"] - por_anio[k + (a,)]) < 1e-9, (k, a)
        assert abs(f["p_algun_anio_2026_2035"] - resumen[k]) < 1e-9, k


def miles(x):
    return f"{x:,.0f}".replace(",", ".")


def pc(x):
    return f"{100 * x:.1f}".replace(".", ",") + " %"


def celda(p, n):
    if p in (0.0, 1.0):
        return pc(p)
    return f"{pc(p)} (± {196 * (p * (1 - p) / n) ** 0.5:.1f})".replace("(± ", "(± ").replace(".", ",")


def conclusiones(filas, n) -> list[str]:
    """(a) dónde 2029 y 2033 quedan cerca de 10 % o menos; (b) diferencia con 'algún año'. Todo desde los números."""
    L = ["", "## (a) ¿Dónde el riesgo en 2029 y 2033 queda en 10 % o menos?", ""]
    for no in OTRAS:
        ff = [f for f in filas if f["otras_remociones"] == no]
        partes = []
        for a in ANIOS_INIDEP:
            k = f"p_solo_BR_{a}"
            lo, hi = min(f[k] for f in ff), max(f[k] for f in ff)
            ok = [cal.ETIQUETAS[f["calendario"]] for f in ff if f[k] <= LIMITE_INIDEP]
            ic = [cal.ETIQUETAS[f["calendario"]] for f in ff
                  if f[k] > LIMITE_INIDEP and f[k] - 1.96 * (f[k] * (1 - f[k]) / n) ** 0.5 <= LIMITE_INIDEP]
            txt = f"{a}: {pc(lo)} a {pc(hi)}"
            if ok and len(ok) < len(ff):
                txt += f" (≤ 10 %: {', '.join(ok)}"
                txt += f"; por encima pero con el 10 % dentro del ±: {', '.join(ic)})" if ic else ")"
            elif not ok and ic:
                txt += f" (ninguno ≤ 10 %; con el 10 % dentro del ±: {', '.join(ic)})"
            partes.append(txt)
        L.append(f"- Otras remociones {no}: " + "; ".join(partes) + ".")
    L += ["", "## (b) Diferencia con nuestro riesgo de \"algún año\"", ""]
    for no in OTRAS:
        ff = [f for f in filas if f["otras_remociones"] == no]
        d29 = [f["p_algun_anio_2026_2035"] - f["p_solo_BR_2029"] for f in ff]
        d33 = [f["p_algun_anio_2026_2035"] - f["p_solo_BR_2033"] for f in ff]
        pp = lambda x: f"{100 * x:.1f}".replace(".", ",")  # noqa: E731
        L.append(f"- Otras remociones {no}: \"algún año\" supera a 2029 en {pp(min(d29))} a {pp(max(d29))} pp y a 2033 "
                 f"en {pp(min(d33))} a {pp(max(d33))} pp.")
    L += ["", "\"Algún año\" nunca puede ser menor que la probabilidad de un año puntual del horizonte: suma "
          "también las repeticiones que quedan bajo el umbral en otros años del horizonte aunque en 2029 o 2033 "
          "estén por encima."]
    return L


def informe(filas, cfg) -> str:
    n = cfg["montecarlo"]["repeticiones"]
    L = ["# Comparación con el criterio de riesgo del INIDEP", "",
         "**Son criterios distintos.** El INIDEP (ITO 047/25, CBA 2026) mide el riesgo como la probabilidad de no "
         "cumplir BR ≥ 600.000 t en dos años puntuales, corto plazo (2029) y mediano plazo (2033), y pide que sea de "
         "10 % o menos. Este trabajo reporta la probabilidad de quedar bajo 600.000 t en **algún** 1 de enero de "
         "2026 a 2035, que es más exigente. Además, el INIDEP proyecta con su propio modelo y su propia captura; acá "
         "se usa nuestro modelo con cupo base (370.000 t) más otras remociones, así que los números no son los del "
         "INIDEP sino nuestro modelo medido con su criterio.", "",
         f"Cupo base, sin agrupamiento, {miles(n)} repeticiones, semilla {cfg['montecarlo']['semilla']} (las mismas que el "
         "paso 5). BR al 1 de enero. \"Solo BR\": BR < 600.000 t ese día. \"Modelo\": además cuenta las repeticiones "
         "que colapsaron antes (no pudieron pescar el total), como hace el paso 5. ± = 1,96 × error binomial; con "
         "1.000 repeticiones, cerca de 10 % el ± es de unos 1,9 pp.", "",
         "| Otras remociones | Calendario | 2029 solo BR | 2033 solo BR | 2029 modelo | 2033 modelo | Algún año 2026-2035 |",
         "|---|---|---|---|---|---|---|"]
    for f in filas:
        L.append(f"| {f['otras_remociones']} ({miles(f['otras_t'])} t) | {cal.ETIQUETAS[f['calendario']]} | " +
                 " | ".join(celda(f[k], n) for k in ["p_solo_BR_2029", "p_solo_BR_2033", "p_modelo_2029",
                                                      "p_modelo_2033", "p_algun_anio_2026_2035"]) + " |")
    L += conclusiones(filas, n)
    L += ["", "Fuente del criterio: INIDEP, Informe Técnico Oficial 047/25 (CBA 2026). Fuente de los números: "
          "`salidas/comparacion_inidep.csv`, generado por `comparacion_inidep.py`; las columnas \"modelo\" y \"algún "
          "año\" coinciden con `salidas/montecarlo_1000/` (paso 5)."]
    return "\n".join(L) + "\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    t0 = time.perf_counter()
    filas = calcular(cfg)
    comprobar(filas, cfg)
    sal = SAL
    with open(sal / "comparacion_inidep.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows([{k: (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()} for f in filas])
    (sal / "comparacion_inidep.md").write_text(informe(filas, cfg), encoding="utf-8")
    print(f"{len(filas)} combinaciones en {time.perf_counter() - t0:.0f} s; coincide con el paso 5")


if __name__ == "__main__":
    main()
