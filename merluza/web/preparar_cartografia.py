"""Prepara la cartografía del mapa (cartografia.js) a partir de Natural Earth (dominio público).

Capas usadas (https://github.com/nvkelso/natural-earth-vector, carpeta geojson/):
  ne_50m_admin_0_countries          países (Argentina, Chile, Uruguay, Brasil, Islas Malvinas)
  ne_10m_admin_1_states_provinces   provincias argentinas (para colorear regiones)
  ne_10m_bathymetry_K_200 ... G_4000  zonas más profundas que 200, 1.000, 2.000, 3.000 y 4.000 m
  ne_10m_populated_places_simple    ubicación de ciudades

Recorta todo al recuadro del mapa (Sutherland-Hodgman), simplifica (Douglas-Peucker) y redondea a
0,01°. Uso:   python preparar_cartografia.py <carpeta con los .geojson descargados>
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
# recuadro del mapa (con margen); igual que EXT en mapa.js
LAT_N, LAT_S, LON_O, LON_E = -35.5, -56.5, -74.0, -51.0
REGIONES = {
    "pampa": ["Buenos Aires", "Ciudad de Buenos Aires", "La Pampa", "Cordoba", "Santa Fe", "Entre Rios"],
    "patagonia": ["Neuquen", "Rio Negro", "Chubut", "Santa Cruz", "Tierra del Fuego"],
}
CIUDADES = ["Mar del Plata", "Bahía Blanca", "Puerto Madryn", "Comodoro Rivadavia", "Puerto Deseado",
            "Río Gallegos", "Ushuaia"]
BATIMETRIA = [("200", "ne_10m_bathymetry_K_200"), ("1000", "ne_10m_bathymetry_J_1000"),
              ("2000", "ne_10m_bathymetry_I_2000"), ("3000", "ne_10m_bathymetry_H_3000"),
              ("4000", "ne_10m_bathymetry_G_4000")]


def sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def recortar(anillo):
    """Sutherland-Hodgman de un anillo [[lon, lat], ...] contra el recuadro."""
    bordes = [(lambda p: p[0] >= LON_O, lambda a, b: _corte_x(a, b, LON_O)),
              (lambda p: p[0] <= LON_E, lambda a, b: _corte_x(a, b, LON_E)),
              (lambda p: p[1] >= LAT_S, lambda a, b: _corte_y(a, b, LAT_S)),
              (lambda p: p[1] <= LAT_N, lambda a, b: _corte_y(a, b, LAT_N))]
    pts = anillo
    for dentro, corte in bordes:
        if not pts:
            break
        salida = []
        prev = pts[-1]
        for p in pts:
            if dentro(p):
                if not dentro(prev):
                    salida.append(corte(prev, p))
                salida.append(p)
            elif dentro(prev):
                salida.append(corte(prev, p))
            prev = p
        pts = salida
    return pts


def _corte_x(a, b, x):
    t = (x - a[0]) / (b[0] - a[0])
    return [x, a[1] + t * (b[1] - a[1])]


def _corte_y(a, b, y):
    t = (y - a[1]) / (b[1] - a[1])
    return [a[0] + t * (b[0] - a[0]), y]


def simplificar(pts, tol):
    """Douglas-Peucker iterativo."""
    if len(pts) < 4:
        return pts
    marcar = [False] * len(pts)
    marcar[0] = marcar[-1] = True
    pila = [(0, len(pts) - 1)]
    while pila:
        i, j = pila.pop()
        (x1, y1), (x2, y2) = pts[i], pts[j]
        dx, dy = x2 - x1, y2 - y1
        norma = (dx * dx + dy * dy) ** 0.5 or 1e-12
        dmax, kmax = 0.0, -1
        for k in range(i + 1, j):
            d = abs(dy * pts[k][0] - dx * pts[k][1] + x2 * y1 - y2 * x1) / norma
            if d > dmax:
                dmax, kmax = d, k
        if dmax > tol:
            marcar[kmax] = True
            pila += [(i, kmax), (kmax, j)]
    return [p for p, m in zip(pts, marcar) if m]


def anillos(geom):
    if geom["type"] == "Polygon":
        return geom["coordinates"]
    if geom["type"] == "MultiPolygon":
        return [r for poli in geom["coordinates"] for r in poli]
    return []


def preparar(geom, tol):
    """Lista de anillos recortados y simplificados, como listas planas [lon, lat, lon, lat, ...]."""
    out = []
    for r in anillos(geom):
        r = recortar(r)
        if len(r) < 3:
            continue
        # anillo cerrado: se parte en el punto más lejano al primero y se simplifica cada mitad
        k = max(range(len(r)), key=lambda i: (r[i][0] - r[0][0]) ** 2 + (r[i][1] - r[0][1]) ** 2)
        r = simplificar(r[:k + 1], tol)[:-1] + simplificar(r[k:] + [r[0]], tol)
        if len(r) >= 4:
            out.append([round(v, 2) for p in r for v in p])
    return out


def main(carpeta: Path):
    leer = lambda n: json.loads((carpeta / f"{n}.geojson").read_text(encoding="utf-8"))
    paises = {}
    for f in leer("ne_50m_admin_0_countries")["features"]:
        nombre = f["properties"]["NAME"]
        if nombre in ("Argentina", "Chile", "Uruguay", "Brazil", "Falkland Is."):
            paises[nombre] = preparar(f["geometry"], 0.01)
    regiones = {k: [] for k in REGIONES}
    for f in leer("ne_10m_admin_1_states_provinces")["features"]:
        pr = f["properties"]
        if pr["admin"] != "Argentina":
            continue
        for grupo, nombres in REGIONES.items():
            if sin_tildes(pr["name"]) in nombres:
                regiones[grupo] += preparar(f["geometry"], 0.01)
    bati = {}
    for prof, nombre in BATIMETRIA:
        bati[prof] = [r for f in leer(nombre)["features"] for r in preparar(f["geometry"], 0.02)]
    ciudades = [{"nombre": f["properties"]["name"], "lat": f["properties"]["latitude"],
                 "lon": f["properties"]["longitude"]}
                for f in leer("ne_10m_populated_places_simple")["features"]
                if f["properties"]["name"] in CIUDADES and f["properties"]["adm0name"] == "Argentina"]
    datos = {
        "fuente": "Natural Earth (dominio público): países 1:50m, provincias, batimetría y ciudades 1:10m.",
        "recuadro": {"latN": LAT_N, "latS": LAT_S, "lonO": LON_O, "lonE": LON_E},
        "paises": {"argentina": paises["Argentina"], "chile": paises["Chile"], "uruguay": paises["Uruguay"],
                   "brasil": paises["Brazil"], "malvinas": paises["Falkland Is."]},
        "regiones": regiones,
        "batimetria": bati,
        "ciudades": ciudades,
    }
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    (AQUI / "cartografia.js").write_text("window.CARTOGRAFIA = " + texto + ";\n", encoding="utf-8")
    n = sum(len(r) for capa in [*datos["paises"].values(), *regiones.values(), *bati.values()] for r in capa) // 2
    print(f"cartografia.js: {len(texto) / 1024:.0f} KB, {n} puntos, {len(ciudades)} ciudades")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(Path(sys.argv[1]))
