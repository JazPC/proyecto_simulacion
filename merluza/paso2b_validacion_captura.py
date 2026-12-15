"""Paso 2b: validación de la captura del modelo contra la Tabla 9 del ITO 047/25.

Para cada año 2015-2024 parte del vector de enero de la Tabla 12, aplica el f de ese año
(Tabla 11) repartido con el perfil histórico, y compara la captura del modelo (número por
edad y toneladas) con la captura total de la Tabla 9. Cada año se corre por separado, así se
prueba solo la ecuación de captura, sin arrastrar errores de años anteriores.

Salidas: salidas/validacion_captura.csv, salidas/validacion_captura.md, salidas/validacion_captura.png
Uso:  python paso2b_validacion_captura.py
"""
import csv
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import motor as m

ANIOS = range(2015, 2025)
COLS_T9 = ["C1_miles", "C2_miles", "C3_miles", "C4_miles", "C5_miles", "C6_miles", "C7mas_miles"]
FUENTE = ("Fuente: INIDEP ITO 047/25, Tablas 9, 11 y 12; pesos Renzi y Santos (2018). "
          "Modelo: cálculo propio, f de cada año repartido con el perfil histórico de desembarques.")


def leer_tabla9(cfg):
    return {int(r["anio"]): {"C": np.array([float(r[c]) for c in COLS_T9]),
                             "t": float(r["captura_total_t"])}
            for r in m.leer_csv(m.ruta_dato(cfg, "tabla9"))}


def captura_modelo(cfg, t12, p, anio):
    """Captura de un año desde el vector de enero de la Tabla 12: (número por edad, toneladas)."""
    perfil = np.array(cfg["pesca"]["perfil_historico_pct"]) / sum(cfg["pesca"]["perfil_historico_pct"])
    N, C_num, C_t = np.array(t12[anio]["N"]), np.zeros(m.N_EDADES), 0.0
    for mes in range(12):
        N, c, ct = m.paso_mes(N, t12[anio]["f"] * perfil[mes], p, mes)
        C_num += c
        C_t += ct
    return C_num, C_t


def comparar(cfg):
    t12, t9 = m.leer_tabla12(cfg), leer_tabla9(cfg)
    p = m.Parametros.desde_config(cfg)
    filas = []
    for a in ANIOS:
        C_num, C_t = captura_modelo(cfg, t12, p, a)
        obs = t9[a]
        dif_prop = 100 * (C_num / C_num.sum() - obs["C"] / obs["C"].sum())
        filas.append({
            "anio": a,
            "numero_T9_miles": round(obs["C"].sum()), "numero_modelo_miles": round(C_num.sum()),
            "numero_error_pct": round(100 * (C_num.sum() / obs["C"].sum() - 1), 1),
            "captura_T9_t": round(obs["t"]), "captura_modelo_t": round(C_t),
            "captura_error_pct": round(100 * (C_t / obs["t"] - 1), 1),
            "peso_medio_T9_kg": round(obs["t"] / obs["C"].sum(), 3),
            "peso_medio_modelo_kg": round(C_t / C_num.sum(), 3),
            "max_dif_proporcion_edad_pp": round(float(np.abs(dif_prop).max()), 1),
            **{f"modelo_edad{e}_miles": round(x) for e, x in zip(m.EDADES, C_num)},
            **{f"T9_edad{e}_miles": round(x) for e, x in zip(m.EDADES, obs["C"])},
        })
    return filas


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    out_dir = m.AQUI / cfg["archivos"]["salidas"]
    out_dir.mkdir(exist_ok=True)
    filas = comparar(cfg)
    with open(out_dir / "validacion_captura.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    miles = lambda x: f"{x:,.0f}".replace(",", ".")
    num = lambda x, d=1: f"{x:+.{d}f}".replace(".", ",")
    lin = ["| Año | Peces T9 (miles) | Peces modelo | Error | Captura T9 (t) | Captura modelo (t) | Error | Peso medio T9 / modelo (kg) | Máx. dif. proporción por edad (pp) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in filas:
        lin.append(f"| {r['anio']} | {miles(r['numero_T9_miles'])} | {miles(r['numero_modelo_miles'])} | {num(r['numero_error_pct'])}% | "
                   f"{miles(r['captura_T9_t'])} | {miles(r['captura_modelo_t'])} | {num(r['captura_error_pct'])}% | "
                   f"{str(r['peso_medio_T9_kg']).replace('.', ',')} / {str(r['peso_medio_modelo_kg']).replace('.', ',')} | "
                   f"{str(r['max_dif_proporcion_edad_pp']).replace('.', ',')} |")
    en = np.array([r["numero_error_pct"] for r in filas])
    et = np.array([r["captura_error_pct"] for r in filas])
    lin.append(f"\nError medio 2015-2024: número {en.mean():+.1f}% (rango {en.min():+.1f} a {en.max():+.1f}), "
               f"toneladas {et.mean():+.1f}% (rango {et.min():+.1f} a {et.max():+.1f}).")
    texto = "\n".join(lin) + "\n"
    (out_dir / "validacion_captura.md").write_text(texto, encoding="utf-8")
    print(texto)
    grafico(filas, out_dir / "validacion_captura.png")


def grafico(filas, ruta):
    AZUL, NARANJA, TXT, TXT2, GRILLA = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({"font.size": 12, "axes.edgecolor": TXT2, "axes.labelcolor": TXT,
                         "xtick.color": TXT2, "ytick.color": TXT2, "text.color": TXT})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.8), gridspec_kw={"width_ratios": [1.3, 1]})
    anios = [r["anio"] for r in filas]
    ax1.plot(anios, [r["captura_T9_t"] / 1000 for r in filas], color=NARANJA, lw=0, marker="o", ms=12,
             label="INIDEP, captura total (Tabla 9)")
    ax1.plot(anios, [r["captura_modelo_t"] / 1000 for r in filas], color=AZUL, lw=2, marker="s", ms=6,
             label="Modelo")
    ax1.set_ylim(0, max(r["captura_modelo_t"] for r in filas) / 1000 * 1.15)
    ax1.set_title("Captura total por año", loc="left", fontsize=14)
    ax1.set_ylabel("Miles de toneladas")
    ax1.set_xlabel("Año")
    ax1.set_xticks(anios)
    ax1.tick_params(axis="x", labelrotation=45)
    ax1.legend(loc="lower right", frameon=False, fontsize=10.5)

    ult = filas[-1]
    x = np.arange(m.N_EDADES)
    ax2.bar(x - 0.2, [ult[f"T9_edad{e}_miles"] / 1000 for e in m.EDADES], 0.38, color=NARANJA, label="INIDEP (Tabla 9)")
    ax2.bar(x + 0.2, [ult[f"modelo_edad{e}_miles"] / 1000 for e in m.EDADES], 0.38, color=AZUL, label="Modelo")
    ax2.set_xticks(x, m.EDADES)
    ax2.set_title(f"Captura por edad, {ult['anio']}", loc="left", fontsize=14)
    ax2.set_xlabel("Edad (años)")
    ax2.set_ylabel("Millones de peces")
    ax2.legend(frameon=False, fontsize=10.5)
    for ax in (ax1, ax2):
        ax.grid(axis="y", color=GRILLA, lw=1)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.suptitle("Merluza común, stock sur: captura del modelo contra la captura total del INIDEP",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.01, 0.01, FUENTE, fontsize=9, color=TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)
    print(f"Gráfico: {ruta}")


if __name__ == "__main__":
    main()
