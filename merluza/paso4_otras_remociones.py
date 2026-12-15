"""Paso 4: otras remociones (otros países + descarte + captura incidental de langostino).

1) Calcula el valor base como promedio 2022-2024 desde captura_total_composicion.csv y lo
   compara con el valor aproximado del ENCARGO.
2) Chequeo 2024: desde enero 2024 (Tabla 12) se pesca el desembarque argentino (cupo 2024 x 0,92,
   calendario histórico) más las otras remociones reales de 2024, y se compara la f resultante
   con la f de la Tabla 11.
3) Escenarios 0 / mitad / base / doble: remoción total anual del horizonte con cupo base y +20%,
   y BR al 1 de enero de 2025 partiendo de enero 2024 con cada escenario.

Salidas: salidas/otras_remociones.csv, salidas/otras_remociones.md
Uso:  python paso4_otras_remociones.py
"""
import csv
import sys

import numpy as np

import calendarios as cal
import motor as m
import remociones as rem

miles = lambda x: f"{x:,.0f}".replace(",", ".")


def un_anio(cfg, p, N0, anio, calendario, otras_t):
    arg, otras = rem.remocion_mensual(cfg, anio, calendario, cupo_horizonte_t=None, otras_anual_t=otras_t)
    N_fin, F, C = m.simular_anio(N0, p, captura_mensual_t=arg + otras)
    return N_fin, F, C, arg.sum(), otras.sum()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = m.cargar_config()
    out_dir = m.AQUI / cfg["archivos"]["salidas"]
    comp = rem.leer_composicion(cfg)
    o = cfg["otras_remociones"]
    a0, a1 = o["anios_promedio"]
    base = rem.otras_remociones_base(cfg)
    lineas = []
    out = lineas.append

    # 1) valor base
    out("## Otras remociones (t)\n")
    out("| Año | Otros países | Descarte | Incidental langostino | Total fuera del desembarque argentino | Captura total T9 | % de la captura total |")
    out("|---|---|---|---|---|---|---|")
    for a in range(a0, a1 + 1):
        c = comp[a]
        out(f"| {a} | {miles(c['otros_paises_t'])} | {miles(c['descarte_t'])} | {miles(c['bycatch_langostino_t'])} | "
            f"{miles(c['remociones_fuera_del_desembarque_argentino_t'])} | {miles(c['captura_total_Tabla9_t'])} | "
            f"{100 * c['remociones_fuera_del_desembarque_argentino_t'] / c['captura_total_Tabla9_t']:.0f}% |")
    out(f"\nPromedio {a0}-{a1} desde el CSV: **{miles(base)} t**. "
        f"ENCARGO: {miles(o['valor_encargo_t'])} t. Diferencia: {miles(base - o['valor_encargo_t'])} t "
        f"({100 * (base / o['valor_encargo_t'] - 1):+.2f}%).".replace("0.", "0,"))

    # 2) chequeo 2024
    t12, p = m.leer_tabla12(cfg), m.Parametros.desde_config(cfg)
    hist = cal.construir("historico", cfg)
    otras_2024 = comp[2024]["remociones_fuera_del_desembarque_argentino_t"]
    _, F, C, arg, otr = un_anio(cfg, p, t12[2024]["N"], 2024, hist, otras_2024)
    out("\n## Chequeo 2024 (desde enero 2024, Tabla 12)\n")
    out(f"Desembarque argentino del modelo: {miles(arg)} t (319.000 x 0,92). Otras remociones reales 2024: {miles(otr)} t. "
        f"Total pescado: {miles(C.sum())} t (Tabla 9: {miles(comp[2024]['captura_total_Tabla9_t'])} t; "
        f"la diferencia es la corrección por declaración errónea, {miles(comp[2024]['desembarque_corregido_t'] - comp[2024]['desembarque_argentina_t'])} t, "
        f"y el redondeo de 0,92).")
    coma = lambda x, d: f"{x:.{d}f}".replace(".", ",")
    out(f"Suma de F mensual resuelta: {coma(F.sum(), 3)}; f de la Tabla 11 para 2024: {coma(t12[2024]['f'], 3)}. "
        f"La f resuelta es menor porque el modelo da 7% más toneladas por pez que la Tabla 9 (paso 2b).")

    # 3) escenarios
    cupos = cal.cupos(cfg)
    filas = []
    out("\n## Escenarios de otras remociones\n")
    out("| Escenario | Otras remociones (t/año) | Remoción total 2026+ cupo base (t) | % controlado por el cupo | Remoción total cupo +20% (t) | BR 1/1/2025 (t), 2024 real + escenario |")
    out("|---|---|---|---|---|---|")
    for fac in o["factores_escenario"]:
        otras = base * fac
        N_fin, F, _, _, _ = un_anio(cfg, p, t12[2024]["N"], 2024, hist, otras)
        BR25 = m.biomasa_reproductiva(m.envejecer(N_fin, 0.0), p)
        tot_b, tot_20 = cupos["base"] + otras, cupos["mas20"] + otras
        nombre = {0.0: "cero", 0.5: "mitad", 1.0: "base", 2.0: "doble"}.get(fac, f"x{fac}")
        filas.append({"escenario": nombre, "factor": fac, "otras_t": round(otras),
                      "remocion_total_cupo_base_t": round(tot_b), "remocion_total_cupo_mas20_t": round(tot_20),
                      "pct_controlado_cupo_base": round(100 * cupos["base"] / tot_b, 1),
                      "suma_F_2024": round(F.sum(), 3), "BR_enero_2025_t": round(BR25)})
        out(f"| {nombre} (x{str(fac).replace('.', ',')}) | {miles(otras)} | {miles(tot_b)} | {100 * cupos['base'] / tot_b:.0f}% | "
            f"{miles(tot_20)} | {miles(BR25)} |")
    with open(out_dir / "otras_remociones.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    texto = "\n".join(lineas) + "\n"
    (out_dir / "otras_remociones.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
