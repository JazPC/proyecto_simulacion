"""Paso 5: Monte Carlo de los calendarios de pesca.

- Arranca del vector de enero 2024 (Tabla 12). 2024 y 2025: cupo real x fracción pescada histórica,
  calendario histórico. 2026-2035: cupo del escenario (base o +20%) con cada calendario.
- Otras remociones: reales en 2024, escenario base (promedio 2022-2024) desde 2025.
- Reclutamiento 2025 en adelante: AR(1) aleatorio desde el R 2024 real. Números aleatorios comunes:
  la misma serie de reclutamientos para todos los calendarios y cupos dentro de cada repetición.
- Biomasa reproductiva (BR) al 1 de enero. Colapso: si un mes no se puede pescar el total, la
  repetición cuenta bajo 600.000 t ese año y los siguientes (ver config [montecarlo]).

Salidas en salidas/montecarlo_<repeticiones>/: resumen, probabilidad por año, percentiles (CSV y MD)
y bandas de BR por calendario (PNG).
Uso:  python paso5_montecarlo.py [--reps N]
"""
from __future__ import annotations

import argparse
import csv
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import calendarios as cal
import motor as m
import remociones as rem

ETIQ_CUPO = {"base": "Cupo base (370 mil t)", "mas20": "Cupo +20% (444 mil t)"}
FUENTE = ("Fuente: modelo propio sobre INIDEP ITO 047/25 (Tablas 6, 9, 11, 12); cupo Res. CFP 16/2025; "
          "perfil de desembarques MAGyP. Otras remociones: promedio 2022-2024. {n} repeticiones, semilla {s}.")


def preparar(cfg, n_rep):
    mc = cfg["montecarlo"]
    t11, t12 = m.leer_tabla11(cfg), m.leer_tabla12(cfg)
    a_ini = mc["anio_inicio"]
    a_fin = mc["horizonte"][1]
    # Reclutas del 1 de enero de a_ini+1 .. a_fin+1 (el último sirve para la BT del enero final)
    r = cfg["reclutamiento"]
    rng = np.random.default_rng(mc["semilla"])
    R = m.series_reclutamiento(r["media_miles"], r["sigma"], r["rho"], rng, n_rep,
                               a_fin + 1 - a_ini, np.log(t11[a_ini]["R"]))
    return t12[a_ini]["N"], R, list(range(a_ini, a_fin + 1))


def correr(cfg, p, N0, R, anios, calendario, cupo_t, otras_t):
    """Una combinación calendario x cupo para todas las repeticiones.
    Devuelve BR y BT al 1 de enero (rep, años+1), año de colapso (rep, -1 si no) y desembarque argentino."""
    mc = cfg["montecarlo"]
    comp = rem.leer_composicion(cfg)
    previo = cal.construir(mc["calendario_previo"], cfg)
    n_rep = R.shape[0]
    N = np.repeat(np.asarray(N0, float)[None, :], n_rep, axis=0)
    BR = np.zeros((n_rep, len(anios) + 1))
    BT = np.zeros_like(BR)
    colapso = np.full(n_rep, -1)
    desemb = np.zeros((n_rep, len(anios)))
    for j, anio in enumerate(anios):
        BR[:, j], BT[:, j] = m.biomasa_reproductiva_vec(N, p), m.biomasa_total_vec(N, p)
        en_horizonte = anio >= mc["horizonte"][0]
        otras_anio = (comp[anio]["remociones_fuera_del_desembarque_argentino_t"]
                      if anio == mc["anio_inicio"] and mc["otras_2024_reales"] else otras_t)
        arg, otras = rem.remocion_mensual(cfg, anio, calendario if en_horizonte else previo, cupo_t, otras_anio)
        N, _, C, no_alcanza = m.simular_anio_vec(N, p, arg + otras)
        colapso = np.where((colapso < 0) & no_alcanza, anio, colapso)
        desemb[:, j] = np.minimum(C.sum(axis=1), arg.sum() + otras.sum()) * arg.sum() / (arg.sum() + otras.sum())
        N = m.envejecer_vec(N, R[:, j])
    BR[:, -1], BT[:, -1] = m.biomasa_reproductiva_vec(N, p), m.biomasa_total_vec(N, p)
    return BR, BT, colapso, desemb


def bajo_umbral(BR, colapso, anios_enero, umbral):
    """Matriz booleana (rep, años): BR < umbral, o la repetición ya colapsó ese año o antes."""
    anios_enero = np.asarray(anios_enero)
    colapsado = (colapso[:, None] >= 0) & (anios_enero[None, :] >= colapso[:, None])
    return (BR < umbral) | colapsado


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    mc = cfg["montecarlo"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=mc["repeticiones"])
    n_rep = ap.parse_args().reps
    out_dir = m.AQUI / cfg["archivos"]["salidas"] / f"montecarlo_{n_rep}"
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    p = m.Parametros.desde_config(cfg)
    N0, R, anios = preparar(cfg, n_rep)
    anios_enero = anios + [anios[-1] + 1]
    h0, h1 = mc["horizonte"]
    en_h = [(a >= h0) and (a <= h1) for a in anios_enero]
    umbral = cfg["biologia"]["umbral_BR_t"]
    otras = rem.otras_remociones_base(cfg)
    cals, cupos = cal.todos(cfg), cal.cupos(cfg)

    resultados = {}
    for ncu, cupo in cupos.items():
        for nc, frac in cals.items():
            BR, BT, colapso, desemb = correr(cfg, p, N0, R, anios, frac, cupo, otras)
            resultados[(nc, ncu)] = dict(BR=BR, BT=BT, colapso=colapso, desemb=desemb,
                                         bajo=bajo_umbral(BR, colapso, anios_enero, umbral))
    seg = time.perf_counter() - t0

    # --- tablas
    pct = mc["percentiles"]
    resumen, por_anio, percentiles = [], [], []
    for (nc, ncu), r in resultados.items():
        bajo_h = r["bajo"][:, en_h]
        colapsa_h = (r["colapso"] >= h0) & (r["colapso"] <= h1)
        resumen.append({
            "calendario": nc, "cupo": ncu,
            "prob_bajo_umbral_algun_anio": round(bajo_h.any(axis=1).mean(), 4),
            "repeticiones_colapsadas": int(colapsa_h.sum()),
            "BR_mediana_2035_t": round(float(np.median(r["BR"][:, anios_enero.index(h1)]))),
            "BR_p10_2035_t": round(float(np.percentile(r["BR"][:, anios_enero.index(h1)], 10))),
            "BR_minima_mediana_t": round(float(np.median(r["BR"][:, en_h].min(axis=1)))),
        })
        for j, a in enumerate(anios_enero):
            por_anio.append({"calendario": nc, "cupo": ncu, "anio_1_enero": a,
                             "prob_bajo_umbral": round(r["bajo"][:, j].mean(), 4)})
            for var in ("BR", "BT"):
                q = np.percentile(r[var][:, j], pct)
                percentiles.append({"calendario": nc, "cupo": ncu, "variable": var, "anio_1_enero": a,
                                    **{f"p{k}": round(float(v)) for k, v in zip(pct, q)}})
    escribir_csv(out_dir / "resumen.csv", resumen)
    escribir_csv(out_dir / "prob_por_anio.csv", por_anio)
    escribir_csv(out_dir / "percentiles.csv", percentiles)
    texto = tabla_md(resumen, por_anio, percentiles, anios_enero, h0, h1, n_rep, mc["semilla"], seg)
    (out_dir / "resultados.md").write_text(texto, encoding="utf-8")
    print(texto)
    for ncu in cupos:
        graficar_bandas(resultados, cals, ncu, anios_enero, umbral, n_rep, mc["semilla"],
                        out_dir / f"bandas_BR_{ncu}.png")
    print(f"Salidas en {out_dir}")


def escribir_csv(ruta, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def tabla_md(resumen, por_anio, percentiles, anios_enero, h0, h1, n_rep, semilla, seg):
    miles = lambda x: f"{x:,.0f}".replace(",", ".")
    pc = lambda x: f"{100 * x:.1f}%".replace(".", ",")
    L = [f"# Monte Carlo: {n_rep} repeticiones, semilla {semilla} ({seg:.1f} s)\n",
         f"Probabilidad de que la BR al 1 de enero quede bajo 600.000 t en algún año {h0}-{h1} "
         "(otras remociones base).\n",
         "| Calendario | Cupo | P(bajo 600 mil t) | BR mediana 2035 (t) | BR p10 2035 (t) | Mediana del mínimo de BR (t) |",
         "|---|---|---|---|---|---|"]
    for r in resumen:
        L.append(f"| {cal.ETIQUETAS[r['calendario']]} | {r['cupo']} | {pc(r['prob_bajo_umbral_algun_anio'])} | "
                 f"{miles(r['BR_mediana_2035_t'])} | {miles(r['BR_p10_2035_t'])} | {miles(r['BR_minima_mediana_t'])} |")
    L += ["\n## Repeticiones colapsadas (no se pudo pescar el total en algún mes del horizonte)\n",
          "| Calendario | Cupo | Repeticiones colapsadas |", "|---|---|---|"]
    for r in resumen:
        L.append(f"| {cal.ETIQUETAS[r['calendario']]} | {r['cupo']} | {r['repeticiones_colapsadas']} de {n_rep} |")
    L += ["\n## Probabilidad de BR bajo 600.000 t, año por año (1 de enero)\n",
          "| Calendario | Cupo | " + " | ".join(str(a) for a in anios_enero) + " |",
          "|---|---|" + "---|" * len(anios_enero)]
    for r in resumen:
        vals = [x["prob_bajo_umbral"] for x in por_anio
                if x["calendario"] == r["calendario"] and x["cupo"] == r["cupo"]]
        L.append(f"| {cal.ETIQUETAS[r['calendario']]} | {r['cupo']} | " + " | ".join(pc(v) for v in vals) + " |")
    L += ["\n## Percentiles de BR (miles de t) al 1 de enero\n",
          "| Calendario | Cupo | Año | p10 | p25 | p50 | p75 | p90 |", "|---|---|---|---|---|---|---|---|"]
    for x in percentiles:
        if x["variable"] == "BR" and x["anio_1_enero"] >= h0:
            L.append(f"| {cal.ETIQUETAS[x['calendario']]} | {x['cupo']} | {x['anio_1_enero']} | "
                     + " | ".join(f"{x[k] / 1000:.0f}" for k in ("p10", "p25", "p50", "p75", "p90")) + " |")
    return "\n".join(L) + "\n"


def graficar_bandas(resultados, cals, ncu, anios_enero, umbral, n_rep, semilla, ruta):
    AZUL, TXT, TXT2, GRILLA = "#257de0", "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({"font.size": 12, "axes.edgecolor": TXT2, "axes.labelcolor": TXT,
                         "xtick.color": TXT2, "ytick.color": TXT2, "text.color": TXT})
    fig, ejes = plt.subplots(2, 2, figsize=(13, 8.5), sharex=True, sharey=True)
    tope = max(np.percentile(r["BR"], 90, axis=0).max() for (nc, c), r in resultados.items() if c == ncu) / 1000 * 1.05
    for ax, nc in zip(ejes.flat, cals):
        BR = resultados[(nc, ncu)]["BR"] / 1000
        q = np.percentile(BR, [10, 25, 50, 75, 90], axis=0)
        ax.fill_between(anios_enero, q[0], q[4], color=AZUL, alpha=0.18, lw=0, label="Percentiles 10-90")
        ax.fill_between(anios_enero, q[1], q[3], color=AZUL, alpha=0.38, lw=0, label="Percentiles 25-75")
        ax.plot(anios_enero, q[2], color=AZUL, lw=2, label="Mediana")
        ax.axhline(umbral / 1000, color=TXT, lw=1.2, ls="--")
        ax.text(anios_enero[0], umbral / 1000 - tope * 0.02, "600 mil t", color=TXT, fontsize=10, va="top")
        ax.axvspan(anios_enero[0] - 0.3, 2025.5, color="#f2f2f2", lw=0, zorder=0)
        p_bajo = resultados[(nc, ncu)]["bajo"][:, [2026 <= a <= 2035 for a in anios_enero]].any(axis=1).mean()
        ax.set_title(f"{cal.ETIQUETAS[nc]}: P(bajo umbral 2026-2035) = {100 * p_bajo:.1f}%".replace(".", ","),
                     loc="left", fontsize=13)
        ax.set_ylim(0, tope)
        ax.grid(axis="y", color=GRILLA, lw=1)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    for ax in ejes[:, 0]:
        ax.set_ylabel("Biomasa reproductiva (miles de t)")
    for ax in ejes[1, :]:
        ax.set_xlabel("1 de enero de cada año (sombreado: 2024-2025, cupo real)")
        ax.set_xticks(anios_enero[::2])
    h, l = ejes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.935), ncol=3, frameon=False, fontsize=11)
    fig.suptitle(f"Biomasa reproductiva simulada por calendario. {ETIQ_CUPO[ncu]}, otras remociones base",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.01, 0.01, FUENTE.format(n=n_rep, s=semilla), fontsize=9, color=TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
