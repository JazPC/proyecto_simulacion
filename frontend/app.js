// Lógica principal del frontend.
// Por ahora: chequea que la API responda y muestra el valor de cada slider.
// La simulación y los botones se conectan en las issues #8 y #9.
const API_URL = "http://localhost:8000";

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

conectarSliders();
chequearApi();
