/* ── Pill de estado del agente en el topbar ──────────────────────────────── */
import { showOnboarding } from "./onboarding.js";
import { escapeHtml } from "../utils/string-utils.js";

export function renderAgentStatus(s) {
  const pill = document.querySelector(".status-pill");
  if (!pill) return;

  if (s.agent_online) {
    const ago = s.last_sync?.stock_ago || s.last_heartbeat_ago || "?";
    pill.innerHTML = `<span class="status-dot"></span> AGENTE ONLINE · sync ${escapeHtml(ago)}`;
    pill.classList.remove("status-offline");
    pill.classList.add("status-online");
    pill.title =
      `Host: ${s.agent_hostname || "—"}  |  v${s.agent_version || "?"}  |  ` +
      `Stock: ${s.totales?.productos ?? "?"} productos`;
  } else {
    const ago = s.last_heartbeat_ago ? `· último ${escapeHtml(s.last_heartbeat_ago)}` : "";
    pill.innerHTML = `<span class="status-dot status-dot-off"></span> AGENTE OFFLINE ${ago}`;
    pill.classList.remove("status-online");
    pill.classList.add("status-offline");
    pill.title = s.last_heartbeat
      ? `Último heartbeat: ${new Date(s.last_heartbeat).toLocaleString()}`
      : "El agente no ha conectado aún";
  }

  // Mostrar onboarding si el agente nunca ha conectado
  if (!s.agent_online && !s.last_heartbeat) showOnboarding();

  // Banner de error si el agente reportó un problema
  let banner = document.getElementById("agent-error-banner");
  if (s.agent_last_error) {
    if (!banner) {
      banner = document.createElement("div");
      banner.id        = "agent-error-banner";
      banner.className = "agent-error-banner";
      document.querySelector(".kpi-row")?.before(banner);
    }
    banner.textContent   = `⚠ ${s.agent_last_error}`;
    banner.style.display = "block";
  } else if (banner) {
    banner.style.display = "none";
  }
}
