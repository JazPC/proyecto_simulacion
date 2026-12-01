// Lógica principal del frontend.
// - Chequea que la API responda.
// - Muestra el valor de cada slider.
// - Botones "Simular" y "Lance de pesca ahora": piden /simular, animan la grilla
//   y dibujan la curva de población. La animación tiene dos capas independientes:
//   el color de cada pelotita cambia en cada paso de simulación (setInterval) y
//   su posición se mueve de forma continua en cada frame (requestAnimationFrame).
// - Botón "Correr Monte Carlo y comparar": pide /comparar y dibuja los gráficos
//   de comparación entre los modelos A, B y C.
// Los gráficos se dibujan con las funciones de charts.js.
const API_URL = "http://localhost:8000";

const MS_POR_PASO = 150; // cada cuánto se avanza un paso de la simulación (colores)
const COLOR_AGRUPADO = "#0f8a6c";
const COLOR_DISPERSO = "#d9502e";
const COLOR_FONDO = "#dceefa";

// Movimiento de cada pelotita alrededor del centro de su celda: un resorte que
// la tira hacia su origen, una amortiguación y un temblor aleatorio.
// Todo se expresa en "lados de celda" para que se vea igual con cualquier n_grilla.
//   resorte: fuerza hacia el origen (1/s²) · temblor: intensidad del ruido.
const MOVIMIENTO = {
  agrupado: { resorte: 30, amortiguacion: 6, temblor: 1.9 }, // se queda cerca (~0.1 celda)
  disperso: { resorte: 4, amortiguacion: 3, temblor: 2.9 },  // se escapa (~0.6 celda)
};
const RADIO_MAX_ESCAPE = 1.5; // máxima distancia al origen, en lados de celda
const DT_MAX = 0.05; // s; evita saltos si el navegador pausó los frames

// Un color fijo por modelo, el mismo en todos los gráficos.
const COLORES_MODELO = { A: "#2a78d6", B: "#eb6834", C: "#1baf7a" };
const COLOR_POBLACION = "#2a78d6";

const CAMPOS_NUMERICOS = [
  "r0", "p0", "F", "estres_max", "w", "horizonte",
  "n_grilla", "p_inicial_disperso", "freq_lances",
];
const CAMPOS_ENTEROS = new Set(["horizonte", "n_grilla", "freq_lances"]);

const canvas = document.getElementById("grilla");
const ctx = canvas.getContext("2d");
const estadoCorrida = document.getElementById("estadoCorrida");
const badgeCorrida = document.getElementById("badgeCorrida");
const mensajeError = document.getElementById("mensajeError");
const btnComparar = document.getElementById("btnComparar");
const chartPoblacion = document.getElementById("chartPoblacion");
const chartColapso = document.getElementById("chartColapso");
const chartPoblacionFinal = document.getElementById("chartPoblacionFinal");
const chartCapturabilidad = document.getElementById("chartCapturabilidad");

// Estado de la animación en curso.
let timerAnimacion = null; // setInterval de los pasos de simulación (colores)
let rafMovimiento = null; // requestAnimationFrame del movimiento continuo
let ultimoTiempoFrame = null;
// Grilla del paso actual: decide el color y el tipo de movimiento de cada subgrupo.
let grillaActual = null;
// Posición/velocidad de cada subgrupo (en píxeles), indexado por i * n + j.
let cardumen = null;
// Cada clic incrementa este número; si llega la respuesta de un pedido viejo
// (porque el usuario volvió a tocar un botón), se descarta.
let idCorrida = 0;

// ---------- API ----------

async function chequearApi() {
  const estado = document.getElementById("estado-api");
  try {
    const resp = await fetch(`${API_URL}/health`);
    const datos = await resp.json();
    estado.textContent = datos.status === "ok" ? "API conectada ✔" : "API respondió algo raro";
  } catch (err) {
    estado.textContent = "No se pudo conectar con la API (¿está corriendo uvicorn?)";
  }
}

// Arma un mensaje legible a partir de un 422 de FastAPI/pydantic.
function describirErrorValidacion(datos) {
  if (!datos || !Array.isArray(datos.detail)) return "Parámetros inválidos.";
  return datos.detail
    .map((e) => `${e.loc[e.loc.length - 1]}: ${e.msg}`)
    .join("\n");
}

// POST a la API con manejo de errores común: conexión caída, 422 y otros.
async function postApi(ruta, body) {
  let resp;
  try {
    resp = await fetch(`${API_URL}${ruta}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (err) {
    throw new Error("No se pudo conectar con la API. ¿Está corriendo uvicorn en el puerto 8000?");
  }
  if (resp.status === 422) {
    const datos = await resp.json().catch(() => null);
    throw new Error(`La API rechazó los parámetros:\n${describirErrorValidacion(datos)}`);
  }
  if (!resp.ok) {
    throw new Error(`La API respondió con un error (${resp.status}).`);
  }
  return resp.json();
}

const pedirSimulacion = (parametros) => postApi("/simular", parametros);
const pedirComparacion = (parametros) => postApi("/comparar", parametros);

// ---------- Formulario ----------

function leerParametros() {
  const parametros = {};
  for (const campo of CAMPOS_NUMERICOS) {
    const valor = document.getElementById(campo).value;
    parametros[campo] = CAMPOS_ENTEROS.has(campo) ? parseInt(valor, 10) : parseFloat(valor);
  }
  parametros.modelo = document.getElementById("modelo").value;
  return parametros;
}

// Muestra al lado de cada slider el valor elegido, y lo actualiza al moverlo.
function conectarSliders() {
  document.querySelectorAll('input[type="range"]').forEach((slider) => {
    const salida = document.querySelector(`output[for="${slider.id}"]`);
    if (!salida) return;
    const mostrar = () => (salida.textContent = slider.value);
    slider.addEventListener("input", mostrar);
    mostrar();
  });
}

// ---------- Dibujo ----------

function limpiarCanvas() {
  ctx.fillStyle = COLOR_FONDO;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
}

// Crea el cardumen para una grilla n×n con todos los subgrupos quietos en el
// centro de su celda (su origen).
function prepararCardumen(n) {
  const lado = canvas.width / n;
  const total = n * n;
  const c = {
    n, lado,
    ox: new Float32Array(total), oy: new Float32Array(total),
    x: new Float32Array(total), y: new Float32Array(total),
    vx: new Float32Array(total), vy: new Float32Array(total),
  };
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const k = i * n + j;
      c.ox[k] = c.x[k] = j * lado + lado / 2;
      c.oy[k] = c.y[k] = i * lado + lado / 2;
    }
  }
  cardumen = c;
}

// Ruido uniforme con varianza 1.
const ruido = () => (Math.random() * 2 - 1) * Math.sqrt(3);

// Avanza dt segundos el movimiento de cada subgrupo según su estado actual.
function moverCardumen(dt) {
  const { n, lado, ox, oy, x, y, vx, vy } = cardumen;
  const radioMax = RADIO_MAX_ESCAPE * lado;
  const radio = lado * 0.4;
  const raizDt = Math.sqrt(dt);
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const k = i * n + j;
      const m = grillaActual[i][j] === 1 ? MOVIMIENTO.disperso : MOVIMIENTO.agrupado;
      const dx = x[k] - ox[k];
      const dy = y[k] - oy[k];
      // Resorte hacia el origen + amortiguación, y un empujón aleatorio.
      vx[k] += (-m.resorte * dx - m.amortiguacion * vx[k]) * dt + m.temblor * lado * raizDt * ruido();
      vy[k] += (-m.resorte * dy - m.amortiguacion * vy[k]) * dt + m.temblor * lado * raizDt * ruido();
      x[k] += vx[k] * dt;
      y[k] += vy[k] * dt;

      // No dejar que se aleje más de radioMax de su origen.
      const ex = x[k] - ox[k];
      const ey = y[k] - oy[k];
      const dist = Math.hypot(ex, ey);
      if (dist > radioMax) {
        x[k] = ox[k] + (ex * radioMax) / dist;
        y[k] = oy[k] + (ey * radioMax) / dist;
        vx[k] *= 0.5;
        vy[k] *= 0.5;
      }
      // Ni que se salga del canvas.
      x[k] = Math.min(Math.max(x[k], radio), canvas.width - radio);
      y[k] = Math.min(Math.max(y[k], radio), canvas.height - radio);
    }
  }
}

// Dibuja una pelotita por subgrupo en su posición actual: verde si está
// agrupado, rojo si está disperso. Los dispersos van arriba para que se vean.
function dibujarCardumen() {
  limpiarCanvas();
  const { n, lado, x, y } = cardumen;
  const radio = lado * 0.4;
  for (const estado of [0, 1]) {
    ctx.fillStyle = estado === 1 ? COLOR_DISPERSO : COLOR_AGRUPADO;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        if (grillaActual[i][j] !== estado) continue;
        const k = i * n + j;
        ctx.moveTo(x[k] + radio, y[k]);
        ctx.arc(x[k], y[k], radio, 0, 2 * Math.PI);
      }
    }
    ctx.fill();
  }
}

function frameMovimiento(tiempo) {
  const dt = ultimoTiempoFrame === null ? 0 : Math.min((tiempo - ultimoTiempoFrame) / 1000, DT_MAX);
  ultimoTiempoFrame = tiempo;
  if (dt > 0) moverCardumen(dt);
  dibujarCardumen();
  rafMovimiento = requestAnimationFrame(frameMovimiento);
}

function iniciarMovimiento() {
  detenerMovimiento();
  ultimoTiempoFrame = null;
  rafMovimiento = requestAnimationFrame(frameMovimiento);
}

function detenerMovimiento() {
  if (rafMovimiento !== null) {
    cancelAnimationFrame(rafMovimiento);
    rafMovimiento = null;
  }
}

function porcentaje(x) {
  return `${(x * 100).toFixed(1)} %`;
}

// ---------- Animación ----------

// Frena las dos capas: los pasos de simulación y el movimiento por frame.
function cancelarAnimacion() {
  if (timerAnimacion !== null) {
    clearInterval(timerAnimacion);
    timerAnimacion = null;
  }
  detenerMovimiento();
}

function animar(resultado) {
  cancelarAnimacion();
  const { trayectoria, grillas, fraccion_agrupada: fracciones } = resultado;
  const total = grillas.length;
  let paso = 0;

  dibujarLinea(chartPoblacion, [{ nombre: "Población", valores: trayectoria, color: COLOR_POBLACION }]);

  // Corrida nueva: todos los subgrupos arrancan en el centro de su celda.
  prepararCardumen(grillas[0].length);

  // Capa de colores: solo cambia qué grilla se usa; el dibujo lo hace el frame.
  const mostrarPaso = () => {
    grillaActual = grillas[paso];
    // grillas[paso] es el estado después del paso, así que va con trayectoria[paso + 1].
    estadoCorrida.textContent =
      `Paso ${paso + 1} / ${total} · Población: ${porcentaje(trayectoria[paso + 1])}` +
      ` · Agrupado: ${porcentaje(fracciones[paso])}`;
    paso++;
    if (paso >= total) {
      cancelarAnimacion();
      dibujarCardumen(); // deja dibujado el último estado
      estadoCorrida.textContent += " · Terminó";
    }
  };

  mostrarPaso();
  if (paso < total) {
    timerAnimacion = setInterval(mostrarPaso, MS_POR_PASO);
    iniciarMovimiento();
  }
}

async function correr({ pescaIntensa }) {
  const miId = ++idCorrida;
  cancelarAnimacion();
  mensajeError.hidden = true;
  badgeCorrida.hidden = !pescaIntensa;
  estadoCorrida.textContent = "Simulando…";

  const parametros = leerParametros();
  if (pescaIntensa) parametros.freq_lances = 1; // solo para esta corrida, no toca el slider

  try {
    const resultado = await pedirSimulacion(parametros);
    if (miId !== idCorrida) return; // llegó tarde: ya se pidió otra corrida
    animar(resultado);
  } catch (err) {
    if (miId !== idCorrida) return;
    mensajeError.textContent = err.message;
    mensajeError.hidden = false;
    estadoCorrida.textContent = "La corrida no se pudo hacer.";
  }
}

// ---------- Comparación de modelos (Monte Carlo) ----------

async function comparar() {
  const graficos = [chartColapso, chartPoblacionFinal, chartCapturabilidad];
  const textoBoton = btnComparar.textContent;
  btnComparar.disabled = true;
  btnComparar.textContent = "Calculando…";
  mensajeError.hidden = true;
  graficos.forEach((g) => mostrarMensajeGrafico(g, "Calculando…"));

  const parametros = leerParametros();
  delete parametros.modelo; // /comparar corre los tres
  parametros.n_corridas = parseInt(document.getElementById("n_corridas").value, 10);

  try {
    const resultados = await pedirComparacion(parametros);
    const modelos = resultados.map((r) => r.modelo);
    const colores = modelos.map((m) => COLORES_MODELO[m]);

    dibujarBarras(chartColapso, modelos, resultados.map((r) => r.prob_colapso), { colores, yMax: 1 });
    dibujarBarras(
      chartPoblacionFinal, modelos, resultados.map((r) => r.poblacion_final_promedio), { colores, yMax: 1 }
    );
    dibujarLinea(
      chartCapturabilidad,
      resultados.map((r) => ({ nombre: r.modelo, valores: r.p50, color: COLORES_MODELO[r.modelo] }))
    );
  } catch (err) {
    mensajeError.textContent = `No se pudo comparar los modelos. ${err.message}`;
    mensajeError.hidden = false;
    graficos.forEach((g) => mostrarMensajeGrafico(g, "No se pudo calcular."));
  } finally {
    btnComparar.disabled = false;
    btnComparar.textContent = textoBoton;
  }
}

// ---------- Inicio ----------

document.getElementById("btnSimular").addEventListener("click", () => correr({ pescaIntensa: false }));
document.getElementById("btnLance").addEventListener("click", () => correr({ pescaIntensa: true }));
btnComparar.addEventListener("click", comparar);

limpiarCanvas();
conectarSliders();
chequearApi();
