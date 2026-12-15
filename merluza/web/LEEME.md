# Página de merluza

- **Abrir:** doble clic en `index.html`. No hace falta servidor: los datos vienen de `datos_web.js`
  (copia de `datos_web.json`, porque el navegador no deja leer un .json local).
- **Regenerar los datos** cuando cambie el modelo: `python exportar_web.py` (≈5 min con 1.000
  repeticiones). `python exportar_web.py --solo-trayectorias` rehace solo las trayectorias.
- **Recalcular con valores libres:** doble clic en `iniciar_api_merluza.bat` (API en
  http://localhost:8001). La página detecta la API sola y habilita el botón "Recalcular".
- **Cartografía:** `cartografia.js` sale de Natural Earth (dominio público) con
  `python preparar_cartografia.py <carpeta con los .geojson>`; las capas que usa están en el
  encabezado del script. Costa y profundidad son reales; el relieve de la cordillera es esquemático
  y las posiciones de merluzas y barcos son un dibujo.
- **Iconos:** ver `assets/LEEME.md`.
- **Tests:** `python -m pytest` desde esta carpeta (o desde `merluza/`).

El margen se calcula en la página (`app.js`) con las toneladas y el esfuerzo por mes del JSON.
Precio, peso del costo, agrupamiento y estacionalidad del precio son SUPUESTOS (ver el pie de la página).
