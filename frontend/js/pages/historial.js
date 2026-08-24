/* ── Página Historial de Chat ─────────────────────────────────────────────── */
import { fetchHistory } from "../api/chat.js";
import { escHtml }      from "../utils.js";

export function initHistorial() {
  document.getElementById("btnLoadHistory")?.addEventListener("click", loadHistory);
}

async function loadHistory() {
  const limit = document.getElementById("historialLimit")?.value || 60;
  const wrap  = document.getElementById("historialWrap");
  const btn   = document.getElementById("btnLoadHistory");

  wrap.innerHTML = `<div class="empty-state"><div class="empty-text">Cargando…</div></div>`;
  btn.disabled   = true;

  try {
    const logs = await fetchHistory(limit);
    renderHistory(logs);
  } catch (err) {
    wrap.innerHTML = `<div class="empty-state"><div class="empty-text">⚠ Error: ${escHtml(err.message)}</div></div>`;
  } finally {
    btn.disabled = false;
  }
}

function renderHistory(logs) {
  const wrap = document.getElementById("historialWrap");

  if (!logs.length) {
    wrap.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">☰</div>
        <div class="empty-text">Sin historial aún</div>
      </div>`;
    return;
  }

  let html     = "";
  let lastDate = null;
  const TZ     = { timeZone: "America/Lima" };

  logs.forEach(msg => {
    const dt  = msg.created_at
      ? new Date(msg.created_at.endsWith("Z") ? msg.created_at : msg.created_at + "Z")
      : null;
    const day = dt
      ? dt.toLocaleDateString("es-PE", {
          weekday: "short", year: "numeric", month: "short", day: "numeric", ...TZ,
        })
      : null;

    if (day && day !== lastDate) {
      html     += `<div class="history-date-sep">${day}</div>`;
      lastDate  = day;
    }

    const isBot  = msg.role === "assistant";
    const role   = isBot ? "bot" : "user";
    const avatar = isBot ? "▦" : (msg.username ? msg.username[0].toUpperCase() : "U");
    const time   = dt
      ? dt.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit", ...TZ })
      : "";
    const meta    = isBot ? `DistriBot · ${time}` : `${escHtml(msg.username || "usuario")} · ${time}`;
    const content = escHtml(msg.content || "");

    html += `
      <div class="history-msg ${role}">
        <div class="history-msg-avatar">${avatar}</div>
        <div class="history-msg-body">
          <div class="history-msg-bubble">${content}</div>
          <div class="history-msg-meta">${meta}</div>
        </div>
      </div>`;
  });

  wrap.innerHTML = html;
}
