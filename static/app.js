const API_BASE = "";

const el = {
  statusDot: document.getElementById("status-dot"),
  statusText: document.getElementById("status-text"),
  btnLeer: document.getElementById("btn-leer"),
  btnIcon: document.getElementById("btn-icon"),
  btnLabel: document.getElementById("btn-label"),
  errorBox: document.getElementById("error-box"),
  resultBox: document.getElementById("result-box"),
  rDecimal: document.getElementById("r-decimal"),
  rHuesped: document.getElementById("r-huesped"),
  rHabitacion: document.getElementById("r-habitacion"),
  rUid: document.getElementById("r-uid"),
  rHexCentral: document.getElementById("r-hexcentral"),
  rCardNumber: document.getElementById("r-cardnumber"),
  historyList: document.getElementById("history-list"),
  historyEmpty: document.getElementById("history-empty"),
  btnClear: document.getElementById("btn-clear"),
  footerConfig: document.getElementById("footer-config"),
  btnConfigToggle: document.getElementById("btn-config-toggle"),
  btnConfigClose: document.getElementById("btn-config-close"),
  configCard: document.getElementById("config-card"),
  configForm: document.getElementById("config-form"),
  cfgIp: document.getElementById("cfg-ip"),
  cfgPort: document.getElementById("cfg-port"),
  cfgDest: document.getElementById("cfg-dest"),
  cfgSrc: document.getElementById("cfg-src"),
  btnConfigSave: document.getElementById("btn-config-save"),
  configMsg: document.getElementById("config-msg"),
};

const ERROR_MESSAGES = {
  lock_unreachable: "No se pudo conectar con la cerradura. Revisa IP/puerto y que esté encendida.",
  lock_no_card: "La cerradura respondió sin una tarjeta válida. Acerca una tarjeta e intenta de nuevo.",
  lock_protocol_error: "La respuesta de la cerradura no se pudo interpretar.",
};

function hide(node) { node.classList.add("hidden"); }
function show(node) { node.classList.remove("hidden"); }

async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error("bad status");
    const data = await res.json();
    el.statusDot.className = "dot ok";
    el.statusText.textContent = `Conectado a ${data.server_ip}:${data.server_port}`;
    el.footerConfig.textContent = `VisalockReader API — cerradura configurada en ${data.server_ip}:${data.server_port}`;
  } catch (e) {
    el.statusDot.className = "dot err";
    el.statusText.textContent = "API no disponible";
    el.footerConfig.textContent = "VisalockReader API — sin conexión";
  }
}

function setLoading(isLoading) {
  el.btnLeer.disabled = isLoading;
  el.btnIcon.textContent = isLoading ? "⟳" : "▸";
  el.btnIcon.classList.toggle("spin", isLoading);
  el.btnLabel.textContent = isLoading ? "Leyendo…" : "Leer tarjeta";
}

function showError(message) {
  el.errorBox.textContent = message;
  show(el.errorBox);
  hide(el.resultBox);
}

function showResult(data) {
  hide(el.errorBox);
  el.rDecimal.textContent = data.decimal_id;
  el.rHuesped.textContent = data.huesped || "No especificado";
  el.rHabitacion.textContent = data.habitacion || "No especificada";
  el.rUid.textContent = data.tarjeta_raw;
  el.rHexCentral.textContent = data.hex_central;
  el.rCardNumber.textContent = data.card_number_le_hex;
  show(el.resultBox);
}

function addHistoryEntry({ ok, title, subtitle }) {
  hide(el.historyEmpty);
  const li = document.createElement("li");
  li.className = `history-item ${ok ? "ok" : "error"}`;
  const time = new Date().toLocaleTimeString();
  li.innerHTML = `
    <div class="hi-top"><span>${title}</span><span>${time}</span></div>
    <div class="hi-sub">${subtitle}</div>
  `;
  el.historyList.prepend(li);
}

async function leerTarjeta() {
  setLoading(true);
  hide(el.errorBox);
  try {
    const res = await fetch(`${API_BASE}/leer-tarjeta`, { method: "POST" });
    const data = await res.json();

    if (!res.ok) {
      const code = data?.detail?.error?.code || "unknown";
      const message = ERROR_MESSAGES[code] || data?.detail?.error?.message || "Error desconocido.";
      showError(message);
      addHistoryEntry({ ok: false, title: code, subtitle: message });
      return;
    }

    showResult(data);
    addHistoryEntry({
      ok: true,
      title: `ID ${data.decimal_id}`,
      subtitle: `${data.huesped || "Sin huésped"} · Hab. ${data.habitacion || "-"} · ${data.tarjeta_raw}`,
    });
  } catch (e) {
    showError("No se pudo contactar la API. ¿Está corriendo el servidor?");
    addHistoryEntry({ ok: false, title: "network_error", subtitle: String(e) });
  } finally {
    setLoading(false);
  }
}

async function loadConfig() {
  try {
    const res = await fetch(`${API_BASE}/config`);
    if (!res.ok) throw new Error("bad status");
    const data = await res.json();
    el.cfgIp.value = data.server_ip;
    el.cfgPort.value = data.server_port;
    el.cfgDest.value = data.dest_addr;
    el.cfgSrc.value = data.src_addr;
  } catch (e) {
    el.configMsg.textContent = "No se pudo cargar la configuración actual.";
    el.configMsg.className = "config-msg err";
  }
}

function openConfig() {
  show(el.configCard);
  el.configMsg.textContent = "";
  el.configMsg.className = "config-msg";
  loadConfig();
}

function closeConfig() {
  hide(el.configCard);
}

async function saveConfig(ev) {
  ev.preventDefault();
  el.btnConfigSave.disabled = true;
  el.configMsg.textContent = "";
  el.configMsg.className = "config-msg";
  try {
    const res = await fetch(`${API_BASE}/config`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        server_ip: el.cfgIp.value.trim(),
        server_port: Number(el.cfgPort.value),
        dest_addr: el.cfgDest.value.trim(),
        src_addr: el.cfgSrc.value.trim(),
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      const message = data?.detail?.[0]?.msg || data?.detail?.error?.message || "No se pudo guardar la configuración.";
      el.configMsg.textContent = message;
      el.configMsg.className = "config-msg err";
      return;
    }
    el.configMsg.textContent = `Guardado: ${data.server_ip}:${data.server_port} (dd=${data.dest_addr} ss=${data.src_addr})`;
    el.configMsg.className = "config-msg ok";
    await checkHealth();
  } catch (e) {
    el.configMsg.textContent = "No se pudo contactar la API.";
    el.configMsg.className = "config-msg err";
  } finally {
    el.btnConfigSave.disabled = false;
  }
}

el.btnLeer.addEventListener("click", leerTarjeta);
el.btnClear.addEventListener("click", () => {
  el.historyList.innerHTML = "";
  el.historyList.appendChild(el.historyEmpty);
  show(el.historyEmpty);
});
el.btnConfigToggle.addEventListener("click", openConfig);
el.btnConfigClose.addEventListener("click", closeConfig);
el.configForm.addEventListener("submit", saveConfig);

checkHealth();
setInterval(checkHealth, 15000);
