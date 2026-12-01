// Gráficos hechos a mano con <canvas>, sin librerías.
//
//   dibujarLinea(contenedor, series, opciones)
//   dibujarBarras(contenedor, etiquetas, valores, opciones)
//   mostrarMensajeGrafico(contenedor, texto)
//
// Cada función vacía el <div> contenedor y crea adentro su propio <canvas>.
// Los gráficos se redibujan solos si cambia el tamaño de la ventana, y muestran
// un tooltip al pasar el mouse.

const TINTA = "#1d2a36";        // texto principal
const TINTA_SUAVE = "#5b6b7a";  // ejes y etiquetas
const GRILLA = "#e6ebf0";       // líneas de fondo
const ALTO_GRAFICO = 220;
const FUENTE = 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif';
const MARGEN = { arriba: 16, derecha: 16, abajo: 28, izquierda: 44 };

// Contenedores con gráfico dibujado, para redibujarlos al cambiar el tamaño.
const graficosActivos = new Set();

let timerResize = null;
window.addEventListener("resize", () => {
  clearTimeout(timerResize);
  timerResize = setTimeout(() => graficosActivos.forEach((c) => c._redibujar && c._redibujar()), 150);
});

const formatoPorcentaje = (v) => `${Math.round(v * 100)} %`;

// ---------- Piezas comunes ----------

// Vacía el contenedor y crea un canvas nítido (respeta la densidad de píxeles).
function prepararCanvas(contenedor) {
  contenedor.innerHTML = "";
  contenedor.classList.add("con-grafico");
  const ancho = Math.max(contenedor.clientWidth, 200);
  const dpr = window.devicePixelRatio || 1;
  const canvas = document.createElement("canvas");
  canvas.width = ancho * dpr;
  canvas.height = ALTO_GRAFICO * dpr;
  canvas.style.width = `${ancho}px`;
  canvas.style.height = `${ALTO_GRAFICO}px`;
  contenedor.appendChild(canvas);
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  return { canvas, ctx, ancho, alto: ALTO_GRAFICO };
}

function crearTooltip(contenedor) {
  const tip = document.createElement("div");
  tip.className = "tooltip-grafico";
  tip.hidden = true;
  contenedor.appendChild(tip);
  return tip;
}

function ubicarTooltip(tip, contenedor, x, y) {
  tip.hidden = false;
  const maxX = contenedor.clientWidth - tip.offsetWidth - 4;
  tip.style.left = `${Math.max(4, Math.min(x + 12, maxX))}px`;
  tip.style.top = `${Math.max(4, y - tip.offsetHeight - 8)}px`;
}

function crearLeyenda(contenedor, series) {
  const leyenda = document.createElement("div");
  leyenda.className = "leyenda-grafico";
  for (const s of series) {
    const item = document.createElement("span");
    const muestra = document.createElement("i");
    muestra.style.background = s.color;
    item.append(muestra, s.nombre);
    leyenda.appendChild(item);
  }
  contenedor.prepend(leyenda);
}

// Eje Y con líneas de grilla horizontales.
function dibujarEjeY(ctx, area, yMax, formatoY) {
  ctx.font = `11px ${FUENTE}`;
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const v = (yMax * i) / 4;
    const y = area.abajo - (area.abajo - area.arriba) * (i / 4);
    ctx.strokeStyle = GRILLA;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(area.izquierda, Math.round(y) + 0.5);
    ctx.lineTo(area.derecha, Math.round(y) + 0.5);
    ctx.stroke();
    ctx.fillStyle = TINTA_SUAVE;
    ctx.fillText(formatoY(v), area.izquierda - 6, y);
  }
}

// Marcas "redondas" para el eje X (1, 2, 5, 10, 20, 50…).
function pasoRedondo(maximo, marcasDeseadas) {
  const bruto = maximo / marcasDeseadas;
  const potencia = 10 ** Math.floor(Math.log10(bruto || 1));
  for (const m of [1, 2, 5, 10]) if (bruto <= m * potencia) return m * potencia;
  return 10 * potencia;
}

// ---------- Gráfico de líneas ----------

/**
 * Una o más líneas sobre los mismos ejes. El eje X es el índice del valor
 * (paso de tiempo), de 0 a largo - 1.
 *
 * @param {HTMLElement} contenedor  div donde se dibuja
 * @param {{nombre: string, valores: number[], color: string}[]} series
 * @param {{yMax?: number, formatoY?: (v:number)=>string, etiquetaX?: string}} opciones
 */
function dibujarLinea(contenedor, series, opciones = {}) {
  const yMax = opciones.yMax ?? 1;
  const formatoY = opciones.formatoY ?? formatoPorcentaje;
  const etiquetaX = opciones.etiquetaX ?? "paso";
  const varias = series.length > 1;

  const render = (indiceHover = null) => {
    const { canvas, ctx, ancho, alto } = prepararCanvas(contenedor);
    if (varias) crearLeyenda(contenedor, series);
    const tip = crearTooltip(contenedor);

    const n = Math.max(...series.map((s) => s.valores.length));
    const xMax = Math.max(n - 1, 1);
    const area = {
      izquierda: MARGEN.izquierda,
      derecha: ancho - MARGEN.derecha - (varias ? 18 : 0), // lugar para el nombre al final de cada línea
      arriba: MARGEN.arriba,
      abajo: alto - MARGEN.abajo,
    };
    const x = (i) => area.izquierda + (area.derecha - area.izquierda) * (i / xMax);
    const y = (v) => area.abajo - (area.abajo - area.arriba) * (Math.min(Math.max(v, 0), yMax) / yMax);

    dibujarEjeY(ctx, area, yMax, formatoY);

    // Eje X
    ctx.fillStyle = TINTA_SUAVE;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    const paso = pasoRedondo(xMax, 6);
    for (let i = 0; i <= xMax; i += paso) ctx.fillText(String(i), x(i), area.abajo + 6);
    ctx.textAlign = "right";
    ctx.fillText(etiquetaX, area.derecha, area.abajo + 17);

    // Líneas
    ctx.lineWidth = 2;
    ctx.lineJoin = "round";
    for (const s of series) {
      ctx.strokeStyle = s.color;
      ctx.beginPath();
      s.valores.forEach((v, i) => (i === 0 ? ctx.moveTo(x(i), y(v)) : ctx.lineTo(x(i), y(v))));
      ctx.stroke();
    }

    // Nombre al final de cada línea (además de la leyenda), en color de texto.
    if (varias) {
      ctx.font = `600 11px ${FUENTE}`;
      ctx.fillStyle = TINTA;
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      const usados = [];
      for (const s of series) {
        let yy = y(s.valores[s.valores.length - 1]);
        // Si dos nombres quedan pegados, separar el segundo.
        while (usados.some((u) => Math.abs(u - yy) < 12)) yy += 12;
        usados.push(yy);
        ctx.fillText(s.nombre, x(s.valores.length - 1) + 5, yy);
      }
    }

    // Hover: línea vertical + puntos + tooltip con los valores de ese paso.
    if (indiceHover !== null) {
      const hx = x(indiceHover);
      ctx.strokeStyle = TINTA_SUAVE;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(Math.round(hx) + 0.5, area.arriba);
      ctx.lineTo(Math.round(hx) + 0.5, area.abajo);
      ctx.stroke();
      const filas = [];
      for (const s of series) {
        const v = s.valores[indiceHover];
        if (v === undefined) continue;
        ctx.fillStyle = s.color;
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(hx, y(v), 4, 0, 2 * Math.PI);
        ctx.fill();
        ctx.stroke();
        filas.push(`<span><i style="background:${s.color}"></i>${s.nombre}: <b>${formatoY(v)}</b></span>`);
      }
      tip.innerHTML = `<div class="tooltip-titulo">${etiquetaX} ${indiceHover}</div>${filas.join("")}`;
      ubicarTooltip(tip, contenedor, canvas.offsetLeft + hx, canvas.offsetTop + area.arriba + 20);
    }

    canvas.addEventListener("mousemove", (ev) => {
      const r = canvas.getBoundingClientRect();
      const px = ev.clientX - r.left;
      if (px < area.izquierda - 8 || px > area.derecha + 8) return;
      const i = Math.round(((px - area.izquierda) / (area.derecha - area.izquierda)) * xMax);
      const nuevo = Math.min(Math.max(i, 0), xMax);
      if (nuevo !== indiceHover) render(nuevo);
    });
    canvas.addEventListener("mouseleave", () => indiceHover !== null && render(null));
  };

  contenedor._redibujar = () => render(null);
  graficosActivos.add(contenedor);
  render(null);
}

// ---------- Gráfico de barras ----------

/**
 * Barras verticales con el valor escrito arriba de cada una.
 *
 * @param {HTMLElement} contenedor
 * @param {string[]} etiquetas  nombre de cada barra (eje X)
 * @param {number[]} valores
 * @param {{colores?: string[], yMax?: number, formato?: (v:number)=>string}} opciones
 */
function dibujarBarras(contenedor, etiquetas, valores, opciones = {}) {
  const formato = opciones.formato ?? formatoPorcentaje;
  const yMax = opciones.yMax ?? Math.max(1, ...valores);
  const colores = opciones.colores ?? etiquetas.map(() => "#2a78d6");

  const render = (indiceHover = null) => {
    const { canvas, ctx, ancho, alto } = prepararCanvas(contenedor);
    const tip = crearTooltip(contenedor);
    const area = {
      izquierda: MARGEN.izquierda,
      derecha: ancho - MARGEN.derecha,
      arriba: MARGEN.arriba + 8, // lugar para el valor arriba de la barra más alta
      abajo: alto - MARGEN.abajo,
    };
    dibujarEjeY(ctx, area, yMax, formato);

    const ranura = (area.derecha - area.izquierda) / valores.length;
    const anchoBarra = Math.min(56, ranura * 0.6);
    const barras = valores.map((v, i) => {
      const cx = area.izquierda + ranura * (i + 0.5);
      const h = (area.abajo - area.arriba) * (Math.min(Math.max(v, 0), yMax) / yMax);
      return { x0: cx - anchoBarra / 2, x1: cx + anchoBarra / 2, cx, top: area.abajo - h, h };
    });

    barras.forEach((b, i) => {
      // Barra con la punta redondeada (4 px) y apoyada en la base.
      ctx.globalAlpha = indiceHover === null || indiceHover === i ? 1 : 0.55;
      ctx.fillStyle = colores[i];
      ctx.beginPath();
      const r = Math.min(4, b.h, anchoBarra / 2);
      ctx.moveTo(b.x0, area.abajo);
      ctx.lineTo(b.x0, b.top + r);
      ctx.quadraticCurveTo(b.x0, b.top, b.x0 + r, b.top);
      ctx.lineTo(b.x1 - r, b.top);
      ctx.quadraticCurveTo(b.x1, b.top, b.x1, b.top + r);
      ctx.lineTo(b.x1, area.abajo);
      ctx.closePath();
      ctx.fill();
      ctx.globalAlpha = 1;

      // Valor arriba y etiqueta abajo, en color de texto.
      ctx.fillStyle = TINTA;
      ctx.font = `600 12px ${FUENTE}`;
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      ctx.fillText(formato(valores[i]), b.cx, b.top - 4);
      ctx.fillStyle = TINTA_SUAVE;
      ctx.font = `12px ${FUENTE}`;
      ctx.textBaseline = "top";
      ctx.fillText(etiquetas[i], b.cx, area.abajo + 6);
    });

    if (indiceHover !== null) {
      const b = barras[indiceHover];
      tip.innerHTML =
        `<span><i style="background:${colores[indiceHover]}"></i>${etiquetas[indiceHover]}: ` +
        `<b>${formato(valores[indiceHover])}</b></span>`;
      ubicarTooltip(tip, contenedor, canvas.offsetLeft + b.cx, canvas.offsetTop + Math.min(b.top, area.abajo - 20));
    }

    canvas.addEventListener("mousemove", (ev) => {
      const r = canvas.getBoundingClientRect();
      const px = ev.clientX - r.left;
      // Toda la ranura cuenta como zona de hover, no solo la barra.
      const i = Math.floor((px - area.izquierda) / ranura);
      const nuevo = i >= 0 && i < valores.length ? i : null;
      if (nuevo !== indiceHover) render(nuevo);
    });
    canvas.addEventListener("mouseleave", () => indiceHover !== null && render(null));
  };

  contenedor._redibujar = () => render(null);
  graficosActivos.add(contenedor);
  render(null);
}

// ---------- Mensajes ----------

// Reemplaza el gráfico por un texto centrado ("Calculando…", errores, etc.).
function mostrarMensajeGrafico(contenedor, texto) {
  graficosActivos.delete(contenedor);
  contenedor._redibujar = null;
  contenedor.classList.remove("con-grafico");
  contenedor.innerHTML = "";
  const p = document.createElement("p");
  p.className = "mensaje-grafico";
  p.textContent = texto;
  contenedor.appendChild(p);
}
