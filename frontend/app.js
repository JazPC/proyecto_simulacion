// Lógica principal del frontend.
// - Chequea que la API responda.
// - Muestra el valor de cada slider.
// - Botones "Simular" y "Lance de pesca ahora": piden /simular, animan la grilla
//   y dibujan la curva de población.
// - Botón "Correr Monte Carlo y comparar": pide /comparar y dibuja los gráficos
//   de comparación entre los modelos A, B y C.
// Los gráficos se dibujan con las funciones de charts.js.
const API_URL = "http://localhost:8000";

const MS_POR_FRAME = 150;
const COLOR_AGRUPADO = "#0f8a6c";
const COLOR_DISPERSO = "#d9502e";
const COLOR_FONDO = "#dceefa";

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
let timerAnimacion = null;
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

// Dibuja una pelotita por celda: verde si está agrupada, roja si está dispersa.
function dibujarGrilla(grilla) {
  limpiarCanvas();
  const n = grilla.length;
  const lado = canvas.width / n;
  const radio = lado * 0.4;
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      ctx.fillStyle = grilla[i][j] === 1 ? COLOR_DISPERSO : COLOR_AGRUPADO;
      ctx.beginPath();
      ctx.arc(j * lado + lado / 2, i * lado + lado / 2, radio, 0, 2 * Math.PI);
      ctx.fill();
    }
  }
}

function porcentaje(x) {
  return `${(x * 100).toFixed(1)} %`;
}

// ---------- Animación ----------

function cancelarAnimacion() {
  if (timerAnimacion !== null) {
    clearInterval(timerAnimacion);
    timerAnimacion = null;
  }
}

function animar(resultado) {
  cancelarAnimacion();
  const { trayectoria, grillas, fraccion_agrupada: fracciones } = resultado;
  const total = grillas.length;
  let paso = 0;

  dibujarLinea(chartPoblacion, [{ nombre: "Población", valores: trayectoria, color: COLOR_POBLACION }]);

  const mostrarPaso = () => {
    dibujarGrilla(grillas[paso]);
    // grillas[paso] es el estado después del paso, así que va con trayectoria[paso + 1].
    estadoCorrida.textContent =
      `Paso ${paso + 1} / ${total} · Población: ${porcentaje(trayectoria[paso + 1])}` +
      ` · Agrupado: ${porcentaje(fracciones[paso])}`;
    paso++;
    if (paso >= total) {
      cancelarAnimacion();
      estadoCorrida.textContent += " · Terminó";
    }
  };

  mostrarPaso();
  if (paso < total) timerAnimacion = setInterval(mostrarPaso, MS_POR_FRAME);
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
