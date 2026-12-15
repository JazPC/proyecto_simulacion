"""Motor mensual por edades del stock sur de merluza común.

Estado: número de peces (miles) por edad 1..6 y 7+ al inicio de cada mes.
Calendario dentro de un año:
  1 de enero: envejecen las cohortes, entra el reclutamiento de edad 1,
              se mide la biomasa total (BT) y reproductiva (BR) con pesos de enero.
  meses 1..12: mortalidad natural M/12 y pesca F(edad, mes) = F_mes x S(edad);
              captura por la ecuación de Baranov.

Los parámetros se leen de config.toml; este módulo no tiene números del stock.
"""
from __future__ import annotations

import csv
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, least_squares

AQUI = Path(__file__).resolve().parent
EDADES = ["1", "2", "3", "4", "5", "6", "7+"]
N_EDADES = len(EDADES)


# --------------------------------------------------------------------------- configuración
def cargar_config(ruta: str | Path = AQUI / "config.toml") -> dict:
    with open(ruta, "rb") as f:
        return tomllib.load(f)


def ruta_dato(cfg: dict, clave: str) -> Path:
    return AQUI / cfg["archivos"][clave]


def leer_csv(ruta: Path) -> list[dict]:
    with open(ruta, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def leer_tabla11(cfg: dict) -> dict[int, dict]:
    filas = leer_csv(ruta_dato(cfg, "tabla11"))
    return {int(r["anio"]): {"BT": float(r["BT_t"]), "BR": float(r["BR_t"]),
                             "R": float(r["R_edad1_miles"])} for r in filas}


def leer_tabla12(cfg: dict) -> dict[int, dict]:
    """N por edad (miles, NaN si falta) y f(año) de la Tabla 11 (NaN si falta)."""
    filas = leer_csv(ruta_dato(cfg, "tabla12"))
    cols = ["N1_miles", "N2_miles", "N3_miles", "N4_miles", "N5_miles", "N6_miles", "N7mas_miles"]
    out = {}
    for r in filas:
        N = np.array([float(r[c]) if r[c] else np.nan for c in cols])
        f = float(r["f_Tabla11"]) if r["f_Tabla11"] else np.nan
        out[int(r["anio"])] = {"N": N, "f": f}
    return out


# --------------------------------------------------------------------------- parámetros
@dataclass
class Parametros:
    M_mes: float
    peso_enero: np.ndarray
    peso_julio: np.ndarray
    maduros: np.ndarray
    selectividad: np.ndarray
    peso_captura_mes: np.ndarray   # (12, 7) peso medio de cada mes, para la captura
    F_mensual_max: float

    @classmethod
    def desde_config(cls, cfg: dict, selectividad: np.ndarray | None = None) -> "Parametros":
        b = cfg["biologia"]
        pe, pj = np.array(b["peso_enero"]), np.array(b["peso_julio"])
        if selectividad is None:
            selectividad = selectividad_desde_config(cfg)
        return cls(M_mes=b["M_anual"] / 12, peso_enero=pe, peso_julio=pj,
                   maduros=np.array(b["maduros"]), selectividad=np.asarray(selectividad, float),
                   peso_captura_mes=pesos_mitad_de_mes(pe, pj),
                   F_mensual_max=cfg["pesca"]["F_mensual_max"])


def peso_en(t_meses: float, peso_enero: np.ndarray, peso_julio: np.ndarray) -> np.ndarray:
    """Peso por edad a t meses del 1 de enero (0 <= t <= 12), interpolación lineal
    enero -> julio y julio -> enero siguiente (peso de enero de la edad siguiente;
    el 7+ se queda en el peso de enero del 7+)."""
    enero_sig = np.append(peso_enero[1:], peso_enero[-1])
    if t_meses <= 6:
        return peso_enero + (peso_julio - peso_enero) * t_meses / 6
    return peso_julio + (enero_sig - peso_julio) * (t_meses - 6) / 6


def pesos_mitad_de_mes(peso_enero, peso_julio) -> np.ndarray:
    """La captura de un mes se valora al peso de la mitad de ese mes."""
    return np.array([peso_en(m + 0.5, peso_enero, peso_julio) for m in range(12)])


# --------------------------------------------------------------------------- selectividad
def logistica(edad, a50, delta):
    return 1.0 / (1.0 + np.exp(-(np.asarray(edad, float) - a50) / delta))


def ajustar_logistica(valores_edad_1_a_5) -> tuple[float, float]:
    """Mínimos cuadrados de S(a) = 1/(1+exp(-(a-a50)/delta)) a los valores de las edades 1..5."""
    edades = np.arange(1, 6)
    y = np.asarray(valores_edad_1_a_5, float)
    res = least_squares(lambda p: logistica(edades, *p) - y, x0=[1.5, 0.3],
                        bounds=([0.0, 0.01], [7.0, 5.0]))
    return float(res.x[0]), float(res.x[1])


def selectividad_desde_valores(mediana_por_edad, forma: str) -> np.ndarray:
    mediana = np.asarray(mediana_por_edad, float)
    if forma == "empirica":
        return mediana
    if forma == "logistica":
        a50, delta = ajustar_logistica(mediana[:5])
        return logistica(np.arange(1, N_EDADES + 1), a50, delta)
    raise ValueError(f"forma de selectividad desconocida: {forma}")


def selectividad_desde_config(cfg: dict) -> np.ndarray:
    s = cfg["selectividad"]
    return selectividad_desde_valores(s["mediana_por_edad"], s["forma"])


def estimar_selectividad(tabla12: dict, M_anual: float, desde: int, hasta: int):
    """S(a) despejada de N(a+1,t+1) = N(a,t) exp(-(M + f(t) S(a))), edades 1..5,
    años t = desde..hasta. Devuelve (mediana por edad 1..5, matriz año x edad)."""
    anios = [t for t in range(desde, hasta + 1) if t in tabla12 and t + 1 in tabla12]
    S = np.full((len(anios), 5), np.nan)
    for i, t in enumerate(anios):
        N0, N1, f = tabla12[t]["N"], tabla12[t + 1]["N"], tabla12[t]["f"]
        for a in range(5):
            if np.isnan(f) or np.isnan(N0[a]) or np.isnan(N1[a + 1]):
                continue   # p. ej. la edad 2 de 2009, ilegible en la fuente
            S[i, a] = (-np.log(N1[a + 1] / N0[a]) - M_anual) / f
    return np.nanmedian(S, axis=0), anios, S


# --------------------------------------------------------------------------- dinámica
def biomasa_total(N, p: Parametros) -> float:
    return float(np.sum(N * p.peso_enero))


def biomasa_reproductiva(N, p: Parametros) -> float:
    return float(np.sum(N * p.peso_enero * p.maduros))


def envejecer(N_fin_anio: np.ndarray, reclutas: float) -> np.ndarray:
    """1 de enero: la edad a pasa a a+1, el 6 y el 7+ se juntan en el 7+, entran los reclutas."""
    N = np.empty(N_EDADES)
    N[0] = reclutas
    N[1:6] = N_fin_anio[0:5]
    N[6] = N_fin_anio[5] + N_fin_anio[6]
    return N


def paso_mes(N, F_mes: float, p: Parametros, mes: int, mult_captura=1.0):
    """Un mes con F_mes (escalar) aplicado con la selectividad.
    mult_captura multiplica la capturabilidad (para la hipótesis de agrupamiento; 1 = apagada).
    Devuelve (N al fin del mes, captura en número por edad, captura en toneladas)."""
    F = F_mes * mult_captura * p.selectividad
    Z = p.M_mes + F
    sobrev = np.exp(-Z)
    C_num = N * F / Z * (1.0 - sobrev)
    C_t = float(np.sum(C_num * p.peso_captura_mes[mes]))
    return N * sobrev, C_num, C_t


def resolver_F_mes(N, captura_t: float, p: Parametros, mes: int, mult_captura=1.0) -> float:
    """F mensual que da exactamente captura_t toneladas (Baranov). Error si no alcanza."""
    if captura_t <= 0:
        return 0.0
    g = lambda F: paso_mes(N, F, p, mes, mult_captura)[2] - captura_t
    if g(p.F_mensual_max) < 0:
        raise ValueError(f"mes {mes + 1}: no se pueden pescar {captura_t:.0f} t "
                         f"(máximo {g(p.F_mensual_max) + captura_t:.0f} t con F = {p.F_mensual_max})")
    return brentq(g, 0.0, p.F_mensual_max, xtol=1e-12, rtol=1e-12)


def simular_anio(N_enero, p: Parametros, f_anual: float | None = None,
                 reparto_mensual=None, captura_mensual_t=None, mult_captura_mes=None):
    """Simula un año desde el 1 de enero. Dos modos:
      - f_anual + reparto_mensual (fracciones que suman 1): F_mes = f_anual x fracción.
      - captura_mensual_t (12 valores en t): F_mes resuelta por Baranov.
    mult_captura_mes: 12 multiplicadores de capturabilidad (None = todos 1)."""
    mult = np.ones(12) if mult_captura_mes is None else np.asarray(mult_captura_mes, float)
    N = np.array(N_enero, float)
    F_meses, C_meses = np.zeros(12), np.zeros(12)
    for m in range(12):
        if captura_mensual_t is not None:
            F_meses[m] = resolver_F_mes(N, captura_mensual_t[m], p, m, mult[m])
        else:
            F_meses[m] = f_anual * reparto_mensual[m]
        N, _, C_meses[m] = paso_mes(N, F_meses[m], p, m, mult[m])
    return N, F_meses, C_meses


# --------------------------------------------------------------------------- reclutamiento
class ReclutamientoAR1:
    """ln R_t = mu + rho (ln R_{t-1} - mu) + sigma sqrt(1 - rho^2) e_t, e_t ~ N(0,1).
    mu = ln(media) - sigma^2/2, para que E[R] = media (sigma es el desvío marginal de ln R)."""

    def __init__(self, media, sigma, rho, rng: np.random.Generator, ln_R_previo=None):
        self.sigma, self.rho, self.rng = sigma, rho, rng
        self.mu = np.log(media) - sigma ** 2 / 2
        self.ln_R = ln_R_previo

    @classmethod
    def desde_config(cls, cfg, rng, ln_R_previo=None):
        r = cfg["reclutamiento"]
        return cls(r["media_miles"], r["sigma"], r["rho"], rng, ln_R_previo)

    def siguiente(self) -> float:
        e = self.rng.standard_normal()
        if self.ln_R is None:   # primer año: distribución estacionaria
            self.ln_R = self.mu + self.sigma * e
        else:
            self.ln_R = (self.mu + self.rho * (self.ln_R - self.mu)
                         + self.sigma * np.sqrt(1 - self.rho ** 2) * e)
        return float(np.exp(self.ln_R))


def proyectar(N_enero_inicial, p: Parametros, anios: list[int], reclutas: dict | callable,
              f_por_anio: dict | None = None, reparto_mensual=None,
              captura_mensual_por_anio: dict | None = None, mult_captura_mes=None) -> list[dict]:
    """Proyecta varios años. N_enero_inicial es el vector del 1 de enero de anios[0]
    (ya incluye sus reclutas). reclutas: dict año -> R o función año -> R, para los años siguientes."""
    N = np.array(N_enero_inicial, float)
    salida = []
    for i, anio in enumerate(anios):
        if i > 0:
            R = reclutas(anio) if callable(reclutas) else reclutas[anio]
            N = envejecer(N_fin, R)
        fila = {"anio": anio, "N_enero": N.copy(), "BT": biomasa_total(N, p),
                "BR": biomasa_reproductiva(N, p)}
        cap = None if captura_mensual_por_anio is None else captura_mensual_por_anio[anio]
        f = None if f_por_anio is None else f_por_anio[anio]
        N_fin, F_m, C_m = simular_anio(N, p, f, reparto_mensual, cap, mult_captura_mes)
        fila.update(F_meses=F_m, captura_meses_t=C_m, captura_t=float(C_m.sum()))
        salida.append(fila)
    return salida


# --------------------------------------------------------------------------- versión vectorizada
# Las mismas ecuaciones, aplicadas a muchas repeticiones a la vez (N con forma (repeticiones, 7)).
def paso_mes_vec(N, F_mes, p: Parametros, mes: int, mult_captura=1.0):
    """F_mes: vector (repeticiones,). mult_captura: escalar o vector por edad (7,), multiplica la
    capturabilidad (hipótesis de agrupamiento). Devuelve (N fin de mes, captura en t por repetición)."""
    mult = np.broadcast_to(np.asarray(mult_captura, float), (N_EDADES,))
    F = np.asarray(F_mes, float)[:, None] * (mult * p.selectividad)[None, :]
    Z = p.M_mes + F
    sobrev = np.exp(-Z)
    C_t = np.sum(N * F / Z * (1.0 - sobrev) * p.peso_captura_mes[mes], axis=1)
    return N * sobrev, C_t


def resolver_F_mes_vec(N, captura_t, p: Parametros, mes: int, mult_captura=1.0, iteraciones=60):
    """F mensual por repetición que da captura_t (Baranov), por bisección en [0, F_mensual_max].
    Devuelve (F, no_alcanza): donde la captura no se puede sacar ni con F_mensual_max,
    F = F_mensual_max y no_alcanza = True."""
    captura_t = np.broadcast_to(np.asarray(captura_t, float), (N.shape[0],))
    lo = np.zeros(N.shape[0])
    hi = np.full(N.shape[0], p.F_mensual_max)
    no_alcanza = paso_mes_vec(N, hi, p, mes, mult_captura)[1] < captura_t
    for _ in range(iteraciones):
        mid = 0.5 * (lo + hi)
        mucho = paso_mes_vec(N, mid, p, mes, mult_captura)[1] > captura_t
        hi = np.where(mucho, mid, hi)
        lo = np.where(mucho, lo, mid)
    F = np.where(no_alcanza, p.F_mensual_max, 0.5 * (lo + hi))
    return np.where(captura_t > 0, F, 0.0), no_alcanza & (captura_t > 0)


def multiplicadores_por_mes_y_edad(mult_captura_mes) -> np.ndarray:
    """Normaliza el multiplicador de capturabilidad a una matriz (12 meses, 7 edades).
    Acepta None (todo 1), (12,) (igual para todas las edades) o (12, 7)."""
    if mult_captura_mes is None:
        return np.ones((12, N_EDADES))
    mult = np.asarray(mult_captura_mes, float)
    if mult.ndim == 1:
        mult = mult[:, None]
    return np.broadcast_to(mult, (12, N_EDADES))


def multiplicador_agrupamiento(mult: float, meses_1a12, afecta: str, maduros) -> np.ndarray:
    """Matriz (12, 7) de la hipótesis de agrupamiento (SUPUESTO):
      afecta = "todas":      capturabilidad x mult en los meses de desove, para todas las edades
                             (lectura literal del ENCARGO: más captura por unidad de esfuerzo).
      afecta = "desovantes": solo la fracción madura de cada edad se agrupa:
                             multiplicador = 1 + (mult - 1) x proporción de maduros."""
    out = np.ones((12, N_EDADES))
    meses = np.asarray(meses_1a12) - 1
    if afecta == "todas":
        out[meses, :] = mult
    elif afecta == "desovantes":
        out[meses, :] = 1.0 + (mult - 1.0) * np.asarray(maduros, float)[None, :]
    else:
        raise ValueError(f"agrupamiento desconocido: {afecta}")
    return out


def F_mensual_desde_f_anual(f_anual: float, reparto_mensual) -> np.ndarray:
    """Pasa de f anual a F mensual: F_mes = f_anual x w_mes, con w_mes >= 0 y suma de w = 1.
    Como la supervivencia de un año es exp(-sum_mes (M/12 + F_mes x S)) = exp(-(M + f_anual x S)),
    cualquier reparto w deja la misma mortalidad anual que la f de la Tabla 11/12; el reparto solo
    decide en qué meses ocurre (y con qué peso de los peces se mide la captura)."""
    w = np.asarray(reparto_mensual, float)
    return f_anual * w / w.sum(axis=-1, keepdims=True)


def simular_anio_vec(N_enero, p: Parametros, captura_mensual_t, mult_captura_mes=None,
                     colapsado=None, F_tope_mensual=None, N_inicio_mes=None):
    """Un año para todas las repeticiones. captura_mensual_t: (12,) o (repeticiones, 12).

    Colapso: si en un mes no se puede sacar la captura pedida ni con F_mensual_max, la repetición
    pasa a 'colapsada'. Desde ese mes (incluido), la F de cada mes se limita a F_tope_mensual
    (12 valores por repetición, ver F_mensual_desde_f_anual): se pesca lo pedido si alcanza con
    menos, y si no, lo que da el tope. Sin F_tope_mensual se usa F_mensual_max (comportamiento viejo).

    colapsado: vector booleano (repeticiones,) con las que ya colapsaron antes de este año.
    N_inicio_mes: si se pasa un arreglo (repeticiones, 12, 7), se llena con N al inicio de cada mes.
    Devuelve (N fin de año, F por mes (rep,12), captura por mes (rep,12),
              colapsado al fin del año (rep,), mes del primer colapso en este año (rep,), -1 si no)."""
    mult = multiplicadores_por_mes_y_edad(mult_captura_mes)
    N = np.array(N_enero, float)
    R = N.shape[0]
    cap = np.broadcast_to(np.asarray(captura_mensual_t, float), (R, 12))
    tope = (np.full((R, 12), p.F_mensual_max) if F_tope_mensual is None
            else np.broadcast_to(np.asarray(F_tope_mensual, float), (R, 12)))
    colapsado = np.zeros(R, bool) if colapsado is None else np.array(colapsado, bool)
    mes_colapso = np.full(R, -1)
    F_m, C_m = np.zeros((R, 12)), np.zeros((R, 12))
    for mes in range(12):
        if N_inicio_mes is not None:
            N_inicio_mes[:, mes, :] = N
        F_pedida, no_alcanza = resolver_F_mes_vec(N, cap[:, mes], p, mes, mult[mes])
        nuevos = no_alcanza & ~colapsado
        mes_colapso = np.where(nuevos, mes, mes_colapso)
        colapsado |= no_alcanza
        F_m[:, mes] = np.where(colapsado, np.minimum(F_pedida, tope[:, mes]), F_pedida)
        N, C_m[:, mes] = paso_mes_vec(N, F_m[:, mes], p, mes, mult[mes])
    return N, F_m, C_m, colapsado, mes_colapso


def envejecer_vec(N_fin, reclutas):
    N = np.empty_like(N_fin)
    N[:, 0] = reclutas
    N[:, 1:6] = N_fin[:, 0:5]
    N[:, 6] = N_fin[:, 5] + N_fin[:, 6]
    return N


def biomasa_total_vec(N, p: Parametros):
    return N @ p.peso_enero


def biomasa_reproductiva_vec(N, p: Parametros):
    return N @ (p.peso_enero * p.maduros)


def series_reclutamiento(media, sigma, rho, rng: np.random.Generator, n_rep: int, n_anios: int,
                         ln_R_previo: float) -> np.ndarray:
    """Matriz (n_rep, n_anios) de reclutas con el mismo AR(1) que ReclutamientoAR1,
    arrancando de ln_R_previo (el último reclutamiento observado)."""
    mu = np.log(media) - sigma ** 2 / 2
    e = rng.standard_normal((n_rep, n_anios))
    lnR = np.empty((n_rep, n_anios))
    previo = np.full(n_rep, ln_R_previo)
    for j in range(n_anios):
        previo = mu + rho * (previo - mu) + sigma * np.sqrt(1 - rho ** 2) * e[:, j]
        lnR[:, j] = previo
    return np.exp(lnR)
