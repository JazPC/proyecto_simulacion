"""Paso 5: Monte Carlo de los calendarios de pesca.

- Arranca del vector de enero 2024 (Tabla 12). 2024 y 2025: cupo real x fracción pescada histórica,
  calendario histórico. 2026-2035: cupo del escenario (base o +20%) con cada calendario.
- Otras remociones: reales en 2024; desde 2025, el valor base (promedio 2022-2024) x factor de la
  variante (cero, mitad, base, doble).
- Reclutamiento 2025 en adelante: AR(1) aleatorio desde el R 2024 real. Números aleatorios comunes:
  la misma serie de reclutamientos para todas las combinaciones dentro de cada repetición.
- Biomasa reproductiva (BR) al 1 de enero. Colapso: si un mes no se puede pescar el total, desde
  ese mes la remoción se limita a la f máxima histórica (ver motor.simular_anio_vec y
  tope_mensual_tras_colapso), y la repetición cuenta bajo 600.000 t desde el año del colapso.

Salidas en salidas/montecarlo_<repeticiones>/.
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

ETIQ_CUPO = {"base": "cupo base (370 mil t)", "mas20": "cupo +20% (444 mil t)"}
ETIQ_OTRAS = {0.0: "cero", 0.5: "mitad", 1.0: "base", 2.0: "doble"}
# Paleta categórica por defecto (skill dataviz), slots 1-4, en orden fijo por calendario.
COLOR_CAL = {"parejo": "#257de0", "historico": "#f47230", "concentrado_sep_nov": "#00b894",
             "evitando_dic_ene": "#f2a600"}
MARCA_CAL = {"parejo": "o", "historico": "s", "concentrado_sep_nov": "^", "evitando_dic_ene": "D"}
TXT, TXT2, GRILLA = "#191919", "#666666", "#e6e6e6"
FUENTE = ("Fuente: modelo propio sobre INIDEP ITO 047/25 (Tablas 6, 9, 11, 12); cupo Res. CFP 16/2025; "
          "perfil de desembarques MAGyP. {n} repeticiones, semilla {s}.")


# --------------------------------------------------------------------------- simulación
def preparar(cfg, n_rep):
    mc = cfg["montecarlo"]
    t11, t12 = m.leer_tabla11(cfg), m.leer_tabla12(cfg)
    a_ini, a_fin = mc["anio_inicio"], mc["horizonte"][1]
    r = cfg["reclutamiento"]
    rng = np.random.default_rng(mc["semilla"])
    # Reclutas del 1 de enero de a_ini+1 .. a_fin+1 (el último sirve para la BT del enero final)
    R = m.series_reclutamiento(r["media_miles"], r["sigma"], r["rho"], rng, n_rep,
                               a_fin + 1 - a_ini, np.log(t11[a_ini]["R"]))
    return t12[a_ini]["N"], R, list(range(a_ini, a_fin + 1))


def f_max_historica(cfg) -> tuple[float, int]:
    t12 = m.leer_tabla12(cfg)
    anio = max((a for a in t12 if not np.isnan(t12[a]["f"])), key=lambda a: t12[a]["f"])
    return t12[anio]["f"], anio


def tope_mensual_tras_colapso(f_anual, remocion_mensual_t):
    """F mensual máxima después de un colapso: la f anual máxima histórica repartida por mes con la
    forma de la remoción pedida ese año (calendario argentino + otras remociones):
        F_tope_mes = f_max x remocion_mes / remocion_anual
    Así la suma de las F mensuales del año es f_max, igual que la f anual de la Tabla 12."""
    return m.F_mensual_desde_f_anual(f_anual, remocion_mensual_t)


def correr(cfg, p, N0, R, anios, calendario, cupo_t, otras_t, f_tope, mult_mes=None, registro=None,
           registrar_N=False):
    """Una combinación calendario x cupo x otras remociones, para todas las repeticiones.
    mult_mes: multiplicador de capturabilidad (12,) o (12, 7) (agrupamiento); None = sin agrupamiento.
    registro: lista opcional; si se pasa, se le agrega un dict por año con la F de esfuerzo por mes
    (rep, 12), la captura total por mes (rep, 12), la parte argentina de cada mes (12,) y, si
    registrar_N, los números por edad al inicio de cada mes (rep, 12, 7).
    Devuelve BR y BT al 1 de enero (rep, años+1), año de colapso (rep,; -1 si no colapsa)
    y desembarque argentino por año (rep, años)."""
    mc = cfg["montecarlo"]
    comp = rem.leer_composicion(cfg)
    previo = cal.construir(mc["calendario_previo"], cfg)
    n_rep = R.shape[0]
    N = np.repeat(np.asarray(N0, float)[None, :], n_rep, axis=0)
    BR = np.zeros((n_rep, len(anios) + 1))
    BT = np.zeros_like(BR)
    colapsado = np.zeros(n_rep, bool)
    anio_colapso = np.full(n_rep, -1)
    desemb = np.zeros((n_rep, len(anios)))
    for j, anio in enumerate(anios):
        BR[:, j], BT[:, j] = m.biomasa_reproductiva_vec(N, p), m.biomasa_total_vec(N, p)
        otras_anio = (comp[anio]["remociones_fuera_del_desembarque_argentino_t"]
                      if anio == mc["anio_inicio"] and mc["otras_2024_reales"] else otras_t)
        cal_anio = calendario if anio >= mc["horizonte"][0] else previo
        arg, otras = rem.remocion_mensual(cfg, anio, cal_anio, cupo_t, otras_anio)
        total = arg + otras
        N_mes = np.zeros((n_rep, 12, m.N_EDADES)) if registrar_N else None
        N, F_esf, C, colapsado, mes_col = m.simular_anio_vec(
            N, p, total, mult_captura_mes=mult_mes, colapsado=colapsado,
            F_tope_mensual=tope_mensual_tras_colapso(f_tope, total), N_inicio_mes=N_mes)
        anio_colapso = np.where((anio_colapso < 0) & (mes_col >= 0), anio, anio_colapso)
        # desembarque argentino: su parte de lo pescado en cada mes
        parte_arg = np.divide(arg, total, out=np.zeros(12), where=total > 0)
        desemb[:, j] = (C * parte_arg[None, :]).sum(axis=1)
        if registro is not None:
            registro.append({"anio": anio, "F_esfuerzo": F_esf, "captura_t": C, "parte_arg": parte_arg,
                             "N_mes": N_mes})
        N = m.envejecer_vec(N, R[:, j])
    BR[:, -1], BT[:, -1] = m.biomasa_reproductiva_vec(N, p), m.biomasa_total_vec(N, p)
    return BR, BT, anio_colapso, desemb


def bajo_umbral(BR, anio_colapso, anios_enero, umbral):
    """Matriz booleana (rep, años): BR < umbral, o la repetición colapsó ese año o antes."""
    anios_enero = np.asarray(anios_enero)
    colapsado = (anio_colapso[:, None] >= 0) & (anios_enero[None, :] >= anio_colapso[:, None])
    return (BR < umbral) | colapsado


def correr_todo(cfg, n_rep):
    mc = cfg["montecarlo"]
    p = m.Parametros.desde_config(cfg)
    N0, R, anios = preparar(cfg, n_rep)
    anios_enero = anios + [anios[-1] + 1]
    umbral = cfg["biologia"]["umbral_BR_t"]
    base = rem.otras_remociones_base(cfg)
    f_tope, _ = f_max_historica(cfg)
    h0, h1 = mc["horizonte"]
    en_h = np.array([h0 <= a <= h1 for a in anios_enero])
    res = {}
    for fac in mc["otras_factores"]:
        for ncu, cupo in cal.cupos(cfg).items():
            for nc, frac in cal.todos(cfg).items():
                BR, BT, ac, desemb = correr(cfg, p, N0, R, anios, frac, cupo, base * fac, f_tope)
                bajo = bajo_umbral(BR, ac, anios_enero, umbral)
                res[(nc, ncu, fac)] = dict(BR=BR, BT=BT, anio_colapso=ac, desemb=desemb, bajo=bajo,
                                           algun_anio=bajo[:, en_h].any(axis=1))
    return res, anios_enero, en_h


# --------------------------------------------------------------------------- estadísticas
def prob_y_ee(indicador):
    """Probabilidad y error estándar binomial sqrt(p(1-p)/n)."""
    pr = float(np.mean(indicador))
    return pr, float(np.sqrt(pr * (1 - pr) / len(indicador)))


def ee_diferencia_apareada(ind_a, ind_b):
    """EE de la diferencia de dos probabilidades medidas sobre las MISMAS repeticiones
    (números aleatorios comunes): desvío de (I_a - I_b) / sqrt(n)."""
    d = ind_a.astype(float) - ind_b.astype(float)
    return float(d.std(ddof=1) / np.sqrt(len(d)))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    mc = cfg["montecarlo"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=mc["repeticiones"])
    n_rep = ap.parse_args().reps
    out_dir = m.AQUI / cfg["archivos"]["salidas"] / f"montecarlo_{n_rep}"
    out_dir.mkdir(parents=True, exist_ok=True)
    for viejo in ("bandas_BR_mas20.png", "resumen.csv", "prob_por_anio.csv", "percentiles.csv"):
        (out_dir / viejo).unlink(missing_ok=True)   # salidas del formato anterior

    t0 = time.perf_counter()
    res, anios_enero, en_h = correr_todo(cfg, n_rep)
    seg = time.perf_counter() - t0
    z = mc["z_intervalo"]
    h0, h1 = mc["horizonte"]
    base_t = rem.otras_remociones_base(cfg)
    f_tope, anio_tope = f_max_historica(cfg)
    cals = cfg["calendarios"]["nombres"]
    facs = mc["otras_factores"]

    # resumen largo (una fila por combinación)
    resumen, por_anio, percentiles = [], [], []
    for (nc, ncu, fac), r in res.items():
        pr, ee = prob_y_ee(r["algun_anio"])
        ac = r["anio_colapso"]
        col = ac[ac >= 0]
        j35 = anios_enero.index(h1)
        resumen.append({
            "calendario": nc, "cupo": ncu, "otras_remociones": ETIQ_OTRAS.get(fac, fac),
            "otras_t": round(base_t * fac),
            "prob_bajo_umbral_algun_anio": round(pr, 4), "ee_binomial": round(ee, 4),
            "ic_inf": round(max(0.0, pr - z * ee), 4), "ic_sup": round(min(1.0, pr + z * ee), 4),
            "repeticiones_colapsadas": int(col.size),
            "anio_colapso_mediana": float(np.median(col)) if col.size else "",
            "anio_colapso_min": int(col.min()) if col.size else "",
            "BR_p50_2035_t": round(float(np.median(r["BR"][:, j35]))),
            "desembarque_arg_medio_horizonte_t": round(float(r["desemb"][:, [h0 <= a <= h1 for a in anios_enero[:-1]]].mean())),
        })
        for j, a in enumerate(anios_enero):
            por_anio.append({"calendario": nc, "cupo": ncu, "otras_remociones": ETIQ_OTRAS.get(fac, fac),
                             "anio_1_enero": a, "prob_bajo_umbral": round(float(r["bajo"][:, j].mean()), 4)})
            for var in ("BR", "BT"):
                q = np.percentile(r[var][:, j], mc["percentiles"])
                percentiles.append({"calendario": nc, "cupo": ncu, "otras_remociones": ETIQ_OTRAS.get(fac, fac),
                                    "variable": var, "anio_1_enero": a,
                                    **{f"p{k}": round(float(v)) for k, v in zip(mc["percentiles"], q)}})
    escribir_csv(out_dir / "resumen_combinaciones.csv", resumen)
    escribir_csv(out_dir / "prob_bajo_umbral_por_anio.csv", por_anio)
    escribir_csv(out_dir / "percentiles_biomasa.csv", percentiles)

    # registro del año de colapso de cada repetición
    filas_col = []
    for (nc, ncu, fac), r in res.items():
        for i, a in enumerate(r["anio_colapso"]):
            if a >= 0:
                filas_col.append({"calendario": nc, "cupo": ncu, "otras_remociones": ETIQ_OTRAS.get(fac, fac),
                                  "repeticion": i, "anio_colapso": int(a)})
    escribir_csv(out_dir / "colapsos_por_repeticion.csv", filas_col or [{"calendario": "", "cupo": "",
                 "otras_remociones": "", "repeticion": "", "anio_colapso": ""}])

    # tabla ancha: calendario x variante de otras remociones
    ancha = []
    for ncu in cal.cupos(cfg):
        for nc in cals:
            fila = {"cupo": ncu, "calendario": nc}
            for fac in facs:
                pr, ee = prob_y_ee(res[(nc, ncu, fac)]["algun_anio"])
                fila[f"p_{ETIQ_OTRAS[fac]}"], fila[f"ee_{ETIQ_OTRAS[fac]}"] = round(pr, 4), round(ee, 4)
            ancha.append(fila)
        fila = {"cupo": ncu, "calendario": "mejor_menos_peor"}
        for fac in facs:
            ps = {nc: res[(nc, ncu, fac)]["algun_anio"] for nc in cals}
            mejor = min(ps, key=lambda k: ps[k].mean())
            peor = max(ps, key=lambda k: ps[k].mean())
            fila[f"p_{ETIQ_OTRAS[fac]}"] = round(float(ps[peor].mean() - ps[mejor].mean()), 4)
            fila[f"ee_{ETIQ_OTRAS[fac]}"] = round(ee_diferencia_apareada(ps[peor], ps[mejor]), 4)
            empate = ps[peor].mean() == ps[mejor].mean()
            fila[f"mejor_{ETIQ_OTRAS[fac]}"] = "empate" if empate else mejor
            fila[f"peor_{ETIQ_OTRAS[fac]}"] = "empate" if empate else peor
        ancha.append(fila)
    escribir_csv(out_dir / "tabla_calendario_x_otras.csv", ancha)

    texto = informe_md(res, cfg, cals, facs, n_rep, seg, base_t, f_tope, anio_tope, anios_enero, z)
    (out_dir / "resultados.md").write_text(texto, encoding="utf-8")
    print(texto)
    graficar_bandas(res, cals, "base", 1.0, anios_enero, cfg, n_rep, out_dir / "bandas_BR_cupo_base_otras_base.png")
    graficar_prob_vs_otras(res, cals, facs, base_t, z, cfg, n_rep, out_dir / "prob_vs_otras_remociones.png")
    print(f"Tiempo de simulación: {seg:.1f} s. Salidas en {out_dir}")


# --------------------------------------------------------------------------- salidas
def escribir_csv(ruta, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        campos = list(dict.fromkeys(k for fila in filas for k in fila))   # todas las columnas, en orden
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def pc(x, d=1):
    return f"{100 * x:.{d}f}".replace(".", ",")


def informe_md(res, cfg, cals, facs, n_rep, seg, base_t, f_tope, anio_tope, anios_enero, z):
    mc = cfg["montecarlo"]
    h0, h1 = mc["horizonte"]
    miles = lambda x: f"{x:,.0f}".replace(",", ".")
    L = [f"# Monte Carlo: {n_rep} repeticiones, semilla {mc['semilla']} (simulación: {seg:.1f} s)\n",
         f"Probabilidad de que la biomasa reproductiva al 1 de enero quede bajo 600.000 t en algún año {h0}-{h1}. "
         f"Otras remociones: cero, mitad, base ({miles(base_t)} t/año) y doble. Tras un colapso la remoción se limita "
         f"a f = {str(f_tope).replace('.', ',')} (máximo histórico, {anio_tope}). Entre paréntesis: ± {str(z).replace('.', ',')} x error estándar binomial.\n"]
    for ncu in cal.cupos(cfg):
        L += [f"## Probabilidad por calendario y otras remociones, {ETIQ_CUPO[ncu]}\n",
              "| Calendario | " + " | ".join(f"Otras {ETIQ_OTRAS[f]}" for f in facs) + " |",
              "|---|" + "---|" * len(facs)]
        for nc in cals:
            celdas = []
            for fac in facs:
                pr, ee = prob_y_ee(res[(nc, ncu, fac)]["algun_anio"])
                celdas.append(f"{pc(pr)}% (± {pc(z * ee)})")
            L.append(f"| {cal.ETIQUETAS[nc]} | " + " | ".join(celdas) + " |")
        celdas = []
        for fac in facs:
            ps = {nc: res[(nc, ncu, fac)]["algun_anio"] for nc in cals}
            mejor = min(ps, key=lambda k: ps[k].mean())
            peor = max(ps, key=lambda k: ps[k].mean())
            dif = ps[peor].mean() - ps[mejor].mean()
            ee_ap = ee_diferencia_apareada(ps[peor], ps[mejor])
            celdas.append(f"{pc(dif)} pp (± {pc(z * ee_ap)} apareado)")
        L.append("| **Peor − mejor** | " + " | ".join(celdas) + " |")
        celdas = []
        for fac in facs:
            ps = {nc: res[(nc, ncu, fac)]["algun_anio"].mean() for nc in cals}
            empate = max(ps.values()) == min(ps.values())
            celdas.append("empate" if empate else f"mejor: {cal.ETIQUETAS[min(ps, key=ps.get)]}")
        L.append("| | " + " | ".join(celdas) + " |\n")
    L += ["El ± de cada probabilidad es el error binomial de una proporción con " f"{n_rep} repeticiones. "
          "Para la diferencia entre calendarios se usa el error apareado (las mismas repeticiones y reclutamientos "
          "para todos los calendarios), que es el que corresponde para decidir si la diferencia supera al ruido.\n",
          "## Colapsos (no se pudo pescar el total en algún mes)\n",
          "| Calendario | Cupo | Otras | Repeticiones colapsadas | Mediana del año de colapso | Primer colapso |",
          "|---|---|---|---|---|---|"]
    for ncu in cal.cupos(cfg):
        for fac in facs:
            for nc in cals:
                ac = res[(nc, ncu, fac)]["anio_colapso"]
                col = ac[ac >= 0]
                med = f"{np.median(col):.1f}".replace(".", ",") if col.size else "—"
                L.append(f"| {cal.ETIQUETAS[nc]} | {ncu} | {ETIQ_OTRAS[fac]} | {col.size} de {n_rep} | {med} | "
                         f"{int(col.min()) if col.size else '—'} |")
    L += ["\n## Probabilidad año por año (otras remociones base)\n",
          "| Calendario | Cupo | " + " | ".join(str(a) for a in anios_enero) + " |",
          "|---|---|" + "---|" * len(anios_enero)]
    for ncu in cal.cupos(cfg):
        for nc in cals:
            b = res[(nc, ncu, 1.0)]["bajo"]
            L.append(f"| {cal.ETIQUETAS[nc]} | {ncu} | " + " | ".join(pc(v, 0) + "%" for v in b.mean(axis=0)) + " |")
    L += ["\n## Percentiles de biomasa reproductiva (miles de t), cupo base, otras remociones base\n",
          "| Calendario | Año | p10 | p25 | p50 | p75 | p90 |", "|---|---|---|---|---|---|---|"]
    for nc in cals:
        BR = res[(nc, "base", 1.0)]["BR"]
        for j, a in enumerate(anios_enero):
            if a >= h0:
                q = np.percentile(BR[:, j], mc["percentiles"]) / 1000
                L.append(f"| {cal.ETIQUETAS[nc]} | {a} | " + " | ".join(f"{v:.0f}" for v in q) + " |")
    return "\n".join(L) + "\n"


def estilo():
    plt.rcParams.update({"font.size": 12, "axes.edgecolor": TXT2, "axes.labelcolor": TXT,
                         "xtick.color": TXT2, "ytick.color": TXT2, "text.color": TXT})


def limpiar(ax):
    ax.grid(axis="y", color=GRILLA, lw=1)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def graficar_bandas(res, cals, ncu, fac, anios_enero, cfg, n_rep, ruta):
    estilo()
    AZUL = "#257de0"
    umbral = cfg["biologia"]["umbral_BR_t"] / 1000
    h0, h1 = cfg["montecarlo"]["horizonte"]
    fig, ejes = plt.subplots(2, 2, figsize=(13, 8.5), sharex=True, sharey=True)
    tope = max(np.percentile(res[(nc, ncu, fac)]["BR"], 90, axis=0).max() for nc in cals) / 1000 * 1.05
    for ax, nc in zip(ejes.flat, cals):
        r = res[(nc, ncu, fac)]
        q = np.percentile(r["BR"] / 1000, [10, 25, 50, 75, 90], axis=0)
        ax.axvspan(anios_enero[0] - 0.3, h0 - 0.5, color="#f2f2f2", lw=0, zorder=0)
        ax.fill_between(anios_enero, q[0], q[4], color=AZUL, alpha=0.18, lw=0, label="Percentiles 10-90")
        ax.fill_between(anios_enero, q[1], q[3], color=AZUL, alpha=0.38, lw=0, label="Percentiles 25-75")
        ax.plot(anios_enero, q[2], color=AZUL, lw=2, label="Mediana")
        ax.axhline(umbral, color=TXT, lw=1.2, ls="--")
        ax.text(anios_enero[-1], umbral + tope * 0.015, "600 mil t", color=TXT, fontsize=10, ha="right", va="bottom")
        pr, _ = prob_y_ee(r["algun_anio"])
        ax.set_title(f"{cal.ETIQUETAS[nc]}: P(bajo umbral {h0}-{h1}) = {pc(pr)}%", loc="left", fontsize=13)
        ax.set_ylim(0, tope)
        limpiar(ax)
    for ax in ejes[:, 0]:
        ax.set_ylabel("Biomasa reproductiva (miles de t)")
    for ax in ejes[1, :]:
        ax.set_xlabel("1 de enero de cada año (gris: 2024-2025, cupo real)")
        ax.set_xticks(anios_enero[::2])
    h, l = ejes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.935), ncol=3, frameon=False, fontsize=11)
    fig.suptitle(f"Biomasa reproductiva simulada por calendario: {ETIQ_CUPO[ncu]}, otras remociones {ETIQ_OTRAS[fac]}",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.01, 0.01, FUENTE.format(n=n_rep, s=cfg["montecarlo"]["semilla"]), fontsize=9, color=TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)


def graficar_prob_vs_otras(res, cals, facs, base_t, z, cfg, n_rep, ruta):
    estilo()
    h0, h1 = cfg["montecarlo"]["horizonte"]
    x = np.array(facs) * base_t / 1000
    fig, ejes = plt.subplots(1, 2, figsize=(13, 6), sharey=True)
    desplaz = np.linspace(-6, 6, len(cals))   # separa un poco los puntos para que no se tapen
    for ax, ncu in zip(ejes, cal.cupos(cfg)):
        for k, nc in enumerate(cals):
            pe = [prob_y_ee(res[(nc, ncu, f)]["algun_anio"]) for f in facs]
            p = np.array([a for a, _ in pe]) * 100
            e = np.array([b for _, b in pe]) * 100 * z
            ax.errorbar(x + desplaz[k], p, yerr=e, color=COLOR_CAL[nc], marker=MARCA_CAL[nc], ms=8, lw=2,
                        capsize=3, label=cal.ETIQUETAS[nc])
        ax.set_title(ETIQ_CUPO[ncu].capitalize(), loc="left", fontsize=14)
        ax.set_xlabel("Otras remociones (miles de t por año)")
        ax.set_xticks(x, [f"{v:.0f}\n({ETIQ_OTRAS[f]})" for v, f in zip(x, facs)])
        ax.set_ylim(-3, 103)
        limpiar(ax)
    ejes[0].set_ylabel(f"P(BR < 600 mil t en {h0}-{h1}) (%)")
    h, l = ejes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=4, frameon=False, fontsize=11)
    fig.suptitle("Riesgo de caer bajo el umbral según el nivel de otras remociones, por calendario",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.01, 0.01, FUENTE.format(n=n_rep, s=cfg["montecarlo"]["semilla"])
             + f" Barras: ± {str(z).replace('.', ',')} error estándar binomial.", fontsize=9, color=TXT2, ha="left")
    fig.tight_layout(rect=(0, 0.04, 1, 0.86))
    fig.savefig(ruta, dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
