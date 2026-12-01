// Lógica principal del frontend. Por ahora solo verifica que la API responda.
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

chequearApi();
