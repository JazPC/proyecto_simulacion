# Sprites del mapa

Si se ponen en esta carpeta estos archivos, el mapa los usa en lugar de los dibujos vectoriales:

| Archivo | Qué es | Tamaño sugerido |
|---|---|---|
| `pez.png` | merluza mirando a la derecha, fondo transparente | 128 x 64 px |
| `barco.png` | barco pesquero visto de costado, fondo transparente | 128 x 90 px |

No hace falta tocar código: `mapa.js` intenta cargarlos al abrir la página y, si no existen, dibuja
los peces y barcos con canvas.
