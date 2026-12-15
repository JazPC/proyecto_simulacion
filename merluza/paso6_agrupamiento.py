"""Paso 6: hipótesis de agrupamiento al desovar (SUPUESTO sin fuente).

En noviembre-abril la capturabilidad se multiplica por 1,0 / 1,5 / 2,0. Se corren las mismas
1.000 repeticiones del paso 5 (misma semilla y misma serie de reclutamientos para todas las
combinaciones), con los cuatro calendarios, los dos cupos y otras remociones mitad y base, y con
las dos formas de aplicar el multiplicador ([agrupamiento].formas en config.toml).

Ojo con la interpretación: el cupo se pesca entero, en toneladas. Si el multiplicador es igual para
todas las edades, la F efectiva que hace falta para sacar esas toneladas es la misma (Baranov) y la
biomasa no cambia; solo cambia el esfuerzo (que importa en el margen, paso 7) y el tope de esfuerzo
después de un colapso. Si el multiplicador afecta solo a los desovantes, cambia QUÉ peces se pescan
en noviembre-abril, y entonces sí cambia la biomasa reproductiva.

Salidas en salidas/agrupamiento_<repeticiones>/: tabla (CSV y MD) y gráfico (PNG).
Uso:  python paso6_agrupamiento.py [--reps N]
"""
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
import paso5_montecarlo as mc
import remociones as rem

ETIQ_FORMA = {"todas": "todas las edades", "desovantes": "solo desovantes"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    ag = cfg["agrupamiento"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=cfg["montecarlo"]["repeticiones"])
    n_rep = ap.parse_args().reps
    out_dir = m.AQUI / cfg["archivos"]["salidas"] / f"agrupamiento_{n_rep}"
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    p = m.Parametros.desde_config(cfg)
    N0, R, anios = mc.preparar(cfg, n_rep)
    anios_enero = anios + [anios[-1] + 1]
    h0, h1 = cfg["montecarlo"]["horizonte"]
    en_h = np.array([h0 <= a <= h1 for a in anios_enero])
    umbral = cfg["biologia"]["umbral_BR_t"]
    base = rem.otras_remociones_base(cfg)
    f_tope, _ = mc.f_max_historica(cfg)
    cals, cupos = cal.todos(cfg), cal.cupos(cfg)

    res = {}
    for forma in ag["formas"]:
        for mult in ag["multiplicadores"]:
            mult_mes = m.multiplicador_agrupamiento(mult, ag["meses"], forma, p.maduros)
            for fac in ag["otras_factores"]:
                for ncu, cupo in cupos.items():
                    for nc, frac in cals.items():
                        BR, _, ac, _ = mc.correr(cfg, p, N0, R, anios, frac, cupo, base * fac, f_tope, mult_mes)
                        bajo = mc.bajo_umbral(BR, ac, anios_enero, umbral)
                        res[(forma, mult, fac, ncu, nc)] = dict(
                            algun=bajo[:, en_h].any(axis=1), colapsos=int(((ac >= h0) & (ac <= h1)).sum()),
                            BR_p50_2035=float(np.median(BR[:, anios_enero.index(h1)])))
    seg = time.perf_counter() - t0

    z = cfg["montecarlo"]["z_intervalo"]
    filas, L = [], []
    pc = lambda x: f"{100 * x:.1f}".replace(".", ",")
    L.append(f"# Agrupamiento al desovar: {n_rep} repeticiones, semilla {cfg['montecarlo']['semilla']} "
             f"(simulación: {seg:.0f} s)\n")
    L.append("Probabilidad de BR al 1 de enero bajo 600.000 t en algún año "
             f"{h0}-{h1}. Multiplicador de capturabilidad en nov-abr: SUPUESTO sin fuente. "
             f"± = {str(z).replace('.', ',')} x error estándar (binomial en cada probabilidad, apareado en la diferencia).\n")
    for forma in ag["formas"]:
        for fac in ag["otras_factores"]:
            for ncu in cupos:
                L.append(f"## Agrupamiento de {ETIQ_FORMA[forma]}, otras remociones "
                         f"{mc.ETIQ_OTRAS[fac]}, {mc.ETIQ_CUPO[ncu]}\n")
                L.append("| Calendario | " + " | ".join(f"x{str(x).replace('.', ',')}" for x in ag["multiplicadores"]) + " |")
                L.append("|---|" + "---|" * len(ag["multiplicadores"]))
                for nc in cals:
                    celdas = []
                    for mult in ag["multiplicadores"]:
                        r = res[(forma, mult, fac, ncu, nc)]
                        pr, ee = mc.prob_y_ee(r["algun"])
                        celdas.append(f"{pc(pr)}% (± {pc(z * ee)})")
                        filas.append({"forma": forma, "multiplicador": mult, "otras_remociones": mc.ETIQ_OTRAS[fac],
                                      "cupo": ncu, "calendario": nc, "prob_bajo_umbral": round(pr, 4),
                                      "ee_binomial": round(ee, 4), "repeticiones_colapsadas": r["colapsos"],
                                      "BR_p50_2035_t": round(r["BR_p50_2035"])})
                    L.append(f"| {cal.ETIQUETAS[nc]} | " + " | ".join(celdas) + " |")
                dif, mejor_fila = [], []
                for mult in ag["multiplicadores"]:
                    ps = {nc: res[(forma, mult, fac, ncu, nc)]["algun"] for nc in cals}
                    mejor = min(ps, key=lambda k: ps[k].mean())
                    peor = max(ps, key=lambda k: ps[k].mean())
                    d = ps[peor].mean() - ps[mejor].mean()
                    ee_ap = mc.ee_diferencia_apareada(ps[peor], ps[mejor]) if d > 0 else 0.0
                    dif.append(f"{pc(d)} pp (± {pc(z * ee_ap)})")
                    mejor_fila.append("empate" if d == 0 else f"mejor: {cal.ETIQUETAS[mejor]}, peor: {cal.ETIQUETAS[peor]}")
                    filas.append({"forma": forma, "multiplicador": mult, "otras_remociones": mc.ETIQ_OTRAS[fac],
                                  "cupo": ncu, "calendario": "peor_menos_mejor", "prob_bajo_umbral": round(d, 4),
                                  "ee_binomial": round(ee_ap, 4), "repeticiones_colapsadas": "",
                                  "BR_p50_2035_t": "", "mejor": "empate" if d == 0 else mejor,
                                  "peor": "empate" if d == 0 else peor})
                L.append("| **Peor − mejor** | " + " | ".join(dif) + " |")
                L.append("| | " + " | ".join(mejor_fila) + " |\n")
    texto = "\n".join(L)
    (out_dir / "resultados.md").write_text(texto, encoding="utf-8")
    mc.escribir_csv(out_dir / "tabla_agrupamiento.csv", filas)
    print(texto)
    graficar(res, cfg, cals, z, n_rep, out_dir / "prob_vs_multiplicador.png")
    print(f"Tiempo de simulación: {seg:.1f} s. Salidas en {out_dir}")


def graficar(res, cfg, cals, z, n_rep, ruta):
    """Probabilidad contra multiplicador, otras remociones base, una línea por calendario;
    paneles: forma de agrupamiento x cupo."""
    ag = cfg["agrupamiento"]
    h0, h1 = cfg["montecarlo"]["horizonte"]
    mc.estilo()
    fig, ejes = plt.subplots(2, 2, figsize=(13, 9), sharex=True)
    x = np.array(ag["multiplicadores"])
    desplaz = np.linspace(-0.03, 0.03, len(cals))
    for i, forma in enumerate(ag["formas"]):
        for j, ncu in enumerate(cal.cupos(cfg)):
            ax = ejes[i, j]
            for k, nc in enumerate(cals):
                pe = [mc.prob_y_ee(res[(forma, mu, 1.0, ncu, nc)]["algun"]) for mu in x]
                ax.errorbar(x + desplaz[k], [100 * a for a, _ in pe], yerr=[100 * z * b for _, b in pe],
                            color=mc.COLOR_CAL[nc], marker=mc.MARCA_CAL[nc], ms=8, lw=2, capsize=3,
                            label=cal.ETIQUETAS[nc])
            ax.set_title(f"Agrupan {ETIQ_FORMA[forma]}, {mc.ETIQ_CUPO[ncu]}", loc="left", fontsize=13)
            ax.set_xticks(x, [f"x{str(v).replace('.', ',')}" for v in x])
            mc.limpiar(ax)
            if j == 0:
                ax.set_ylabel(f"P(BR < 600 mil t en {h0}-{h1}) (%)")
            if i == 1:
                ax.set_xlabel("Multiplicador de capturabilidad en nov-abr (supuesto)")
    h, l = ejes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.935), ncol=4, frameon=False, fontsize=11)
    fig.suptitle("Agrupamiento al desovar: riesgo de caer bajo el umbral (otras remociones base)",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.01, 0.01, mc.FUENTE.format(n=n_rep, s=cfg["montecarlo"]["semilla"])
             + " Multiplicador: supuesto sin fuente.", fontsize=9, color=mc.TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
