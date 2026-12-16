# Comparación con el criterio de riesgo del INIDEP

**Son criterios distintos.** El INIDEP (ITO 047/25, CBA 2026) mide el riesgo como la probabilidad de no cumplir BR ≥ 600.000 t en dos años puntuales, corto plazo (2029) y mediano plazo (2033), y pide que sea de 10 % o menos. Este trabajo reporta la probabilidad de quedar bajo 600.000 t en **algún** 1 de enero de 2026 a 2035, que es más exigente. Además, el INIDEP proyecta con su propio modelo y su propia captura; acá se usa nuestro modelo con cupo base (370.000 t) más otras remociones, así que los números no son los del INIDEP sino nuestro modelo medido con su criterio.

Cupo base, sin agrupamiento, 1.000 repeticiones, semilla 20260101 (las mismas que el paso 5). BR al 1 de enero. "Solo BR": BR < 600.000 t ese día. "Modelo": además cuenta las repeticiones que colapsaron antes (no pudieron pescar el total), como hace el paso 5. ± = 1,96 × error binomial; con 1.000 repeticiones, cerca de 10 % el ± es de unos 1,9 pp.

| Otras remociones | Calendario | 2029 solo BR | 2033 solo BR | 2029 modelo | 2033 modelo | Algún año 2026-2035 |
|---|---|---|---|---|---|---|
| cero (0 t) | Parejo | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0,0 % |
| cero (0 t) | Histórico | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0,0 % |
| cero (0 t) | Concentrado sep-nov | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0,0 % |
| cero (0 t) | Evitando dic-ene | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0,0 % |
| mitad (112.942 t) | Parejo | 0,1 % (± 0,2) | 12,5 % (± 2,0) | 0,1 % (± 0,2) | 12,5 % (± 2,0) | 18,0 % (± 2,4) |
| mitad (112.942 t) | Histórico | 0,1 % (± 0,2) | 11,0 % (± 1,9) | 0,1 % (± 0,2) | 11,0 % (± 1,9) | 16,5 % (± 2,3) |
| mitad (112.942 t) | Concentrado sep-nov | 0,1 % (± 0,2) | 9,4 % (± 1,8) | 0,1 % (± 0,2) | 9,4 % (± 1,8) | 14,5 % (± 2,2) |
| mitad (112.942 t) | Evitando dic-ene | 0,1 % (± 0,2) | 11,0 % (± 1,9) | 0,1 % (± 0,2) | 11,0 % (± 1,9) | 16,4 % (± 2,3) |
| base (225.884 t) | Parejo | 40,8 % (± 3,0) | 76,3 % (± 2,6) | 40,8 % (± 3,0) | 76,3 % (± 2,6) | 83,9 % (± 2,3) |
| base (225.884 t) | Histórico | 38,9 % (± 3,0) | 74,4 % (± 2,7) | 38,9 % (± 3,0) | 74,4 % (± 2,7) | 82,6 % (± 2,3) |
| base (225.884 t) | Concentrado sep-nov | 35,4 % (± 3,0) | 71,1 % (± 2,8) | 35,4 % (± 3,0) | 71,1 % (± 2,8) | 80,5 % (± 2,5) |
| base (225.884 t) | Evitando dic-ene | 38,7 % (± 3,0) | 74,2 % (± 2,7) | 38,7 % (± 3,0) | 74,2 % (± 2,7) | 82,4 % (± 2,4) |
| doble (451.767 t) | Parejo | 99,7 % (± 0,3) | 99,8 % (± 0,3) | 99,7 % (± 0,3) | 100,0 % | 100,0 % |
| doble (451.767 t) | Histórico | 99,6 % (± 0,4) | 99,8 % (± 0,3) | 99,6 % (± 0,4) | 100,0 % | 100,0 % |
| doble (451.767 t) | Concentrado sep-nov | 99,6 % (± 0,4) | 99,9 % (± 0,2) | 99,6 % (± 0,4) | 100,0 % | 100,0 % |
| doble (451.767 t) | Evitando dic-ene | 99,6 % (± 0,4) | 99,8 % (± 0,3) | 99,6 % (± 0,4) | 100,0 % | 100,0 % |

## (a) ¿Dónde el riesgo en 2029 y 2033 queda en 10 % o menos?

- Otras remociones cero: 2029: 0,0 % a 0,0 %; 2033: 0,0 % a 0,0 %.
- Otras remociones mitad: 2029: 0,1 % a 0,1 %; 2033: 9,4 % a 12,5 % (≤ 10 %: Concentrado sep-nov; por encima pero con el 10 % dentro del ±: Histórico, Evitando dic-ene).
- Otras remociones base: 2029: 35,4 % a 40,8 %; 2033: 71,1 % a 76,3 %.
- Otras remociones doble: 2029: 99,6 % a 99,7 %; 2033: 99,8 % a 99,9 %.

## (b) Diferencia con nuestro riesgo de "algún año"

- Otras remociones cero: "algún año" supera a 2029 en 0,0 a 0,0 pp y a 2033 en 0,0 a 0,0 pp.
- Otras remociones mitad: "algún año" supera a 2029 en 14,4 a 17,9 pp y a 2033 en 5,1 a 5,5 pp.
- Otras remociones base: "algún año" supera a 2029 en 43,1 a 45,1 pp y a 2033 en 7,6 a 9,4 pp.
- Otras remociones doble: "algún año" supera a 2029 en 0,3 a 0,4 pp y a 2033 en 0,1 a 0,2 pp.

"Algún año" nunca puede ser menor que la probabilidad de un año puntual del horizonte: suma también las repeticiones que quedan bajo el umbral en otros años del horizonte aunque en 2029 o 2033 estén por encima.

Fuente del criterio: INIDEP, Informe Técnico Oficial 047/25 (CBA 2026). Fuente de los números: `salidas/comparacion_inidep.csv`, generado por `comparacion_inidep.py`; las columnas "modelo" y "algún año" coinciden con `salidas/montecarlo_1000/` (paso 5).
