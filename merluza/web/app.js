/* Página de merluza: lee los resultados precalculados (datos_web.json, o datos_web.js si se abre con
 * doble clic), dibuja mapa, reloj, abanico de biomasa, tarjetas y margen contra riesgo.
 * El margen se calcula acá, con las toneladas y el esfuerzo por mes que trae el JSON:
 *   ingreso(cal) = sum_mes toneladas(cal, mes) x precio x 1000 [x índice estacional del mes]
 *   costo por unidad de esfuerzo = peso_costo x ingreso(parejo) / esfuerzo(parejo)   (SUPUESTO)
 *   margen(cal)  = ingreso(cal) - costo por unidad x esfuerzo(cal)
 * Todo por año, promedio de las repeticiones y de los años 2026-2035.
 */
(function () {
  "use strict";

  const API = "http://localhost:8001";
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const MESES_LARGO = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
                       "Septiembre", "Octubre", "Noviembre", "Diciembre"];
  const $ = (id) => document.getElementById(id);
  // rótulos legibles de las claves internas del JSON (nunca se muestran las claves)
  const ROT_CUPO = { base: "cupo base", mas20: "cupo +20 %" };
  const ROT_FORMA = { todas: "todas las edades", desovantes: "solo desovantes" };
  const ROT_OTRAS = { 0: "otras remociones en cero", 0.5: "otras remociones a la mitad", 1: "otras remociones base", 2: "otras remociones al doble" };
  const rotCupo = (k) => ROT_CUPO[k] || "cupo " + k;
  const fmt = (x, d = 0) => x.toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (x, d = 1) => fmt(100 * x, d) + "%";

  let D = null;                // datos
  let override = null;         // resultado recalculado por la API
  const S = { idx: 0, jugando: false, temporizador: null };
  let mapa = null;

  // ------------------------------------------------------------------ carga
  async function cargarDatos() {
    try {
      const r = await fetch("datos_web.json", { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      $("estadoDatos").textContent = "Datos: datos_web.json";
      return await r.json();
    } catch (e) {
      if (window.DATOS_MERLUZA) {
        $("estadoDatos").textContent = "Datos: datos_web.js (página abierta como archivo)";
        return window.DATOS_MERLUZA;
      }
      throw new Error("No se encontraron datos_web.json ni datos_web.js. Corré exportar_web.py.");
    }
  }

  // ------------------------------------------------------------------ selección
  const sel = () => ({
    cal: $("selCalendario").value, cupo: $("selCupo").value, otras: $("selOtras").value,
    mult: Number($("selMult").value), forma: $("selForma").value,
  });
  const clave = (cal, s) => `${cal}|${s.cupo}|${s.otras}|${s.forma}|${s.mult.toFixed(1)}`;
  const calendarios = () => Object.keys(D.calendarios);

  function resultado(cal) {
    if (override) return override.resultados[cal];
    return D.resultados[clave(cal, sel())];
  }

  function indiceEstacional() {
    const p = D.margen.precio_exportacion_2025_usd_t;
    const prom = D.margen.precio_exportacion_2025_promedio;
    return p.map((v) => (v == null ? 1 : v / prom));
  }

  function margenes() {
    const precio = Number($("rngPrecio").value) * 1000;          // $/t
    const peso = Number($("rngCosto").value) / 100;
    const idx = $("chkEstacional").checked ? indiceEstacional() : new Array(12).fill(1);
    const ingreso = (r) => r.toneladas_arg_mes_t.reduce((s, t, m) => s + t * precio * idx[m], 0);
    const esfuerzo = (r) => r.esfuerzo_mes.reduce((s, e) => s + e, 0);
    const par = resultado("parejo");
    const costoUnidad = peso * ingreso(par) / esfuerzo(par);
    const out = {};
    for (const c of calendarios()) {
      const r = resultado(c);
      const I = ingreso(r);
      const C = costoUnidad * esfuerzo(r);
      out[c] = { ingreso: I, costo: C, margen: I - C, toneladas: r.toneladas_arg_mes_t.reduce((a, b) => a + b, 0) };
    }
    return out;
  }

  // ------------------------------------------------------------------ tarjetas
  function dibujarTarjetas() {
    const s = sel();
    const r = resultado(s.cal);
    const z = 1.96;
    $("cifraRiesgo").textContent = pct(r.prob_bajo_umbral);
    $("notaRiesgo").textContent = `Probabilidad de que la biomasa reproductiva quede bajo 600.000 t algún 1 de enero ` +
      `(± ${fmt(100 * z * r.ee_binomial, 1)} pp, ${override ? override.repeticiones : D.meta.repeticiones} repeticiones)`;
    const mg = margenes()[s.cal];
    $("cifraMargen").textContent = "$ " + fmt(mg.margen / 1e9, 1);
    $("unidadMargen").textContent = "miles de millones de pesos por año";
    $("notaMargen").textContent = `Ingreso $ ${fmt(mg.ingreso / 1e9, 1)} menos costo de esfuerzo ` +
      `$ ${fmt(mg.costo / 1e9, 1)} miles de millones de pesos por año (${fmt(mg.toneladas / 1000, 0)} mil t desembarcadas). ` +
      `Sin tripulación. Supuesto.`;
    $("cifraColapsos").textContent = fmt(r.colapsos);
    const n = override ? override.repeticiones : D.meta.repeticiones;
    $("notaColapsos").textContent = r.colapsos
      ? `de ${fmt(n)} repeticiones en las que algún mes no se pudo pescar el total (no es quedar bajo 600.000 t); ` +
        `mediana del año: ${Math.round(r.colapso_anio_mediana)}`
      : `de ${fmt(n)} repeticiones en las que algún mes no se pudo pescar el total (no es quedar bajo 600.000 t)`;
  }

  // ------------------------------------------------------------------ SVG
  const NS = "http://www.w3.org/2000/svg";
  function el(nombre, attrs, padre) {
    const e = document.createElementNS(NS, nombre);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    if (padre) padre.appendChild(e);
    return e;
  }
  function texto(padre, x, y, t, attrs) { const e = el("text", { x, y, ...attrs }, padre); e.textContent = t; return e; }
  function ticks(min, max, n) {
    const paso0 = (max - min) / n;
    const mag = Math.pow(10, Math.floor(Math.log10(paso0)));
    const paso = [1, 2, 5, 10].map((k) => k * mag).find((p) => p >= paso0);
    const out = [];
    for (let v = Math.ceil(min / paso) * paso; v <= max + 1e-9; v += paso) out.push(v);
    return out;
  }

  function dibujarAbanico() {
    const svg = $("abanico");
    svg.innerHTML = "";
    const W = svg.clientWidth || 600, H = svg.clientHeight || 280;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const m = { l: 56, r: 16, t: 12, b: 58 };
    // leyenda: cada elemento se ubica según el ancho real de su texto; si no entra, pasa al renglón de abajo
    const ley = el("g", {}, svg);
    const items = [
      (g) => el("rect", { x: 0, y: -9, width: 16, height: 11, rx: 2, fill: "var(--banda-ext)" }, g),
      (g) => el("rect", { x: 0, y: -9, width: 16, height: 11, rx: 2, fill: "var(--banda-int)" }, g),
      (g) => el("line", { x1: 0, x2: 18, y1: -4, y2: -4, stroke: "#F5F2EA", "stroke-width": 2.5 }, g),
      (g) => el("line", { x1: 0, x2: 18, y1: -4, y2: -4, stroke: "#E8935F", "stroke-width": 1.5, "stroke-dasharray": "4 3" }, g),
    ];
    const textos = ["80% de las repeticiones (p10-p90)", "50% (p25-p75)", "Mediana", "Trayectoria de ejemplo (caso base)"];
    let lx = 0, renglon = 0;
    textos.forEach((t, i) => {
      const g = el("g", {}, ley);
      items[i](g);
      const tx = texto(g, 24, 1, t);
      const ancho = 24 + tx.getComputedTextLength();
      if (lx > 0 && m.l + lx + ancho > W - m.r) { lx = 0; renglon++; }
      g.setAttribute("transform", `translate(${lx},${renglon * 16})`);
      lx += ancho + 20;
    });
    m.b += renglon * 16;                       // más renglones de leyenda: más margen abajo, para no pisar los años
    ley.setAttribute("transform", `translate(${m.l},${H - 14 - renglon * 16})`);
    const r = resultado($("selCalendario").value);
    const anios = override ? override.anios_enero : D.meta.anios_enero;
    const P = r.BR_percentiles_t;
    const tray = trayectoria();
    const trEnero = tray.BR_mes_t.filter((_, i) => i % 12 === 0);   // BR del modelo: al 1 de enero
    const ymax = Math.max(1.2e6, ...P.p90, ...trEnero) * 1.05;
    const x = (a) => m.l + (a - anios[0]) / (anios.at(-1) - anios[0]) * (W - m.l - m.r);
    const y = (v) => H - m.b - v / ymax * (H - m.t - m.b);
    for (const v of ticks(0, ymax, 5)) {
      el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "grilla" }, svg);
      texto(svg, m.l - 6, y(v) + 4, fmt(v / 1000), { "text-anchor": "end" });
    }
    texto(svg, 12, m.t + (H - m.t - m.b) / 2, "miles de t", { class: "titulo-eje", transform: `rotate(-90 12 ${m.t + (H - m.t - m.b) / 2})`, "text-anchor": "middle" });
    const pasoAnios = [2, 4, 6].find((k) => Math.ceil(anios.length / k) * 44 <= W - m.l - m.r) || 6;
    for (const a of anios.filter((a) => (a - anios[0]) % pasoAnios === 0)) texto(svg, x(a), H - m.b + 16, a, { "text-anchor": "middle" });
    el("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, class: "eje" }, svg);
    // hasta dónde llegó el reloj: año fraccionario (las bandas son al 1 de enero)
    const tAhora = anios[0] + S.idx / 12;
    const corte = (serie) => {
      const pts = [];
      for (let i = 0; i < anios.length; i++) {
        if (anios[i] <= tAhora) pts.push([anios[i], serie[i]]);
        else if (i > 0 && anios[i - 1] < tAhora) {
          const f = (tAhora - anios[i - 1]) / (anios[i] - anios[i - 1]);
          pts.push([tAhora, serie[i - 1] + f * (serie[i] - serie[i - 1])]);
        }
      }
      return pts;
    };
    const banda = (inf, sup, cls) => {
      const a = corte(inf), b = corte(sup);
      if (a.length < 2) return;
      const d = a.map(([t, v], i) => `${i ? "L" : "M"}${x(t)},${y(v)}`).join("") +
        b.slice().reverse().map(([t, v]) => `L${x(t)},${y(v)}`).join("") + "Z";
      el("path", { d, fill: `var(${cls})` }, svg);
    };
    banda(P.p10, P.p90, "--banda-ext");
    banda(P.p25, P.p75, "--banda-int");
    const med = corte(P.p50);
    if (med.length > 1) el("path", { d: med.map(([t, v], i) => `${i ? "L" : "M"}${x(t)},${y(v)}`).join(""), fill: "none", stroke: "#F5F2EA", "stroke-width": 2.5 }, svg);
    // trayectoria de ejemplo, en los 1 de enero ya alcanzados por el reloj
    const nE = Math.floor(S.idx / 12) + 1;
    const ptsT = trEnero.slice(0, nE);
    if (ptsT.length > 1) el("path", { d: ptsT.map((v, i) => `${i ? "L" : "M"}${x(anios[0] + i)},${y(v)}`).join(""), fill: "none", stroke: "#E8935F", "stroke-width": 1.5, "stroke-dasharray": "4 3" }, svg);
    ptsT.forEach((v, i) => el("circle", { cx: x(anios[0] + i), cy: y(v), r: 2.6, fill: "#E8935F" }, svg));
    // umbral
    const u = D.meta.umbral_BR_t;
    el("line", { x1: m.l, x2: W - m.r, y1: y(u), y2: y(u), class: "umbral" }, svg);
    texto(svg, m.l + 6, y(u) + 16, "Umbral 600.000 t", { class: "etiqueta-umbral" });
    // reloj
    el("line", { x1: x(tAhora), x2: x(tAhora), y1: m.t, y2: H - m.b, stroke: "#F5F2EA", "stroke-width": 1, "stroke-opacity": 0.35 }, svg);
    // tooltip
    const capa = el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
    capa.addEventListener("mousemove", (ev) => {
      const bb = svg.getBoundingClientRect();
      const a = Math.round(anios[0] + (ev.clientX - bb.left - m.l) / (W - m.l - m.r) * (anios.at(-1) - anios[0]));
      const i = anios.indexOf(a);
      if (i < 0) return;
      mostrarTooltip(ev, `<b>1 de enero de ${a}</b><br>p10 ${fmt(P.p10[i] / 1000)} · p25 ${fmt(P.p25[i] / 1000)} · ` +
        `mediana ${fmt(P.p50[i] / 1000)}<br>p75 ${fmt(P.p75[i] / 1000)} · p90 ${fmt(P.p90[i] / 1000)} mil t<br>` +
        `P(bajo umbral) ${pct(r.prob_por_anio[i])}`);
    });
    capa.addEventListener("mouseleave", ocultarTooltip);
  }

  function dibujarDispersion() {
    const svg = $("dispersion");
    svg.innerHTML = "";
    const W = svg.clientWidth || 600, H = svg.clientHeight || 280;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const m = { l: 64, r: 20, t: 14, b: 40 };
    const mg = margenes();
    const elegido = $("selCalendario").value;
    const pts = calendarios().map((c) => ({ c, p: resultado(c).prob_bajo_umbral, ee: resultado(c).ee_binomial, mg: mg[c].margen / 1e9 }));
    let pmin = Math.min(...pts.map((d) => d.p - 1.96 * d.ee)), pmax = Math.max(...pts.map((d) => d.p + 1.96 * d.ee));
    const pad = Math.max(0.02, (pmax - pmin) * 0.25);
    pmin = Math.max(0, pmin - pad); pmax = Math.min(1, pmax + pad);
    let ymin = Math.min(...pts.map((d) => d.mg)), ymax = Math.max(...pts.map((d) => d.mg));
    const ypad = Math.max(1, (ymax - ymin) * 0.3);
    ymin -= ypad; ymax += ypad;
    $("notaEjeCortado").hidden = !(ymin > 0);       // el eje no arranca en 0: se avisa en la página
    const x = (v) => m.l + (v - pmin) / (pmax - pmin) * (W - m.l - m.r);
    const y = (v) => H - m.b - (v - ymin) / (ymax - ymin) * (H - m.t - m.b);
    for (const v of ticks(ymin, ymax, 4)) {
      el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "grilla" }, svg);
      texto(svg, m.l - 6, y(v) + 4, fmt(v, 0), { "text-anchor": "end" });
    }
    for (const v of ticks(pmin * 100, pmax * 100, 5)) texto(svg, x(v / 100), H - m.b + 16, fmt(v, 0) + "%", { "text-anchor": "middle" });
    el("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, class: "eje" }, svg);
    if (ymin > 0) {   // marca de corte del eje del margen (zigzag sobre el eje y)
      const yb = H - m.b - 10;
      el("path", { d: `M${m.l - 6},${yb + 4}L${m.l - 2},${yb - 2}L${m.l + 2},${yb + 4}L${m.l + 6},${yb - 2}`,
                   fill: "none", stroke: "#E8935F", "stroke-width": 2 }, svg);
    }
    texto(svg, (m.l + W - m.r) / 2, H - 4, "Probabilidad de caer bajo 600.000 t (2026-2035)", { "text-anchor": "middle", class: "titulo-eje" });
    texto(svg, 14, (m.t + H - m.b) / 2, "margen, miles de millones de $/año", { class: "titulo-eje", "text-anchor": "middle", transform: `rotate(-90 14 ${(m.t + H - m.b) / 2})` });
    for (const d of pts) {
      const color = d.c === elegido ? "#E8935F" : "#5FA8A3";
      el("line", { x1: x(Math.max(0, d.p - 1.96 * d.ee)), x2: x(Math.min(1, d.p + 1.96 * d.ee)), y1: y(d.mg), y2: y(d.mg), stroke: color, "stroke-width": 1.5, "stroke-opacity": 0.6 }, svg);
      const c = el("circle", { cx: x(d.p), cy: y(d.mg), r: d.c === elegido ? 8 : 6, fill: color, stroke: "#1A3E4F", "stroke-width": 2 }, svg);
      texto(svg, x(d.p) + 11, y(d.mg) - 8, D.calendarios[d.c].etiqueta, { style: `fill:${d.c === elegido ? "#F5F2EA" : "#C9D9DB"}`, "font-weight": d.c === elegido ? 600 : 400 });
      const hit = el("circle", { cx: x(d.p), cy: y(d.mg), r: 16, fill: "transparent" }, svg);
      hit.addEventListener("mousemove", (ev) => mostrarTooltip(ev, `<b>${D.calendarios[d.c].etiqueta}</b><br>` +
        `Riesgo ${pct(d.p)} (± ${fmt(196 * d.ee, 1)} pp)<br>Margen $ ${fmt(d.mg, 1)} miles de millones por año`));
      hit.addEventListener("mouseleave", ocultarTooltip);
      hit.addEventListener("click", () => { $("selCalendario").value = d.c; actualizar(); });
      c.style.pointerEvents = "none";
    }
  }

  function mostrarTooltip(ev, html) {
    const t = $("tooltip");
    t.innerHTML = html;
    t.hidden = false;
    t.style.left = Math.min(window.innerWidth - 260, ev.clientX + 14) + "px";
    t.style.top = ev.clientY + 14 + "px";
  }
  function ocultarTooltip() { $("tooltip").hidden = true; }

  // ------------------------------------------------------------------ mapa y reloj
  function trayectoria() {
    return D.trayectorias[$("selCalendario").value][Number($("selTrayectoria").value)];
  }

  function dibujarBarrasMes() {
    const cont = $("barrasMes");
    const s = sel();
    const ton = D.calendarios[s.cal].toneladas_mes_t[s.cupo];
    const max = Math.max(...Object.values(D.calendarios).flatMap((c) => c.toneladas_mes_t[s.cupo]));
    const mes = S.idx % 12;
    $("calBarras").textContent = `· ${D.calendarios[s.cal].etiqueta}, ${rotCupo(s.cupo)}`;
    cont.innerHTML = ton.map((t, i) => `<div class="barra${i === mes ? " actual" : ""}" style="height:${(t / max) * 100}%"
      title="${MESES[i]}: ${fmt(t)} t del cupo"><span class="mes">${MESES[i]}</span></div>`).join("");
  }

  function estadoMapa(tiempo) {
    const tr = trayectoria();
    const i = Math.min(S.idx, tr.meses.length - 1);
    const maxT = Math.max(...calendarios().flatMap((c) => D.trayectorias[c].flatMap((t) => t.toneladas_arg_t)));
    return { BT_t: tr.BT_mes_t[i], toneladas_t: tr.toneladas_arg_t[i], toneladasMax_t: maxT, t: tiempo };
  }

  function actualizarFecha() {
    const anio = D.meta.anios_enero[0] + Math.floor(S.idx / 12);
    $("fecha").textContent = `${MESES_LARGO[S.idx % 12]} ${anio}`;
    $("rngTiempo").value = S.idx;
    const tr = trayectoria();
    const i = Math.min(S.idx, tr.meses.length - 1);
    const esc = D.escenario_trayectorias;
    const M = window.MapaMerluza;
    $("cifraPeces").textContent = fmt(Math.round(tr.BT_mes_t[i] / M.T_POR_PEZ));
    $("rotuloPeces").textContent = `merluzas · ${fmt(tr.BT_mes_t[i] / 1000)} mil t de biomasa total`;
    $("cifraBarcos").textContent = fmt(Math.min(M.MAX_BARCOS, Math.round(tr.toneladas_arg_t[i] / M.T_POR_BARCO)));
    $("rotuloBarcos").textContent = `barcos · ${fmt(tr.toneladas_arg_t[i])} t pescadas en el mes`;
    const agr = esc.multiplicador === 1 ? "sin agrupamiento" : `agrupamiento x${fmt(esc.multiplicador, 1)}, todas las edades`;
    $("leyendaMapa").textContent = `Mapa y trayectoria de ejemplo: siempre del caso base ` +
      `(${D.calendarios[$("selCalendario").value].etiqueta}, ${rotCupo(esc.cupo)}, ` +
      `${ROT_OTRAS[esc.otras] || "otras remociones x" + fmt(esc.otras, 1)}, ${agr})` +
      (anio < D.meta.horizonte[0] ? "; 2024-2025 con cupo real." : ".");
  }

  function pasoReloj() {
    S.idx = (S.idx + 1) % 144;
    alMoverReloj();
  }
  function alMoverReloj() {
    actualizarFecha();
    dibujarBarrasMes();
    dibujarAbanico();
  }
  function play() {
    S.jugando = !S.jugando;
    $("btnPlay").textContent = S.jugando ? "❚❚" : "▶";
    $("btnPlay").setAttribute("aria-label", S.jugando ? "Pausa" : "Reproducir");
    clearInterval(S.temporizador);
    if (S.jugando) S.temporizador = setInterval(pasoReloj, Number($("selVelocidad").value));
  }
  function animar(ts) {
    if (mapa) mapa.dibujar(estadoMapa(ts / 1000));
    requestAnimationFrame(animar);
  }

  // ------------------------------------------------------------------ API
  async function conTiempo(url, opciones, ms) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), ms);
    try { return await fetch(url, { ...opciones, signal: ctl.signal }); } finally { clearTimeout(t); }
  }
  let apiViva = false;
  async function probarApi() {
    try {
      const r = await conTiempo(`${API}/salud`, {}, 1500);
      const j = await r.json();
      apiViva = !!j.ok;
      $("avisoApi").textContent = `API encendida: recalcula los cuatro calendarios con ${j.repeticiones_por_defecto} repeticiones (misma semilla).`;
    } catch (e) {
      apiViva = false;
      $("avisoApi").textContent = "API apagada: para recalcular con otros valores abrí iniciar_api_merluza.bat. " +
        "Mientras tanto la página usa los resultados precalculados.";
    }
    $("btnRecalcular").disabled = !apiViva;
  }
  async function recalcular() {
    const cuerpo = {
      cupo_miles_t: Number($("numCupo").value), otras_t: Number($("numOtras").value) * 1000,
      multiplicador: Number($("numMult").value), forma: $("selForma").value,
    };
    $("btnRecalcular").disabled = true;
    $("avisoApi").textContent = "Calculando…";
    $("avisoApi").classList.add("calculando");
    try {
      const r = await conTiempo(`${API}/recalcular`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) }, 120000);
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      const j = await r.json();
      override = { resultados: j.resultados, repeticiones: j.repeticiones, anios_enero: j.anios_enero };
      $("btnVolver").hidden = false;
      $("avisoApi").textContent = `Recalculado en ${fmt(j.segundos, 1)} s: cupo ${fmt(cuerpo.cupo_miles_t)} mil t, ` +
        `otras remociones ${fmt(cuerpo.otras_t / 1000)} mil t, agrupamiento x${fmt(cuerpo.multiplicador, 1)} (${ROT_FORMA[cuerpo.forma] || cuerpo.forma}), ` +
        `${j.repeticiones} repeticiones. El mapa sigue mostrando el caso base.`;
    } catch (e) {
      $("avisoApi").textContent = `No se pudo recalcular (${e.message}). La página sigue con los precalculados.`;
    }
    $("avisoApi").classList.remove("calculando");
    $("btnRecalcular").disabled = !apiViva;
    actualizar();
  }

  // ------------------------------------------------------------------ pastillas
  /* Cada grupo .pastillas[data-select] muestra las opciones de su <select> oculto como botones. */
  function armarPastillas() {
    document.querySelectorAll(".pastillas").forEach((cont) => {
      const select = $(cont.dataset.select);
      cont.innerHTML = "";
      for (const op of select.options) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "pastilla"; b.textContent = op.textContent; b.dataset.valor = op.value;
        b.addEventListener("click", () => { select.value = op.value; select.dispatchEvent(new Event("change")); });
        cont.appendChild(b);
      }
    });
    refrescarPastillas();
  }
  function refrescarPastillas() {
    document.querySelectorAll(".pastillas").forEach((cont) => {
      const v = $(cont.dataset.select).value;
      cont.querySelectorAll(".pastilla").forEach((b) => {
        b.classList.toggle("activa", b.dataset.valor === v);
        b.setAttribute("aria-pressed", b.dataset.valor === v);
      });
    });
  }

  // ------------------------------------------------------------------ armado
  function opciones(id, pares, valor) {
    $(id).innerHTML = pares.map(([v, t]) => `<option value="${v}">${t}</option>`).join("");
    if (valor !== undefined) $(id).value = valor;
  }
  function rellenarRecalculo() {
    const s = sel();
    $("numCupo").value = D.cupos_t[s.cupo] / 1000;
    $("numOtras").value = Math.round(D.otras_remociones_t[s.otras] / 1000);
    $("numMult").value = s.mult;
  }
  function actualizar() {
    $("outPrecio").textContent = `${fmt(Number($("rngPrecio").value))} $/kg`;
    $("outCosto").textContent = `${$("rngCosto").value}% del ingreso del parejo`;
    refrescarPastillas();
    dibujarTarjetas();
    dibujarAbanico();
    dibujarDispersion();
    dibujarBarrasMes();
    actualizarFecha();
  }

  async function iniciar() {
    try { D = await cargarDatos(); } catch (e) { $("estadoDatos").textContent = e.message; return; }
    opciones("selCalendario", calendarios().map((c) => [c, D.calendarios[c].etiqueta]), "historico");
    opciones("selCupo", Object.entries(D.cupos_t).map(([k, v]) => [k, `${fmt(v)} t`]), "base");
    opciones("selOtras", Object.entries(D.otras_remociones_t).map(([k, v]) => [k, v ? `${k[0].toUpperCase() + k.slice(1)} · ${fmt(v / 1000)} mil t` : "Cero"]), "base");
    opciones("selMult", D.agrupamiento.multiplicadores.map((v) => [v, v === 1 ? "Sin (x1,0)" : `x${fmt(v, 1)}`]), "1");
    opciones("selForma", [["todas", "Todas las edades"], ["desovantes", "Solo desovantes"]], "todas");
    opciones("selTrayectoria", D.trayectorias.parejo.map((t, i) => [i, `${["baja", "media", "alta"][i] || i} (p${t.percentil_BR_2035_parejo} de BR 2035)`]), "1");
    $("listaSupuestos").innerHTML = D.meta.supuestos.map((s) => `<li>${s}</li>`).join("");
    $("fuentes").textContent = `Fuentes: ${D.meta.fuentes} Generado ${D.meta.generado.replace("T", " ")} con ` +
      `${fmt(D.meta.repeticiones)} repeticiones, semilla ${D.meta.semilla}.`;
    ["selCalendario", "selCupo", "selOtras", "selMult", "selForma"].forEach((id) =>
      $(id).addEventListener("change", () => { override = null; $("btnVolver").hidden = true; rellenarRecalculo(); actualizar(); }));
    ["rngPrecio", "rngCosto", "chkEstacional", "selTrayectoria"].forEach((id) => $(id).addEventListener("input", actualizar));
    $("rngTiempo").addEventListener("input", (e) => { S.idx = Number(e.target.value); alMoverReloj(); });
    $("btnPlay").addEventListener("click", play);
    $("selVelocidad").addEventListener("change", () => { if (S.jugando) { play(); play(); } });
    $("btnRecalcular").addEventListener("click", recalcular);
    $("btnVolver").addEventListener("click", () => { override = null; $("btnVolver").hidden = true; actualizar(); });
    window.addEventListener("resize", actualizar);
    // arranque: si la URL trae ?t=NN se posiciona el reloj (útil para capturas)
    const t = Number(new URLSearchParams(location.search).get("t"));
    if (t >= 0 && t < 144) S.idx = t;
    rellenarRecalculo();
    armarPastillas();
    mapa = new window.MapaMerluza($("mapa"));
    actualizar();
    requestAnimationFrame(animar);
    probarApi();
    setInterval(() => { if (!apiViva) probarApi(); }, 10000);
  }

  iniciar();
})();
