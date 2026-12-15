/* Mapa del Mar Argentino: costa, regiones, profundidad, paralelo 41° S, merluzas y barcos.
 *
 * Costa, provincias, profundidad (isóbatas de 200, 1.000, 2.000, 3.000 y 4.000 m) y ciudades salen
 * de Natural Earth (dominio público), preparados por preparar_cartografia.py en cartografia.js.
 * El relieve de la cordillera es ESQUEMÁTICO (una banda sombreada sobre el límite con Chile).
 * Las POSICIONES de merluzas y barcos son un dibujo: del modelo salen solo su CANTIDAD
 * (merluzas ~ biomasa total del mes, barcos ~ toneladas del mes) y el TAMAÑO de los barcos.
 *
 * Iconos: si existen assets/pez.png y assets/barco.png se usan en lugar de los dibujos vectoriales
 * (ver assets/LEEME.md).
 */
(function () {
  "use strict";

  const G = window.CARTOGRAFIA;
  const EXT = { latN: -36.7, latS: -55.3, lonO: -73.4, lonE: -53.0 };
  const T_POR_PEZ = 40000;      // t de biomasa total por cada merluza dibujada
  const T_POR_BARCO = 4000;     // t pescadas en el mes por cada barco dibujado
  const MAX_BARCOS = 24;
  const COL = {
    plataforma: "#D9EDF1",
    prof: [["200", "#AFD5E1"], ["1000", "#8CBFD3"], ["2000", "#72ACC6"], ["3000", "#5F9BB9"], ["4000", "#4F8BAD"]],
    vecinos: "#E4DECF", argentina: "#E7DBB4", pampa: "#BFD09A", patagonia: "#DEC994", malvinas: "#DEC994",
    cordillera: "#8E7658", costa: "#6F8F95", tinta: "#12303F", tintaSuave: "#3E5A66",
    pez: "#173A4C", barco: "#B8561F",
  };
  const SERIF = "Georgia, 'Times New Roman', serif";

  const sprites = { pez: cargar("assets/pez.png"), barco: cargar("assets/barco.png") };
  function cargar(src) { const img = new Image(); img.src = src; return img; }
  const listo = (img) => img.complete && img.naturalWidth > 0;

  // generador pseudoaleatorio con semilla, para que las posiciones no salten entre cuadros
  function rng(semilla) {
    let s = semilla >>> 0;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  }

  class Mapa {
    constructor(canvas) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.ajustar();
      window.addEventListener("resize", () => { this.ajustar(); this.dibujar(this.ultimo); });
    }

    ajustar() {
      const r = this.canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      this.w = Math.max(300, r.width);
      this.h = Math.max(300, r.height);
      this.canvas.width = this.w * dpr;
      this.canvas.height = this.h * dpr;
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      // proyección equirectangular con la longitud corregida por cos(latitud media); llena el lienzo
      this.k = Math.cos((46 * Math.PI) / 180);
      const ancho = (EXT.lonE - EXT.lonO) * this.k, alto = EXT.latN - EXT.latS;
      this.esc = Math.max(this.w / ancho, this.h / alto);
      this.x0 = (this.w - ancho * this.esc) / 2;
      this.y0 = (this.h - alto * this.esc) / 2;
      this.prepararGeometria();
    }

    xy(lat, lon) {
      return [this.x0 + (lon - EXT.lonO) * this.k * this.esc, this.y0 + (EXT.latN - lat) * this.esc];
    }

    /* anillos como listas planas [lon, lat, lon, lat, ...] -> un Path2D (se rellena con evenodd) */
    camino(anillos) {
      const p = new Path2D();
      for (const r of anillos) {
        for (let i = 0; i < r.length; i += 2) {
          const [x, y] = this.xy(r[i + 1], r[i]);
          i ? p.lineTo(x, y) : p.moveTo(x, y);
        }
        p.closePath();
      }
      return p;
    }

    prepararGeometria() {
      const P = G.paises;
      this.geo = {
        prof: COL.prof.map(([m, color]) => [this.camino(G.batimetria[m]), color]),
        vecinos: this.camino([...P.chile, ...P.uruguay, ...P.brasil]),
        chile: this.camino(P.chile),
        argentina: this.camino(P.argentina),
        malvinas: this.camino(P.malvinas),
        pampa: this.camino(G.regiones.pampa),
        patagonia: this.camino(G.regiones.patagonia),
      };
      // lugares posibles para merluzas y barcos: plataforma (< 200 m) al sur de 41° S
      const c = this.ctx, azar = rng(41), dentro = (p, x, y) => c.isPointInPath(p, x, y, "evenodd");
      this.lugares = [];
      for (let i = 0; this.lugares.length < 260 && i < 30000; i++) {
        const lat = -41.5 - azar() * 13;
        const lon = -68.5 + azar() * 12;
        const [x, y] = this.xy(lat, lon);
        if (x < 10 || x > this.w - 10 || y < 10 || y > this.h - 10) continue;
        if (dentro(this.geo.argentina, x, y) || dentro(this.geo.chile, x, y) || dentro(this.geo.malvinas, x, y)) continue;
        if (dentro(this.geo.prof[0][0], x, y)) continue;   // más hondo que 200 m
        this.lugares.push([x, y, azar()]);
      }
      // los barcos usan otro orden de lugares que las merluzas
      this.lugaresBarcos = this.lugares.slice().sort((a, b) => a[2] - b[2]);
    }

    /* estado: {BT_t, toneladas_t, toneladasMax_t, t (segundos, para animar)} */
    dibujar(estado) {
      if (!estado) return;
      this.ultimo = estado;
      const c = this.ctx, g = this.geo;
      c.clearRect(0, 0, this.w, this.h);
      // mar y profundidad
      c.fillStyle = COL.plataforma;
      c.fillRect(0, 0, this.w, this.h);
      for (const [p, color] of g.prof) { c.fillStyle = color; c.fill(p, "evenodd"); }
      // tierra: vecinos, Argentina y regiones
      c.fillStyle = COL.vecinos; c.fill(g.vecinos, "evenodd");
      c.fillStyle = COL.argentina; c.fill(g.argentina, "evenodd");
      c.fillStyle = COL.pampa; c.fill(g.pampa, "evenodd");
      c.fillStyle = COL.patagonia; c.fill(g.patagonia, "evenodd");
      c.fillStyle = COL.malvinas; c.fill(g.malvinas, "evenodd");
      this.relieve();
      c.strokeStyle = COL.costa; c.lineWidth = 0.7;
      c.stroke(g.argentina); c.stroke(g.vecinos); c.stroke(g.malvinas);
      this.rotulos();
      // merluzas: cantidad proporcional a la biomasa total del mes
      const nPeces = Math.min(this.lugares.length, Math.round(estado.BT_t / T_POR_PEZ));
      for (let i = 0; i < nPeces; i++) {
        const [x, y, fase] = this.lugares[i];
        const der = Math.cos(estado.t * 0.6 + fase * 6.28) >= 0;
        this.pez(x + Math.sin(estado.t * 0.6 + fase * 6.28) * 4, y + Math.cos(estado.t + fase * 6.28) * 1.2, 9.5, der);
      }
      // barcos: cantidad según las toneladas del mes; tamaño según las toneladas respecto del máximo
      const t = estado.toneladas_t;
      const nBarcos = Math.min(MAX_BARCOS, Math.round(t / T_POR_BARCO));
      const tam = 8 + 8 * Math.sqrt(t / Math.max(1, estado.toneladasMax_t));
      for (let i = 0; i < nBarcos; i++) {
        const [x, y, fase] = this.lugaresBarcos[(i * 11) % this.lugaresBarcos.length];
        this.barco(x, y + Math.sin(estado.t * 1.5 + fase * 6.28) * 1.2, tam);
      }
      this.leyendaProfundidad();
    }

    /* Relieve esquemático: Chile en marrón y una banda sombreada del lado argentino del límite. */
    relieve() {
      const c = this.ctx, g = this.geo;
      const grad = c.createLinearGradient(0, 0, this.xy(-45, -70)[0], 0);
      grad.addColorStop(0, "#A89377");
      grad.addColorStop(1, COL.cordillera);
      c.fillStyle = grad; c.fill(g.chile, "evenodd");
      c.save();
      c.clip(g.argentina, "evenodd");
      c.lineJoin = "round";
      [[30, "rgba(142,118,88,0.28)"], [16, "rgba(142,118,88,0.45)"], [7, "rgba(120,96,70,0.6)"]].forEach(([ancho, color]) => {
        c.strokeStyle = color; c.lineWidth = ancho; c.stroke(g.chile);
      });
      c.restore();
    }

    rotulos() {
      const c = this.ctx;
      const txt = (t, lat, lon, { color = COL.tinta, fuente = `13px ${SERIF}`, alin = "left", halo = null } = {}) => {
        const [x, y] = this.xy(lat, lon);
        c.font = fuente; c.textAlign = alin;
        if (halo) { c.strokeStyle = halo; c.lineWidth = 3; c.lineJoin = "round"; c.strokeText(t, x, y); }
        c.fillStyle = color; c.fillText(t, x, y);
      };
      // paralelo 41° S
      const [, y41] = this.xy(-41, 0);
      c.strokeStyle = COL.tinta; c.lineWidth = 1.3; c.setLineDash([7, 5]);
      c.beginPath(); c.moveTo(0, y41); c.lineTo(this.w, y41); c.stroke();
      c.setLineDash([]);
      c.font = `13px ${SERIF}`; c.textAlign = "right"; c.fillStyle = COL.tinta;
      c.fillText("41° S", this.w - 12, y41 - 7);
      // regiones y mar
      txt("Región pampeana", -37.6, -64.6, { fuente: `italic 14px ${SERIF}`, color: COL.tintaSuave });
      txt("Patagonia", -44.6, -70.3, { fuente: `italic 15px ${SERIF}`, color: COL.tintaSuave });
      txt("Chile", -49.5, -73.1, { fuente: `italic 13px ${SERIF}`, color: "#F5F2EA" });
      txt("Océano Atlántico", -44.0, -56.6, { fuente: `italic bold 15px ${SERIF}`, color: "#F5F2EA", alin: "center" });
      txt("Plataforma continental", -49.2, -63.0, { fuente: `italic 13px ${SERIF}`, color: COL.tintaSuave, alin: "center" });
      txt("Islas Malvinas", -52.75, -59.2, { fuente: `italic 12px ${SERIF}`, color: COL.tinta, alin: "center", halo: "rgba(217,237,241,0.9)" });
      // ciudades
      for (const ci of G.ciudades) {
        const [x, y] = this.xy(ci.lat, ci.lon);
        c.fillStyle = COL.tinta;
        c.beginPath(); c.arc(x, y, 3.2, 0, Math.PI * 2); c.fill();
        const arriba = ci.lat < EXT.latS + 1;          // cerca del borde de abajo: rótulo arriba del punto
        txt(ci.nombre, ci.lat + (arriba ? 0.3 : -0.12), ci.lon - 0.35, { alin: "right", fuente: `12.5px ${SERIF}`, halo: "rgba(245,242,234,0.85)" });
      }
    }

    leyendaProfundidad() {
      const c = this.ctx;
      const filas = [["0-200 m", COL.plataforma], ["200-1.000 m", COL.prof[0][1]], ["1.000-2.000 m", COL.prof[1][1]],
                     ["2.000-4.000 m", COL.prof[3][1]], ["más de 4.000 m", COL.prof[4][1]]];
      const x0 = this.w - 132, y0 = this.h - 22 - filas.length * 17;
      c.fillStyle = "rgba(245,242,234,0.92)";
      c.beginPath(); c.roundRect(x0 - 10, y0 - 24, 132, filas.length * 17 + 34, 6); c.fill();
      c.font = "600 11px Inter, system-ui, sans-serif"; c.textAlign = "left"; c.fillStyle = COL.tinta;
      c.fillText("Profundidad", x0, y0 - 8);
      c.font = "11px Inter, system-ui, sans-serif";
      filas.forEach(([t, color], i) => {
        c.fillStyle = color; c.fillRect(x0, y0 + i * 17, 14, 11);
        c.strokeStyle = "rgba(18,48,63,0.25)"; c.lineWidth = 1; c.strokeRect(x0 + 0.5, y0 + i * 17 + 0.5, 13, 10);
        c.fillStyle = COL.tinta; c.fillText(t, x0 + 20, y0 + i * 17 + 10);
      });
    }

    pez(x, y, tam, derecha) {
      const c = this.ctx;
      c.save(); c.translate(x, y); if (!derecha) c.scale(-1, 1);
      if (listo(sprites.pez)) { c.drawImage(sprites.pez, -tam * 1.4, -tam / 2, tam * 2.8, tam); c.restore(); return; }
      c.fillStyle = COL.pez;
      c.beginPath();                                    // cuerpo alargado (merluza)
      c.moveTo(tam * 1.1, 0);
      c.quadraticCurveTo(tam * 0.5, -tam * 0.5, -tam * 0.7, -tam * 0.12);
      c.lineTo(-tam * 0.7, tam * 0.12);
      c.quadraticCurveTo(tam * 0.5, tam * 0.5, tam * 1.1, 0);
      c.fill();
      c.beginPath();                                    // cola
      c.moveTo(-tam * 0.6, 0); c.lineTo(-tam * 1.25, -tam * 0.42); c.lineTo(-tam * 1.1, 0); c.lineTo(-tam * 1.25, tam * 0.42);
      c.closePath(); c.fill();
      c.fillStyle = "#F5F2EA";
      c.beginPath(); c.arc(tam * 0.68, -tam * 0.06, tam * 0.09, 0, Math.PI * 2); c.fill();
      c.restore();
    }

    barco(x, y, tam) {
      const c = this.ctx;
      if (listo(sprites.barco)) { c.drawImage(sprites.barco, x - tam, y - tam, tam * 2, tam * 1.4); return; }
      c.save(); c.translate(x, y);
      c.fillStyle = COL.barco;
      c.beginPath();                                    // casco
      c.moveTo(-tam, -tam * 0.05); c.lineTo(tam, -tam * 0.05); c.lineTo(tam * 0.65, tam * 0.45); c.lineTo(-tam * 0.7, tam * 0.45);
      c.closePath(); c.fill();
      c.fillRect(-tam * 0.15, -tam * 0.55, tam * 0.55, tam * 0.5);   // puente
      c.fillStyle = "#F5F2EA";
      c.fillRect(-tam * 0.05, -tam * 0.45, tam * 0.35, tam * 0.18);  // ventanas
      c.strokeStyle = COL.tinta; c.lineWidth = 1;
      c.beginPath(); c.moveTo(-tam * 0.6, -tam * 0.05); c.lineTo(-tam * 0.6, -tam); c.stroke();   // pluma
      c.fillStyle = "#F5F2EA";
      c.beginPath(); c.moveTo(-tam * 0.6, -tam); c.lineTo(-tam * 0.15, -tam * 0.85); c.lineTo(-tam * 0.6, -tam * 0.7); c.fill();
      c.restore();
    }
  }

  Mapa.T_POR_PEZ = T_POR_PEZ;
  Mapa.T_POR_BARCO = T_POR_BARCO;
  Mapa.MAX_BARCOS = MAX_BARCOS;
  window.MapaMerluza = Mapa;
})();
