# Resultados: calendarios de pesca de la merluza común (stock sur de 41° S)

Generado por `paso7_informe.py` a partir de `salidas/`. Cada cifra dice de qué archivo sale; nada de este archivo se escribe a mano. Para regenerarlo: `python paso7_informe.py`.

Pregunta: ¿en qué meses conviene pescar el cupo anual para ganar más sin que la biomasa reproductiva caiga por debajo de 600.000 t?

## Tabla maestra

Probabilidad de que la biomasa reproductiva al 1 de enero quede bajo 600.000 t en algún año 2026-2035, con ± 1,96 × error estándar binomial (1.000 repeticiones, semilla 20260101, mismos números aleatorios para los cuatro calendarios). Margen en miles de millones de $ por año, promedio 2026-2035, con 900 $/kg y costo de esfuerzo 50 % del ingreso del parejo; entre corchetes, el rango con 700-1.100 $/kg y 40-60 % (SUPUESTOS, sin tripulación). Colapsos: repeticiones de 1.000 en las que algún mes no se pudo pescar el total (cupo + otras remociones). No es lo mismo que quedar bajo 600.000 t: ese umbral es un objetivo del INIDEP (PBRO), no un límite de colapso.

Fuentes: probabilidad, error y colapsos sin agrupamiento de `salidas/montecarlo_1000/resumen_combinaciones.csv`; con agrupamiento de `salidas/agrupamiento_1000/tabla_agrupamiento.csv`; margen de `salidas/margen.csv`. Todo junto en `salidas/tabla_maestra.csv`.

| Agrupamiento | Cupo | Otras remociones | Calendario | Prob. BR < 600 mil t | Margen [rango] | Colapsos |
|---|---|---|---|---|---|---|
| sin (x1,0) | cupo base (370 mil t) | cero | Parejo | 0,0 % (± 0,0) | 166,5 [103,6 a 244,2] | 0 |
| sin (x1,0) | cupo base (370 mil t) | cero | Histórico | 0,0 % (± 0,0) | 168,9 [105,9 a 246,6] | 0 |
| sin (x1,0) | cupo base (370 mil t) | cero | Concentrado sep-nov | 0,0 % (± 0,0) | 172,1 [108,8 a 249,7] | 0 |
| sin (x1,0) | cupo base (370 mil t) | cero | Evitando dic-ene | 0,0 % (± 0,0) | 169,3 [106,3 a 247,0] | 0 |
| sin (x1,0) | cupo base (370 mil t) | mitad | Parejo | 18,0 % (± 2,4) | 165,5 [103,0 a 242,8] | 50 |
| sin (x1,0) | cupo base (370 mil t) | mitad | Histórico | 16,5 % (± 2,3) | 173,2 [110,1 a 250,3] | 39 |
| sin (x1,0) | cupo base (370 mil t) | mitad | Concentrado sep-nov | 14,5 % (± 2,2) | 182,5 [118,7 a 259,5] | 30 |
| sin (x1,0) | cupo base (370 mil t) | mitad | Evitando dic-ene | 16,4 % (± 2,3) | 175,7 [112,4 a 252,8] | 39 |
| sin (x1,0) | cupo base (370 mil t) | base | Parejo | 83,9 % (± 2,3) | 140,4 [87,3 a 205,9] | 701 |
| sin (x1,0) | cupo base (370 mil t) | base | Histórico | 82,6 % (± 2,3) | 146,0 [92,1 a 212,2] | 667 |
| sin (x1,0) | cupo base (370 mil t) | base | Concentrado sep-nov | 80,5 % (± 2,5) | 159,0 [103,6 a 226,0] | 616 |
| sin (x1,0) | cupo base (370 mil t) | base | Evitando dic-ene | 82,4 % (± 2,4) | 149,5 [95,3 a 215,7] | 664 |
| sin (x1,0) | cupo base (370 mil t) | doble | Parejo | 100,0 % (± 0,0) | 88,0 [54,8 a 129,1] | 1000 |
| sin (x1,0) | cupo base (370 mil t) | doble | Histórico | 100,0 % (± 0,0) | 88,0 [54,7 a 129,0] | 1000 |
| sin (x1,0) | cupo base (370 mil t) | doble | Concentrado sep-nov | 100,0 % (± 0,0) | 88,2 [55,1 a 128,9] | 1000 |
| sin (x1,0) | cupo base (370 mil t) | doble | Evitando dic-ene | 100,0 % (± 0,0) | 89,6 [56,1 a 130,8] | 1000 |
| sin (x1,0) | cupo +20 % (444 mil t) | cero | Parejo | 3,2 % (± 1,1) | 199,7 [124,3 a 293,0] | 6 |
| sin (x1,0) | cupo +20 % (444 mil t) | cero | Histórico | 2,7 % (± 1,0) | 205,0 [129,2 a 298,1] | 2 |
| sin (x1,0) | cupo +20 % (444 mil t) | cero | Concentrado sep-nov | 2,3 % (± 0,9) | 212,9 [136,6 a 305,9] | 2 |
| sin (x1,0) | cupo +20 % (444 mil t) | cero | Evitando dic-ene | 2,6 % (± 1,0) | 205,8 [129,9 a 298,9] | 2 |
| sin (x1,0) | cupo +20 % (444 mil t) | mitad | Parejo | 56,4 % (± 3,1) | 187,8 [116,8 a 275,4] | 353 |
| sin (x1,0) | cupo +20 % (444 mil t) | mitad | Histórico | 52,1 % (± 3,1) | 197,2 [125,2 a 285,3] | 325 |
| sin (x1,0) | cupo +20 % (444 mil t) | mitad | Concentrado sep-nov | 48,9 % (± 3,1) | 220,8 [146,6 a 309,4] | 272 |
| sin (x1,0) | cupo +20 % (444 mil t) | mitad | Evitando dic-ene | 51,7 % (± 3,1) | 201,7 [129,3 a 289,8] | 322 |
| sin (x1,0) | cupo +20 % (444 mil t) | base | Parejo | 96,7 % (± 1,1) | 143,8 [89,5 a 210,9] | 941 |
| sin (x1,0) | cupo +20 % (444 mil t) | base | Histórico | 96,6 % (± 1,1) | 147,6 [92,5 a 215,6] | 934 |
| sin (x1,0) | cupo +20 % (444 mil t) | base | Concentrado sep-nov | 95,9 % (± 1,2) | 159,6 [102,8 a 228,5] | 907 |
| sin (x1,0) | cupo +20 % (444 mil t) | base | Evitando dic-ene | 96,6 % (± 1,1) | 150,6 [95,2 a 218,7] | 933 |
| sin (x1,0) | cupo +20 % (444 mil t) | doble | Parejo | 100,0 % (± 0,0) | 97,2 [60,5 a 142,5] | 1000 |
| sin (x1,0) | cupo +20 % (444 mil t) | doble | Histórico | 100,0 % (± 0,0) | 97,1 [60,4 a 142,4] | 1000 |
| sin (x1,0) | cupo +20 % (444 mil t) | doble | Concentrado sep-nov | 100,0 % (± 0,0) | 98,1 [61,5 a 143,2] | 1000 |
| sin (x1,0) | cupo +20 % (444 mil t) | doble | Evitando dic-ene | 100,0 % (± 0,0) | 99,2 [62,2 a 144,7] | 1000 |
| x2,0 solo desovantes | cupo base (370 mil t) | mitad | Parejo | 11,6 % (± 2,0) | 166,0 [103,3 a 243,5] | 24 |
| x2,0 solo desovantes | cupo base (370 mil t) | mitad | Histórico | 10,2 % (± 1,9) | 169,6 [106,6 a 247,1] | 21 |
| x2,0 solo desovantes | cupo base (370 mil t) | mitad | Concentrado sep-nov | 9,1 % (± 1,8) | 172,0 [108,8 a 249,4] | 13 |
| x2,0 solo desovantes | cupo base (370 mil t) | mitad | Evitando dic-ene | 10,4 % (± 1,9) | 161,7 [99,2 a 239,3] | 21 |
| x2,0 solo desovantes | cupo base (370 mil t) | base | Parejo | 75,8 % (± 2,7) | 146,7 [91,3 a 215,2] | 567 |
| x2,0 solo desovantes | cupo base (370 mil t) | base | Histórico | 74,2 % (± 2,7) | 151,0 [94,9 a 219,9] | 540 |
| x2,0 solo desovantes | cupo base (370 mil t) | base | Concentrado sep-nov | 71,3 % (± 2,8) | 164,4 [107,0 a 233,8] | 496 |
| x2,0 solo desovantes | cupo base (370 mil t) | base | Evitando dic-ene | 74,3 % (± 2,7) | 151,0 [94,9 a 219,8] | 548 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | mitad | Parejo | 44,2 % (± 3,1) | 192,0 [119,5 a 281,6] | 254 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | mitad | Histórico | 42,3 % (± 3,1) | 197,8 [124,6 a 287,8] | 226 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | mitad | Concentrado sep-nov | 39,3 % (± 3,0) | 222,3 [147,0 a 312,3] | 192 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | mitad | Evitando dic-ene | 42,4 % (± 3,1) | 198,2 [125,0 a 288,1] | 230 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | base | Parejo | 94,2 % (± 1,4) | 150,6 [93,7 a 220,8] | 894 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | base | Histórico | 93,6 % (± 1,5) | 154,9 [97,2 a 225,9] | 877 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | base | Concentrado sep-nov | 92,7 % (± 1,6) | 165,1 [106,0 a 236,9] | 851 |
| x2,0 solo desovantes | cupo +20 % (444 mil t) | base | Evitando dic-ene | 93,8 % (± 1,5) | 156,1 [98,4 a 226,9] | 882 |

Otras remociones (t/año, `salidas/otras_remociones.csv`): cero 0, mitad 112.942, base 225.884, doble 451.767.

Lectura: el riesgo lo decide sobre todo el nivel de otras remociones; entre calendarios la diferencia es de pocos puntos. La diferencia peor − mejor con su error apareado está en `salidas/montecarlo_1000/resultados.md` y `salidas/agrupamiento.md`. Los márgenes se comparan entre calendarios del mismo escenario, no entre escenarios, porque el costo por unidad de esfuerzo se fija con el parejo de cada escenario.

## Supuestos

| # | Supuesto | Fuente o marca |
|---|---|---|
| 1 | Selectividad logística estimada de las Tablas 11 y 12 (mediana 2005-2023) | CÁLCULO PROPIO, no publicado; no coincide con la edad de primera captura de 2,5 años que cita el ITO 047/25 |
| 2 | Selectividad de las edades 6 y 7+ igual a 1,00 | SUPUESTO sin fuente (no se pueden estimar: 7+ es grupo plus) |
| 3 | Pesos por edad iguales todos los años, interpolados linealmente entre enero y julio | Pesos: Renzi y Santos (2018); interpolación: SUPUESTO de modelo (ENCARGO) |
| 4 | Proporción de maduros de la Tabla 6 para ambos sexos | ITO 047/25, Tabla 6; no se pudo confirmar si es de hembras o de ambos sexos |
| 5 | Reclutamiento log-normal AR(1), que NO depende de la biomasa reproductiva | Parámetros: ITO 047/25, Tabla 11; la independencia de la biomasa es SUPUESTO sin fuente (limitación) |
| 6 | El cupo se pesca entero en 2026-2035 | SUPUESTO de diseño (ENCARGO); en 2024 se pescó 92 % y en 2025 86 % (MAGyP) |
| 7 | Calendario concentrado: 60 % del cupo en sep-nov | SUPUESTO de diseño (ENCARGO) |
| 8 | Otras remociones constantes, iguales al promedio 2022-2024 (225.884 t/año) | Valor: CÁLCULO PROPIO con ITO 047/25 Tablas 1, 4, 5 y 9; que sean constantes es SUPUESTO (ENCARGO) |
| 9 | Otras remociones repartidas parejo por mes y con la misma selectividad que la pesca argentina | SUPUESTO sin fuente (no hay reparto mensual publicado) |
| 10 | El descarte no crece con el esfuerzo | SUPUESTO sin fuente (ENCARGO lo declara) |
| 11 | "Colapso" = repetición en la que algún mes no se puede pescar el total (cupo + otras remociones); desde ahí la remoción se limita a f = 0,910 y la repetición cuenta bajo el umbral desde ese año. No es lo mismo que quedar bajo 600.000 t | Valor: ITO 047/25 Tabla 12 (máximo de 1994); la regla es SUPUESTO de modelo |
| 12 | Agrupamiento al desovar: capturabilidad x1,0 / x1,5 / x2,0 en nov-abr | SUPUESTO sin fuente |
| 13 | Agrupamiento 'solo desovantes': 1 + (mult − 1) × proporción de maduros | SUPUESTO de modelo, sin fuente |
| 14 | Precio de muelle 700 / 900 / 1.100 $/kg, fijo durante los 10 años | Rango: fuentes del sector, no oficial; 900 y precio constante: SUPUESTO sin fuente |
| 15 | Costo de esfuerzo = 40 / 50 / 60 % del ingreso del parejo; esfuerzo ∝ t / (capturabilidad × biomasa) | SUPUESTO sin fuente (ENCARGO) |
| 16 | Tripulación NO incluida en el costo | No hay datos firmes (el sector cita ~60 % de la facturación contra 35 % de referencia). En el caso base no cambia el orden de los calendarios; fuera de él puede cambiarlo (web/test_exportar.py) |
| 17 | Precio estacional solo como sensibilidad | MAGyP/INDEC, un solo año (2025), sin feb-may; es precio de exportación, no de muelle |
| 18 | Umbral de 600.000 t de biomasa reproductiva al 1 de enero (solo la condición de biomasa) | Parte de biomasa del punto biológico de referencia objetivo (PBRO) del INIDEP para el efectivo sur: biomasa reproductiva mayor o igual a 600.000 t con grandes reproductores sobre reproductores no inferior a 18 % (ITO 047/25, CBA 2026; antecedente: ITO 32/2024, CBA 2025). El modelo usa solo la condición de biomasa, no la del 18 %. Es un objetivo de manejo, no un límite de colapso: quedar debajo no significa que el stock colapse. El INIDEP menciona además un PBRO alternativo de 810.000 t (30 % de la BRV) y el 20 % de la BRV (unas 540.000 t) como posible límite; el modelo no los usa. |
| 19 | Mapa de la página: posiciones de peces y barcos | Ilustrativo; costa y profundidad: Natural Earth |

## Parámetros del modelo

Valores de `config.toml`; la selectividad ajustada se calcula con `motor.py`. Copia en `salidas/parametros_modelo.csv`.

| Parámetro | Valor | Fuente |
|---|---|---|
| Mortalidad natural M | 0,3 por año (0,025 por mes), todas las edades | INIDEP ITO 047/25, Tabla 6 |
| Peso medio en enero por edad 1..7+ (kg) | 0,044 / 0,160 / 0,351 / 0,613 / 0,925 / 1,272 / 1,898 | Renzi y Santos (2018), INIDEP II 012/18, promedio 1996-2011 |
| Peso medio en julio por edad 1..7+ (kg) | 0,103 / 0,264 / 0,495 / 0,790 / 1,124 / 1,483 / 2,113 | Renzi y Santos (2018), INIDEP II 012/18, promedio 1996-2011 |
| Proporción de maduros por edad 1..7+ | 0,000 / 0,103 / 0,893 / 0,997 / 1,000 / 1,000 / 1,000 | INIDEP ITO 047/25, Tabla 6 (cita a Suby y Santos 2024) |
| Umbral de biomasa reproductiva (1 de enero) | 600.000 t | PBRO del INIDEP para el efectivo sur: ITO 047/25 (CBA 2026); antecedente ITO 32/2024 (CBA 2025). Se usa solo la condición de biomasa, no la de grandes reproductores ≥ 18 %. Objetivo, no límite de colapso |
| Reclutamiento: media de R (edad 1) | 2.430 millones de peces | INIDEP ITO 047/25, Tabla 11 (1986-2024) |
| Reclutamiento: desvío de ln R | 0,28 | INIDEP ITO 047/25, Tabla 11 |
| Reclutamiento: autocorrelación de ln R (rezago 1) | 0,52 | INIDEP ITO 047/25, Tabla 11 |
| Selectividad, mediana por edad 1..5 | 0,27 / 0,87 / 0,99 / 1,00 / 1,00 | CÁLCULO PROPIO con Tablas 11 y 12 (2005-2023); no es un dato publicado |
| Selectividad logística ajustada (a50, delta) | 1,344 años, 0,346 | CÁLCULO PROPIO (mínimos cuadrados, motor.ajustar_logistica) |
| Selectividad usada por edad 1..7+ | 0,270 / 0,870 / 0,992 / 1,000 / 1,000 / 1,000 / 1,000 | CÁLCULO PROPIO; edades 6 y 7+ no estimables (SUPUESTO: 1,00) |
| Estructura inicial (enero 2024) | números por edad de la Tabla 12 | INIDEP ITO 047/25, Tabla 12 |
| Perfil mensual de desembarques zona S 41 (% ene..dic) | 3,7 / 6,9 / 8,3 / 8,4 / 7,1 / 5,8 / 9,4 / 8,8 / 9,7 / 12,3 / 11,7 / 7,8 | CÁLCULO PROPIO con desembarques MAGyP |
| Cupo 2026 (CMP) | 370.000 t; +20 %: 444.000 t | Resolución CFP 16/2025; el +20 % es escenario del ENCARGO |
| Cupos 2024 y 2025 y fracción desembarcada | 319.000 t (0,92) y 339.000 t (0,86) | ENCARGO; fracción: desembarques MAGyP zona S 41 |
| Otras remociones base | 225.884 t/año (escenarios x0 / x0,5 / x1 / x2) | CÁLCULO PROPIO, promedio 2022-2024 de captura_total_composicion.csv (ITO 047/25 Tablas 1, 4, 5, 9) |
| f máxima tras un colapso | 0,910 (1994) | INIDEP ITO 047/25, Tabla 12 |
| Concentrado sep-nov | 60 % del cupo en sep-nov | SUPUESTO de diseño (ENCARGO) |
| Multiplicador de agrupamiento nov-abr | 1,0 / 1,5 / 2,0 | SUPUESTO sin fuente |
| Precio de muelle | 700 / 900 / 1.100 $/kg | Fuentes del sector, no oficial; 900 es punto intermedio (SUPUESTO) |
| Peso del costo de esfuerzo | 40 / 50 / 60 % del ingreso del parejo | SUPUESTO sin fuente (ENCARGO) |
| Precio de exportación 2025 por mes (USD/t) | 2.640 / s/d / s/d / s/d / s/d / 2.454 / 2.564 / 2.625 / 2.739 / 2.632 / 2.412 / 2.407 | MAGyP, Informes de Coyuntura (datos INDEC); enero de otra serie; solo sensibilidad |
| Monte Carlo | 1.000 repeticiones, semilla 20260101, horizonte 2026-2035 | Decisión de método (ENCARGO); números aleatorios comunes entre calendarios |

## Validación

### Biomasa 2015-2024 (`salidas/validacion_2015_2024.csv`, paso 2)

Modelo arrancado en enero de 2015 con la f real de cada año (Tabla 11), contra la biomasa del INIDEP al 1 de enero.

| Año | BT INIDEP (t) | BT modelo (t) | Error BT | BR INIDEP (t) | BR modelo (t) | Error BR |
|---|---|---|---|---|---|---|
| 2015 | 877.390 | 877.331 | -0,01 % | 537.440 | 537.342 | -0,02 % |
| 2016 | 943.640 | 942.978 | -0,07 % | 620.050 | 619.710 | -0,05 % |
| 2017 | 1.017.500 | 1.016.500 | -0,10 % | 662.630 | 661.937 | -0,10 % |
| 2018 | 1.088.300 | 1.086.837 | -0,13 % | 675.580 | 674.565 | -0,15 % |
| 2019 | 1.165.500 | 1.163.725 | -0,15 % | 792.650 | 791.215 | -0,18 % |
| 2020 | 1.150.900 | 1.148.514 | -0,21 % | 758.470 | 756.609 | -0,25 % |
| 2021 | 1.155.400 | 1.153.253 | -0,19 % | 784.360 | 782.614 | -0,22 % |
| 2022 | 1.121.300 | 1.118.786 | -0,22 % | 736.820 | 734.744 | -0,28 % |
| 2023 | 1.154.800 | 1.152.383 | -0,21 % | 717.490 | 715.566 | -0,27 % |
| 2024 | 1.208.400 | 1.205.660 | -0,23 % | 777.260 | 775.035 | -0,29 % |

Error absoluto medio 2016-2024: BT 0,17 %, BR 0,20 %. Máximo 2015-2024: BT 0,23 %, BR 0,29 %. Fuera de muestra (selectividad estimada con 2005-2019, arranque 2020): error máximo BT 0,02 %, BR 0,03 %.

### Captura 2015-2024 (`salidas/validacion_captura.csv`, paso 2b)

Captura del modelo contra la captura total de la Tabla 9 (desembarque argentino corregido + otros países + descarte + incidental de langostino).

| Año | Captura T9 (t) | Captura modelo (t) | Error t | Peces T9 (miles) | Peces modelo (miles) | Error número |
|---|---|---|---|---|---|---|
| 2015 | 381.326 | 376.490 | -1,3 % | 1.068.496 | 1.029.736 | -3,6 % |
| 2016 | 406.147 | 413.101 | 1,7 % | 1.155.328 | 1.068.354 | -7,5 % |
| 2017 | 419.309 | 441.613 | 5,3 % | 1.265.787 | 1.187.372 | -6,2 % |
| 2018 | 439.664 | 453.574 | 3,2 % | 1.238.030 | 1.201.280 | -3,0 % |
| 2019 | 523.773 | 550.084 | 5,0 % | 1.407.857 | 1.405.733 | -0,2 % |
| 2020 | 465.431 | 512.732 | 10,2 % | 1.326.379 | 1.308.609 | -1,3 % |
| 2021 | 516.096 | 563.932 | 9,3 % | 1.405.074 | 1.414.702 | 0,7 % |
| 2022 | 483.941 | 525.075 | 8,5 % | 1.433.139 | 1.381.490 | -3,6 % |
| 2023 | 508.946 | 520.855 | 2,3 % | 1.461.072 | 1.412.621 | -3,3 % |
| 2024 | 513.858 | 551.139 | 7,3 % | 1.431.425 | 1.460.533 | 2,0 % |

Error medio: toneladas 5,1 % (rango -1,3 a 10,2), número de peces -2,6 % (rango -7,5 a 2,0). El modelo da más toneladas porque su peso medio por pez es mayor que el de la Tabla 9 (usa el peso a mitad de mes de Renzi y Santos 2018).

### Riesgo con el criterio del INIDEP (`salidas/comparacion_inidep.md`)

Probabilidad de BR < 600.000 t en 2029 y 2033 (criterio del ITO 047/25) junto a la de "algún año" 2026-2035; son criterios distintos. Generado por `comparacion_inidep.py`; datos en `salidas/comparacion_inidep.csv`.

## Figuras

En `figuras_informe/`: las `0*.png` las genera este script; las `captura_*.png`, `web/capturas_pagina.py` (página a 1920 x 1080).

- `01_calendarios.png`
- `02_validacion_biomasa_2015_2024.png`
- `03_validacion_captura_2015_2024.png`
- `04_bandas_biomasa_por_calendario.png`
- `05_riesgo_vs_otras_remociones.png`
- `06_margen_vs_riesgo.png`
- `07_agrupamiento_riesgo_por_calendario.png`
- `captura_a_historico_cupo_base.png`
- `captura_b_concentrado_cupo_base.png`
- `captura_c_parejo_cupo_base.png`
- `captura_d_concentrado_cupo_mas20.png`
- `captura_e1_mapa_noviembre_2026.png`
- `captura_e2_mapa_enero_2027.png`
