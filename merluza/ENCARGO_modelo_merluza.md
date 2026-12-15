# Encargo: simulación estacional de la merluza común (stock sur de 41° S)

Este archivo es para pegarle a Claude Code (o dejarlo en la raíz del repo como CLAUDE.md). Todos los datos salen del documento "Merluza: marco teórico, datos y fuentes". Los supuestos están marcados como SUPUESTO y hay que declararlos en la presentación.

## Pregunta
¿En qué meses conviene pescar el cupo anual para ganar más sin que caiga la biomasa reproductiva por debajo de 600.000 t?

## Qué construir primero (versión mínima)
1. Motor mensual del stock sur, con reclutamiento aleatorio.
2. Validación: con el reclutamiento y la mortalidad por pesca reales de 2015 a 2024 (tabla de abajo), la biomasa total y la reproductiva tienen que parecerse a las del INIDEP. Si no, ajustar la selectividad y la estructura inicial antes de seguir.
3. Calendarios de pesca y corridas Monte Carlo (10 años, 1.000 repeticiones, semilla fija, números aleatorios comunes entre calendarios para que la comparación sea justa).
4. Gráficos para diapositivas (matplotlib): ingreso contra probabilidad de caer bajo 600.000 t, por calendario.
Mercado, mapas y video van después, sobre este motor.

## Modelo
- Paso: un mes. Estado: número de peces por edad 1, 2, 3, 4, 5, 6, 7+.
- Mortalidad natural M = 0,3 por año (0,3/12 por mes), igual para todas las edades. Fuente: INIDEP ITO 047/25, Tabla 6.
- Reclutamiento: una vez por año entran los peces de edad 1. Log-normal: ln R = mu + sigma*Z, con sigma ≈ 0,28 y media de R ≈ 2.430 millones de peces. Autocorrelación de ln R con rezago 1 de 0,52 (usar AR(1) para que haya años malos seguidos). Fuente: INIDEP ITO 047/25, Tabla 11 (1986-2024).
- Pesca: cada mes se pesca la parte del cupo anual que dice el calendario. Se resuelve la mortalidad por pesca mensual para que la captura en toneladas sea exactamente esa (ecuación de captura de Baranov, con selectividad por edad).
- Mortalidad por pesca por edad: F(edad, año) = f(año) x S(edad), con S una selectividad logística (INIDEP ITO 047/25, Anexo I, que no se pudo leer entero). La columna F de la Tabla 11 es el factor f(año), no un promedio ni la F de la edad más pescada.
- Selectividad S(edad), CÁLCULO PROPIO (no es un dato publicado): sale de despejar S en N(edad+1, año+1) = N(edad, año) x exp(-(M + f(año) x S(edad))), con los números por edad de la Tabla 12 y f de la Tabla 11, años 2005 a 2023. Mediana de los años: edad 1: 0,27; edad 2: 0,87; edad 3: 0,99; edad 4: 1,00; edad 5: 1,00. Para 6 y 7+ no se puede estimar (el grupo 7+ es un grupo plus), usar 1,00. Esto no coincide con la "edad de primera captura de 2,5 años" que cita el informe, así que usar los valores estimados y declararlo. Ajustar una curva logística a esos valores para la simulación.
- Estructura inicial: NO hay que reconstruirla. La Tabla 12 (ITO 047/25, p. 26) da los números por edad de cada año, 1986 a 2024 (archivo `tabla12_numeros_edad_y_F.csv`). Se toma de ahí el vector de cualquier enero. Aviso: el valor de la edad 2 de 2009 salió ilegible de la fuente y quedó vacío.
- Biomasa total y reproductiva, VERIFICADO: la Tabla 11 las da "a inicios de cada año", y se reproducen con los números de la Tabla 12 como BT = suma de N x peso de enero, y BR = suma de N x proporción de maduros x peso de enero. La diferencia con la Tabla 11 es menor a 0,07% en 2015-2024. Entonces la biomasa reproductiva se mide al 1 de enero (no en noviembre) y se compara con el umbral de 600.000 t en ese momento.
- SUPUESTO hipótesis de agrupamiento: en el desove (noviembre a abril, pico dic-ene) la pesca captura más por unidad de esfuerzo. Implementarlo con un parámetro que se pueda prender y apagar, y correr con y sin.

## Parámetros biológicos (fuente)
Pesos medios por edad (kg), ambos sexos, promedio 1996-2011. Renzi y Santos (2018), INIDEP Informe de Investigación 012/18. Se usan los mismos todos los años. Interpolar linealmente entre enero y julio, y de julio a enero del año siguiente (el peso de julio es el de la edad en ese momento).

| Edad | 1 | 2 | 3 | 4 | 5 | 6 | 7+ |
|---|---|---|---|---|---|---|---|
| Peso en enero | 0,044 | 0,160 | 0,351 | 0,613 | 0,925 | 1,272 | 1,898 |
| Peso en julio | 0,103 | 0,264 | 0,495 | 0,790 | 1,124 | 1,483 | 2,113 |

Proporción de maduros por edad (INIDEP ITO 047/25, Tabla 6, p. 11, que cita a Suby y Santos 2024). No se pudo confirmar si es solo de hembras o de ambos sexos.

| Edad | 1 | 2 | 3 | 4 | 5 | 6 | 7+ |
|---|---|---|---|---|---|---|---|
| Maduros | 0,000 | 0,103 | 0,893 | 0,997 | 1,000 | 1,000 | 1,000 |

Desovante grande = edad 5 o más. El punto de referencia del INIDEP pide además que sean al menos 18% de los desovantes.

Parámetros de von Bertalanffy en largo (Renzi y Santos 2018, promedios 1996-2011): hembras L∞ 102,19 cm, K 0,14, t0 −0,39; machos L∞ 53,25 cm, K 0,38, t0 −0,12. Solo hacen falta si se quiere simular el largo; el motor usa pesos.

## Datos para validar y calibrar (INIDEP ITO 047/25, Tabla 11)
Archivo `tabla11_efectivo_sur.csv` (1986-2024): anio, BT_t (biomasa total), BR_t (reproductiva), R_edad1_miles.
Mortalidad por pesca F por año (misma tabla):

| Año | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|---|---|---|
| F | 0,502 | 0,512 | 0,523 | 0,480 | 0,572 | 0,529 | 0,597 | 0,574 | 0,540 | 0,543 |

Nota: la biomasa total de 1986 y de 1994 figura igual en la Tabla 11 (1.194.400 t). No es un error: recalculada con los números por edad de la Tabla 12 da 1.193.671 t y 1.194.001 t. Es una coincidencia.

Validación sugerida (más exigente): estimar la selectividad con los años 2005 a 2019 y comprobar que el modelo reproduce la biomasa de 2020 a 2024 sin volver a ajustarla.

## Cupo y calendarios
- Cupo 2026 del stock sur: 370.000 t (Resolución CFP 16/2025). Cupos anteriores: 339.000 t (2025) y 319.000 t (2024).
- El cupo se pesca entero. Lo que cambia entre calendarios es cuándo.
- Calendarios a comparar: (a) parejo, 1/12 por mes; (b) histórico, según el perfil mensual de desembarques de la zona S 41 de abajo; (c) concentrado en septiembre-noviembre; (d) evitando diciembre y enero.
- Además, cada calendario con el cupo +20%.

Perfil mensual de desembarques de la zona S 41, en % del año (cálculo propio con datos del MAGyP; archivo `desembarques_mensuales_merluza.csv`):

| Ene | Feb | Mar | Abr | May | Jun | Jul | Ago | Sep | Oct | Nov | Dic |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 3,7 | 6,9 | 8,3 | 8,4 | 7,1 | 5,8 | 9,4 | 8,8 | 9,7 | 12,3 | 11,7 | 7,8 |

No hay veda estacional ni "parada de enero" para el stock sur (solo la hay en la zona común argentino-uruguaya). No inventar una.

## Resultados que tiene que dar cada corrida
- Ingreso anual esperado.
- Probabilidad de que la biomasa reproductiva quede por debajo de 600.000 t en algún año del horizonte.
- Gráfico de ambos para los cuatro calendarios, con y sin agrupamiento, y con cupo +20%.

## Ingreso (módulo simple, después del motor)
Ingreso = toneladas pescadas x precio. SUPUESTO con rango (bajo, medio, alto) y declarado como supuesto de fuentes del sector, no oficial:
- Precio de muelle: desde 700 $/kg (enero 2024 a marzo 2025) hasta 1.100 $/kg más IVA (abril 2026). No hay serie mensual publicada.
- Referencia oficial de exportación: filete congelado de merluza USD 3.567,8/t y congelada sin filetear USD 1.866,3/t (INDEC, acumulado a octubre de 2026).
- Costos: el combustible es cerca de 50% del costo de una marea (declaración del sector).
Probar el resultado con los tres precios y ver si cambia qué meses conviene pescar.

## Reglas de trabajo
- No inventar datos. Todo número debe tener fuente en este archivo o estar marcado como SUPUESTO.
- Un script por etapa, con los parámetros en un solo archivo de configuración.
- Guardar las figuras en PNG listas para pegar en diapositivas, con título, ejes con unidades y la fuente de los datos en el pie.
- El profesor aclaró que se puede cambiar parte o todo el código anterior del repo (cardumen genérico). Se puede reorganizar, reemplazar o reutilizar lo que sirva (por ejemplo el Monte Carlo con números aleatorios comunes). Conviene trabajar en una rama de git (por ejemplo `git checkout -b merluza`) para poder volver atrás.
