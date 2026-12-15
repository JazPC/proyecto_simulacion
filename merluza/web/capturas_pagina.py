"""Capturas de la página para el informe y las diapositivas (1920 x 1080), en ../figuras_informe/.

Necesita playwright, que NO está en requirements.txt porque solo hace falta para esto:
    pip install playwright
y usa el Chrome instalado (channel="chrome"); sin Chrome, correr antes `playwright install chromium`
y pasar --chromium.

Configuraciones (todas con otras remociones base, sin agrupamiento, precio 900 $/kg y costo 50 %):
  a) histórico, cupo base        b) concentrado sep-nov, cupo base     c) parejo, cupo base
  d) concentrado sep-nov, cupo +20 %
  e) el mapa en noviembre de 2026 y en enero de 2027 (calendario histórico, trayectoria media)
En a-d el reloj se pone en el último mes (diciembre de 2035) para que el abanico esté completo.

Uso (desde merluza/web):  python capturas_pagina.py [--chromium]
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
DESTINO = AQUI.parent / "figuras_informe"
ULTIMO_MES = 143      # diciembre de 2035 (0 = enero de 2024)
NOV_2026, ENE_2027 = 34, 36

CAPTURAS = [
    ("captura_a_historico_cupo_base.png", ULTIMO_MES, {"selCalendario": "Histórico"}),
    ("captura_b_concentrado_cupo_base.png", ULTIMO_MES, {"selCalendario": "Concentrado sep-nov"}),
    ("captura_c_parejo_cupo_base.png", ULTIMO_MES, {"selCalendario": "Parejo"}),
    ("captura_d_concentrado_cupo_mas20.png", ULTIMO_MES, {"selCalendario": "Concentrado sep-nov", "selCupo": "444.000 t"}),
    ("captura_e1_mapa_noviembre_2026.png", NOV_2026, {"selCalendario": "Histórico"}),
    ("captura_e2_mapa_enero_2027.png", ENE_2027, {"selCalendario": "Histórico"}),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    DESTINO.mkdir(exist_ok=True)
    pagina = (AQUI / "index.html").as_uri()
    with sync_playwright() as p:
        nav = p.chromium.launch() if "--chromium" in sys.argv else p.chromium.launch(channel="chrome")
        pg = nav.new_page(viewport={"width": 1920, "height": 1080})
        for nombre, t, pastillas in CAPTURAS:
            pg.goto(f"{pagina}?t={t}")
            pg.wait_for_function("document.getElementById('cifraRiesgo').textContent !== '–'")
            pg.evaluate("document.fonts.ready")
            for select, texto in pastillas.items():
                pg.locator(f".pastillas[data-select={select}] .pastilla", has_text=texto).first.click()
            pg.wait_for_timeout(800)          # deja dibujar el mapa animado
            pg.screenshot(path=str(DESTINO / nombre))
            print(f"{nombre}: {pg.locator('#fecha').text_content()}, riesgo {pg.locator('#cifraRiesgo').text_content()}, "
                  f"margen {pg.locator('#cifraMargen').text_content()}")
        nav.close()


if __name__ == "__main__":
    main()
