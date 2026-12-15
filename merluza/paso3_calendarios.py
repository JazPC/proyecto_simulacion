"""Paso 3a: calendarios de pesca (parejo, histórico, concentrado sep-nov, evitando dic-ene),
con el cupo base y con +20%.

1) Tabla de toneladas por mes de cada calendario y cupo.
2) Chequeo determinístico de un año: desde enero de 2024 (Tabla 12) se pesca cada calendario
   con Baranov mes a mes; se informa la F mensual resuelta, su suma anual y la BR del 1 de enero
   siguiente. Todavía SIN otras remociones ni agrupamiento (eso es el paso de otras remociones).

Salidas: salidas/calendarios_toneladas.csv, salidas/calendarios_chequeo_un_anio.csv,
         salidas/calendarios.png
Uso:  python paso3_calendarios.py
"""
import csv
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import calendarios as cal
import motor as m

ANIO_CHEQUEO = 2024
FUENTE = ("Fuente: perfil de desembarques zona S 41 (cálculo propio con datos MAGyP 2022-2025); "
          "cupo 2026: Res. CFP 16/2025. Concentrado: 60% en sep-nov (supuesto de diseño).")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    out_dir = m.AQUI / cfg["archivos"]["salidas"]
    out_dir.mkdir(exist_ok=True)
    cals, cupos = cal.todos(cfg), cal.cupos(cfg)

    # 1) toneladas por mes
    filas = []
    for nc, frac in cals.items():
        for ncu, cupo in cupos.items():
            filas.append({"calendario": nc, "cupo": ncu, "total_t": round(cupo),
                          **{mes: round(cupo * f) for mes, f in zip(cal.MESES, frac)}})
    with open(out_dir / "calendarios_toneladas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    print("Fracción del cupo por mes (%)")
    print(f"{'':22s}" + "".join(f"{x:>6s}" for x in cal.MESES))
    for nc, frac in cals.items():
        print(f"{cal.ETIQUETAS[nc]:22s}" + "".join(f"{100 * x:6.1f}" for x in frac))
    miles = lambda x: f"{x:,.0f}".replace(",", ".")
    print(f"\nCupo base {miles(cupos['base'])} t; cupo +20% {miles(cupos['mas20'])} t")

    # 2) chequeo de un año con Baranov
    t12 = m.leer_tabla12(cfg)
    p = m.Parametros.desde_config(cfg)
    N0 = t12[ANIO_CHEQUEO]["N"]
    chequeo = []
    print(f"\nUn año desde enero {ANIO_CHEQUEO} (Tabla 12), solo el cupo, sin otras remociones ni agrupamiento")
    print(f"{'':22s}{'cupo':>7s}{'suma F mes':>12s}{'F mes máx':>11s}{'BR 1/1 sig. (t)':>17s}")
    for nc, frac in cals.items():
        for ncu, cupo in cupos.items():
            N_fin, F, C = m.simular_anio(N0, p, captura_mensual_t=cupo * frac)
            BR_sig = m.biomasa_reproductiva(m.envejecer(N_fin, 0.0), p)  # la edad 1 no es madura
            assert np.allclose(C, cupo * frac)
            chequeo.append({"calendario": nc, "cupo": ncu, "captura_t": round(C.sum()),
                            "suma_F_mensual": round(F.sum(), 4), "F_mensual_max": round(F.max(), 4),
                            "BR_enero_siguiente_t": round(BR_sig),
                            **{f"F_{mes}": round(x, 4) for mes, x in zip(cal.MESES, F)}})
            print(f"{cal.ETIQUETAS[nc]:22s}{ncu:>7s}{F.sum():12.3f}{F.max():11.3f}"
                  f"{BR_sig:17,.0f}".replace(",", "."))
    with open(out_dir / "calendarios_chequeo_un_anio.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(chequeo[0]))
        w.writeheader()
        w.writerows(chequeo)

    grafico(cals, cupos, out_dir / "calendarios.png")


def grafico(cals, cupos, ruta):
    AZUL, TXT, TXT2, GRILLA = "#257de0", "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({"font.size": 12, "axes.edgecolor": TXT2, "axes.labelcolor": TXT,
                         "xtick.color": TXT2, "ytick.color": TXT2, "text.color": TXT})
    fig, ejes = plt.subplots(2, 2, figsize=(13, 8), sharey=True, sharex=True)
    tope = max(f.max() for f in cals.values()) * cupos["base"] / 1000 * 1.15
    for ax, (nc, frac) in zip(ejes.flat, cals.items()):
        t = frac * cupos["base"] / 1000
        ax.bar(range(12), t, color=AZUL, width=0.8)
        for i, v in enumerate(t):
            if v > 0:
                ax.text(i, v + tope * 0.01, f"{v:.0f}", ha="center", va="bottom", fontsize=9, color=TXT2)
        ax.set_title(cal.ETIQUETAS[nc], loc="left", fontsize=14)
        ax.set_xticks(range(12), cal.MESES)
        ax.set_ylim(0, tope)
        ax.grid(axis="y", color=GRILLA, lw=1)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    for ax in ejes[:, 0]:
        ax.set_ylabel("Miles de toneladas por mes")
    fig.suptitle(f"Calendarios de pesca del cupo base ({cupos['base'] / 1000:.0f} mil t). "
                 "Con cupo +20% cada barra se multiplica por 1,2",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.01, 0.01, FUENTE, fontsize=9, color=TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)
    print(f"\nGráfico: {ruta}")


if __name__ == "__main__":
    main()
