"""Paso 2: validación del motor contra INIDEP (ITO 047/25, Tablas 11 y 12).

Corre el modelo 2015-2024 con el reclutamiento (Tabla 11) y el f anual (Tabla 11) reales,
partiendo del vector de números por edad de enero de 2015 (Tabla 12), y compara la biomasa
total y reproductiva al 1 de enero con las de la Tabla 11.
Además: validación fuera de muestra (S estimada con 2005-2019, proyección 2020-2024).

Salidas en salidas/: validacion_2015_2024.csv, validacion_2015_2024.md, validacion_2015_2024.png
Uso:  python paso2_validacion.py
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import motor as m

FUENTE = ("Fuente: INIDEP ITO 047/25, Tablas 11 y 12; pesos Renzi y Santos (2018); "
          "madurez Suby y Santos (2024). Modelo: cálculo propio.")


def correr(cfg, t11, t12, p, anio_ini, anio_fin):
    anios = list(range(anio_ini, anio_fin + 1))
    perfil = np.array(cfg["pesca"]["perfil_historico_pct"]) / sum(cfg["pesca"]["perfil_historico_pct"])
    return m.proyectar(N_enero_inicial=t12[anio_ini]["N"], p=p, anios=anios,
                       reclutas={a: t11[a]["R"] for a in anios},
                       f_por_anio={a: t12[a]["f"] for a in anios}, reparto_mensual=perfil)


def desembarques_anuales_S41(cfg) -> dict[int, float]:
    tot, meses = defaultdict(float), defaultdict(int)
    for r in m.leer_csv(m.ruta_dato(cfg, "desembarques")):
        if r["mes_completo"] == "1":
            tot[int(r["anio"])] += float(r["S41_t"])
            meses[int(r["anio"])] += 1
    return {a: v for a, v in tot.items() if meses[a] == 12}


def err(mod, obs):
    return 100.0 * (mod / obs - 1.0)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    v = cfg["validacion"]
    t11, t12 = m.leer_tabla11(cfg), m.leer_tabla12(cfg)
    M = cfg["biologia"]["M_anual"]
    out_dir = m.AQUI / cfg["archivos"]["salidas"]
    out_dir.mkdir(exist_ok=True)

    # --- selectividad: reproducir la estimación del ENCARGO y ajustar la logística
    s_cfg = cfg["selectividad"]
    med, _, _ = m.estimar_selectividad(t12, M, *s_cfg["anios_estimacion"])
    a50, delta = m.ajustar_logistica(s_cfg["mediana_por_edad"][:5])
    p = m.Parametros.desde_config(cfg)
    print("Selectividad")
    print("  mediana recalculada 2005-2023 (edades 1-5):", np.round(med, 3))
    print("  mediana del ENCARGO (config)              :", s_cfg["mediana_por_edad"][:5])
    print(f"  logística ajustada: a50 = {a50:.3f} años, delta = {delta:.3f} años")
    print("  S usada (", s_cfg["forma"], "):", np.round(p.selectividad, 3))

    # --- validación principal 2015-2024
    res = correr(cfg, t11, t12, p, v["anio_inicio"], v["anio_fin"])

    # --- fuera de muestra: S estimada solo con 2005-2019, arranque en 2020
    med_fm, _, _ = m.estimar_selectividad(t12, M, *v["fuera_muestra_estimacion"])
    med_fm = np.append(med_fm, [1.0, 1.0])   # 6 y 7+ = 1,00 como indica el ENCARGO
    S_fm = m.selectividad_desde_valores(med_fm, s_cfg["forma"])
    p_fm = m.Parametros.desde_config(cfg, selectividad=S_fm)
    res_fm = {r["anio"]: r for r in correr(cfg, t11, t12, p_fm, v["fuera_muestra_inicio"], v["anio_fin"])}
    print("  S fuera de muestra (2005-2019):", np.round(S_fm, 3))

    desemb = desembarques_anuales_S41(cfg)
    umbral = cfg["biologia"]["umbral_BR_t"]

    # --- tabla
    filas = []
    for r in res:
        a = r["anio"]
        fm = res_fm.get(a)
        filas.append({
            "anio": a, "f": t12[a]["f"], "R_miles": t11[a]["R"],
            "BT_INIDEP_t": t11[a]["BT"], "BT_modelo_t": round(r["BT"]), "BT_error_pct": round(err(r["BT"], t11[a]["BT"]), 2),
            "BR_INIDEP_t": t11[a]["BR"], "BR_modelo_t": round(r["BR"]), "BR_error_pct": round(err(r["BR"], t11[a]["BR"]), 2),
            "BR_modelo_bajo_umbral": r["BR"] < umbral,
            "BT_fuera_muestra_error_pct": "" if fm is None else round(err(fm["BT"], t11[a]["BT"]), 2),
            "BR_fuera_muestra_error_pct": "" if fm is None else round(err(fm["BR"], t11[a]["BR"]), 2),
            "captura_modelo_t": round(r["captura_t"]),
            "desembarque_S41_MAGyP_t": round(desemb[a]) if a in desemb else "",
        })
    with open(out_dir / "validacion_2015_2024.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    miles = lambda x: f"{x:,.0f}".replace(",", ".")
    pct = lambda x: "" if x == "" else f"{x:+.2f}".replace(".", ",")
    lineas = ["| Año | f | BT INIDEP (t) | BT modelo (t) | Error BT | BR INIDEP (t) | BR modelo (t) | Error BR | Captura modelo (t) | Desemb. S41 (t) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in filas:
        d = r["desembarque_S41_MAGyP_t"]
        lineas.append(f"| {r['anio']} | {str(r['f']).replace('.', ',')} | {miles(r['BT_INIDEP_t'])} | {miles(r['BT_modelo_t'])} | "
                      f"{pct(r['BT_error_pct'])}% | {miles(r['BR_INIDEP_t'])} | {miles(r['BR_modelo_t'])} | "
                      f"{pct(r['BR_error_pct'])}% | {miles(r['captura_modelo_t'])} | {miles(d) if d != '' else '—'} |")
    eBT = np.array([r["BT_error_pct"] for r in filas[1:]])
    eBR = np.array([r["BR_error_pct"] for r in filas[1:]])
    resumen = (f"\nError absoluto medio 2016-2024: BT {np.mean(abs(eBT)):.2f}%, BR {np.mean(abs(eBR)):.2f}%. "
               f"Máximo: BT {np.max(abs(eBT)):.2f}%, BR {np.max(abs(eBR)):.2f}%.")
    fm_bt = [abs(r["BT_fuera_muestra_error_pct"]) for r in filas if r["BT_fuera_muestra_error_pct"] != "" and r["anio"] > v["fuera_muestra_inicio"]]
    fm_br = [abs(r["BR_fuera_muestra_error_pct"]) for r in filas if r["BR_fuera_muestra_error_pct"] != "" and r["anio"] > v["fuera_muestra_inicio"]]
    resumen += (f"\nFuera de muestra (S con 2005-2019, arranque 2020), 2021-2024: error máximo BT {max(fm_bt):.2f}%, "
                f"BR {max(fm_br):.2f}%.")
    texto = "\n".join(lineas) + "\n" + resumen + "\n"
    (out_dir / "validacion_2015_2024.md").write_text(texto, encoding="utf-8")
    print()
    print(texto)

    grafico(res, res_fm, t11, umbral, out_dir / "validacion_2015_2024.png")


def grafico(res, res_fm, t11, umbral, ruta):
    # Paleta categórica por defecto (skill dataviz), modo claro: slot 1 azul, slot 2 naranja, slot 3 aqua.
    AZUL, NARANJA, AQUA = "#257de0", "#f47230", "#00b894"
    TXT, TXT2, GRILLA = "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({"font.size": 12, "axes.edgecolor": TXT2, "axes.labelcolor": TXT,
                         "xtick.color": TXT2, "ytick.color": TXT2, "text.color": TXT})
    anios = [r["anio"] for r in res]
    fm_anios = sorted(res_fm)
    fig, ejes = plt.subplots(2, 2, figsize=(13, 8.5), sharex=True,
                             gridspec_kw={"height_ratios": [2.2, 1]})
    for col, clave, titulo in [(0, "BT", "Biomasa total"), (1, "BR", "Biomasa reproductiva")]:
        ax, axe = ejes[0, col], ejes[1, col]
        obs = np.array([t11[a][clave] for a in anios])
        mod = np.array([r[clave] for r in res])
        fm = np.array([res_fm[a][clave] for a in fm_anios])
        obs_fm = np.array([t11[a][clave] for a in fm_anios])
        ax.plot(anios, obs / 1000, color=NARANJA, lw=0, marker="o", ms=13, alpha=0.9,
                label="INIDEP (Tabla 11)", zorder=2)
        ax.plot(anios, mod / 1000, color=AZUL, lw=2, marker="s", ms=6,
                label="Modelo, arranque enero 2015", zorder=4)
        ax.plot(fm_anios, fm / 1000, color=AQUA, lw=2, ls="--", marker="^", ms=7,
                label="Modelo fuera de muestra (S estimada 2005-2019, arranque enero 2020)", zorder=5)
        if clave == "BR":
            ax.axhline(umbral / 1000, color=TXT2, lw=1, ls=":")
            ax.text(anios[-1] + 0.3, umbral / 1000, "umbral\n600 mil t", color=TXT2,
                    fontsize=10, va="center", ha="left")
            ax.set_ylim(bottom=min(obs.min(), umbral) / 1000 - 40)
        ax.set_title(f"{titulo} al 1 de enero", loc="left", fontsize=14, color=TXT)
        ax.set_ylabel("Miles de toneladas")
        axe.axhline(0, color=TXT2, lw=1)
        axe.plot(anios, 100 * (mod / obs - 1), color=AZUL, lw=2, marker="s", ms=6)
        axe.plot(fm_anios, 100 * (fm / obs_fm - 1), color=AQUA, lw=2, ls="--", marker="^", ms=7)
        axe.set_ylim(-1, 1)
        axe.set_ylabel("Error vs INIDEP (%)")
        axe.set_xlabel("Año")
        axe.set_xticks(anios)
        axe.tick_params(axis="x", labelrotation=45)
        for a_ in (ax, axe):
            a_.grid(axis="y", color=GRILLA, lw=1)
            for s in ("top", "right"):
                a_.spines[s].set_visible(False)
    manejadores, etiquetas = ejes[0, 0].get_legend_handles_labels()
    fig.legend(manejadores, etiquetas, loc="upper left", bbox_to_anchor=(0.01, 0.935), ncol=3,
               frameon=False, fontsize=10.5)
    fig.suptitle("Merluza común, stock sur de 41° S: modelo contra INIDEP (2015-2024)",
                 x=0.01, ha="left", fontsize=16, fontweight="bold")
    fig.text(0.01, 0.01, FUENTE, fontsize=9, color=TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 0.97, 0.90))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)
    print(f"Gráfico: {ruta}")


if __name__ == "__main__":
    main()
