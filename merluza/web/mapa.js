/* Mapa ilustrativo del Mar Argentino: costa, plataforma continental, paralelo 41° S, peces y barcos.
 *
 * ILUSTRATIVO: la costa y el borde de la plataforma (isóbata de ~200 m) son trazos esquemáticos
 * aproximados a mano, no un dato geográfico. Las posiciones de peces y barcos no salen del modelo:
 * solo su CANTIDAD (peces ~ biomasa total del mes, barcos ~ toneladas del mes) y el TAMAÑO de
 * los barcos salen de los datos.
 *
 * Sprites: si existen assets/pez.png y assets/barco.png se usan en lugar de los dibujos vectoriales
 * (ver assets/LEEME.md). Si no están, se dibujan con canvas.
 */
(function () {
  "use strict";

  // [latitud, longitud] aproximadas, de norte a sur (ilustrativo)
  const COSTA = [
    [-37.6, -57.3], [-38.0, -57.55], [-38.6, -58.7], [-38.9, -60.1], [-39.0, -61.3], [-38.95, -62.0],
    [-39.4, -62.1], [-39.9, -62.1], [-40.55, -62.25], [-41.03, -62.8], [-41.15, -63.8], [-40.8, -64.9],
    [-41.6, -65.1], [-42.05, -65.0], [-42.1, -64.3], [-42.1, -63.75], [-42.5, -63.6], [-42.77, -63.65],
    [-42.6, -64.3], [-42.77, -65.0], [-42.98, -64.35], [-43.3, -65.05], [-44.05, -65.2], [-44.8, -65.6],
    [-45.05, -65.6], [-45.4, -66.9], [-45.87, -67.5], [-46.44, -67.52], [-46.8, -67.2], [-47.1, -65.9],
    [-47.75, -65.9], [-48.4, -66.6], [-49.3, -67.7], [-50.0, -68.4], [-50.8, -69.1], [-51.6, -69.0],
    [-52.33, -68.35], [-52.55, -68.6], [-53.2, -68.2], [-53.8, -67.7], [-54.3, -66.8], [-54.65, -65.1],
    [-54.85, -65.3], [-54.9, -66.6], [-54.8, -68.3], [-55.0, -68.8],
  ];
  // Borde aproximado de la plataforma continental (~200 m), ilustrativo
  const PLATAFORMA = [
    [-37.6, -55.0], [-38.5, -55.6], [-40.0, -56.3], [-42.0, -58.0], [-44.0, -59.6], [-46.0, -60.4],
    [-48.0, -60.8], [-49.5, -59.5], [-50.5, -57.5], [-52.5, -57.0], [-53.6, -59.0], [-54.6, -62.0],
    [-55.0, -65.0], [-55.2, -67.5], [-55.4, -68.8],
  ];
  const MALVINAS = [
    [[-51.25, -60.6], [-51.45, -59.9], [-51.75, -59.3], [-52.2, -59.8], [-52.0, -60.7], [-51.6, -61.2]],
    [[-51.3, -59.1], [-51.4, -58.2], [-51.6, -57.7], [-51.95, -58.3], [-52.25, -59.0], [-51.8, -59.2]],
  ];
  const ISLA_ESTADOS = [[-54.7, -64.7], [-54.65, -63.8], [-54.85, -63.9], [-54.85, -64.6]];
  const EXT = { latN: -37.6, latS: -55.6, lonO: -70.0, lonE: -54.0 };

  const sprites = { pez: cargar("assets/pez.png"), barco: cargar("assets/barco.png") };
  function cargar(src) {
    const img = new Image();
    img.src = src;
    return img;
  }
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
      // proyección equirectangular con la escala de longitud corregida por cos(lat media)
      const k = Math.cos((47 * Math.PI) / 180);
      const anchoGrados = (EXT.lonE - EXT.lonO) * k;
      const altoGrados = EXT.latN - EXT.latS;
      this.esc = Math.min(this.w / anchoGrados, this.h / altoGrados);
      this.k = k;
      this.x0 = (this.w - anchoGrados * this.esc) / 2;
      this.y0 = (this.h - altoGrados * this.esc) / 2;
      this.prepararGeometria();
    }

    xy([lat, lon]) {
      return [this.x0 + (lon - EXT.lonO) * this.k * this.esc, this.y0 + (EXT.latN - lat) * this.esc];
    }

    camino(puntos, cerrar) {
      const p = new Path2D();
      puntos.forEach((pt, i) => { const [x, y] = this.xy(pt); i ? p.lineTo(x, y) : p.moveTo(x, y); });
      if (cerrar) p.closePath();
      return p;
    }

    prepararGeometria() {
      const oeste = EXT.lonO - 30;   // la tierra llena todo el borde oeste del lienzo
      this.tierra = this.camino([[EXT.latN + 10, oeste], [EXT.latN + 10, COSTA[0][1]], ...COSTA,
                                 [EXT.latS - 1, COSTA.at(-1)[1]], [EXT.latS - 1, oeste]], true);
      this.malvinas = MALVINAS.map((isla) => this.camino(isla, true));
      this.estados = this.camino(ISLA_ESTADOS, true);
      this.plataforma = this.camino([...PLATAFORMA, ...COSTA.slice().reverse()], true);
      this.bordePlataforma = this.camino(PLATAFORMA, false);
      // lugares posibles para peces y barcos: dentro de la plataforma, al sur de 41° S
      const azar = rng(41);
      this.lugares = [];
      for (let i = 0; this.lugares.length < 260 && i < 20000; i++) {
        const lat = -41.3 - azar() * 13.5;
        const lon = -68 + azar() * 12;
        const [x, y] = this.xy([lat, lon]);
        const enMar = !this.ctx.isPointInPath(this.tierra, x, y) &&
          !this.malvinas.some((m) => this.ctx.isPointInPath(m, x, y));
        if (enMar && this.ctx.isPointInPath(this.plataforma, x, y)) this.lugares.push([x, y, azar()]);
      }
    }

    /* estado: {BT_t, toneladas_t, toneladasMax_t, t (segundos, para animar)} */
    dibujar(estado) {
      if (!estado) return;
      this.ultimo = estado;
      const c = this.ctx;
      const css = getComputedStyle(document.documentElement);
      const col = (v) => css.getPropertyValue(v).trim();
      c.clearRect(0, 0, this.w, this.h);
      c.fillStyle = col("--mar");
      c.fillRect(0, 0, this.w, this.h);
      // plataforma
      c.fillStyle = col("--plataforma");
      c.fill(this.plataforma);
      c.setLineDash([4, 4]);
      c.strokeStyle = col("--linea-suave");
      c.lineWidth = 1;
      c.stroke(this.bordePlataforma);
      c.setLineDash([]);
      // tierra
      c.fillStyle = col("--tierra");
      c.fill(this.tierra);
      this.malvinas.forEach((m) => c.fill(m));
      c.fill(this.estados);
      // paralelo 41° S
      const [, y41] = this.xy([-41, 0]);
      c.strokeStyle = col("--naranja");
      c.lineWidth = 1.5;
      c.setLineDash([8, 5]);
      c.beginPath(); c.moveTo(0, y41); c.lineTo(this.w, y41); c.stroke();
      c.setLineDash([]);
      c.font = "600 12px 'Space Grotesk', system-ui, sans-serif";
      c.fillStyle = col("--naranja");
      c.textAlign = "right";
      c.fillText("41° S · límite del stock sur", this.w - 10, y41 - 6);
      c.textAlign = "left";
      c.font = "600 12px 'Space Grotesk', system-ui, sans-serif";
      const rot = (txt, lat, lon, color) => { const [x, y] = this.xy([lat, lon]); c.fillStyle = color; c.fillText(txt, x, y); };
      rot("ARGENTINA", -44.5, -71.5, col("--tinta-mapa"));
      c.font = "500 11px Inter, system-ui, sans-serif";
      rot("Islas Malvinas", -53.0, -60.6, col("--claro"));
      rot("Borde de la plataforma (aprox.)", -38.6, -58.4, "#9DBDC2");
      rot("Mar Argentino", -40.0, -55.3, "#9DBDC2");
      // peces: cantidad proporcional a la biomasa total del mes (1 pez cada 40.000 t)
      const nPeces = Math.min(this.lugares.length, Math.round(estado.BT_t / 40000));
      for (let i = 0; i < nPeces; i++) {
        const [x, y, fase] = this.lugares[i];
        const dx = Math.sin(estado.t * 0.8 + fase * 6.28) * 4;
        this.pez(x + dx, y + Math.cos(estado.t + fase * 6.28) * 1.5, 9, Math.cos(estado.t * 0.8 + fase * 6.28) >= 0);
      }
      // barcos: 1 barco cada 4.000 t del mes; tamaño según las toneladas del mes respecto del máximo
      const t = estado.toneladas_t;
      const nBarcos = Math.min(24, Math.round(t / 4000));
      const tam = 12 + 14 * Math.sqrt(t / Math.max(1, estado.toneladasMax_t));
      for (let i = 0; i < nBarcos; i++) {
        const [x, y, fase] = this.lugares[this.lugares.length - 1 - i * 7 % this.lugares.length];
        this.barco(x, y + Math.sin(estado.t * 1.6 + fase * 6.28) * 1.5, tam);
      }
    }

    pez(x, y, tam, derecha) {
      const c = this.ctx;
      if (listo(sprites.pez)) {
        c.save(); c.translate(x, y); if (!derecha) c.scale(-1, 1);
        c.drawImage(sprites.pez, -tam, -tam / 2, tam * 2, tam); c.restore();
        return;
      }
      c.save();
      c.translate(x, y);
      if (!derecha) c.scale(-1, 1);
      c.fillStyle = "#C9D6D3";
      c.beginPath();
      c.ellipse(0, 0, tam, tam * 0.38, 0, 0, Math.PI * 2);
      c.fill();
      c.beginPath();
      c.moveTo(-tam * 0.85, 0); c.lineTo(-tam * 1.5, -tam * 0.45); c.lineTo(-tam * 1.5, tam * 0.45);
      c.closePath(); c.fill();
      c.fillStyle = "#12303F";
      c.beginPath(); c.arc(tam * 0.55, -tam * 0.08, tam * 0.1, 0, Math.PI * 2); c.fill();
      c.restore();
    }

    barco(x, y, tam) {
      const c = this.ctx;
      if (listo(sprites.barco)) { c.drawImage(sprites.barco, x - tam, y - tam, tam * 2, tam * 1.4); return; }
      c.save();
      c.translate(x, y);
      c.fillStyle = "#B8561F";
      c.beginPath();
      c.moveTo(-tam, 0); c.lineTo(tam, 0); c.lineTo(tam * 0.7, tam * 0.45); c.lineTo(-tam * 0.75, tam * 0.45);
      c.closePath(); c.fill();
      c.fillStyle = "#F5F2EA";
      c.fillRect(-tam * 0.3, -tam * 0.5, tam * 0.65, tam * 0.5);
      c.strokeStyle = "#F5F2EA"; c.lineWidth = 1.5;
      c.beginPath(); c.moveTo(-tam * 0.7, 0); c.lineTo(-tam * 0.7, -tam * 0.9); c.lineTo(tam * 0.1, -tam * 0.5); c.stroke();
      c.restore();
    }
  }

  window.MapaMerluza = Mapa;
})();
