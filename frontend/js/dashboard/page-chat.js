/* ── Renderer: Chat Full-Page ──────────────────────────────────────────────
   Historial persiste en sesión (módulos ES6 son singletons por page load).
──────────────────────────────────────────────────────────────────────────── */

import { getHeaders } from "../auth.js";
import { markdownToHtml } from "../utils.js";
import { getPanelConfig, escHtml } from "./shared.js";

const _AGENT_EMOJI_MAP = { commercial:"🔵", financial:"🟢", logistics:"🟠", analytics:"🟣", orchestrator:"⚡" };
const _AGENT_COLOR_MAP = { commercial:"#3b82f6", financial:"#22c55e", logistics:"#f97316", analytics:"#a855f7", orchestrator:"#f59e0b" };
const _AGENT_LABEL_MAP = { commercial:"AgenteComercial", financial:"AgenteFinanciero", logistics:"AgenteLogístico", analytics:"AgenteAnalítico", orchestrator:"Orquestador" };

// Chips: string simple o {label, msg} para mostrar emoji pero enviar mensaje limpio
const _CHAT_CHIPS = {
  orchestrator: ["Resumen ejecutivo del mes","Stock crítico actual","Facturas pendientes","¿Qué área genera más costos?"],
  commercial:   ["Registrar un pedido","Consultar disponibilidad de producto","Sugerencias de cross-selling","Ver mis pedidos del día"],
  financial:    ["Generar una factura","Registrar un pago","Estado de cuentas por cobrar","Facturas pendientes del mes"],
  logistics:    [
    {label:"➕ Registrar entrada",  msg:"Registrar entrada"},
    {label:"➖ Registrar salida",   msg:"Registrar salida"},
    {label:"↔ Crear transferencia", msg:"Crear transferencia"},
    "Alertas de stock bajo","Crear orden de compra","Comparar proveedores",
  ],
  analytics:    ["¿Por qué bajaron las ventas?","Resumen ejecutivo del período","KPIs del mes","Top productos por margen"],
};

// Historial de sesión (persiste mientras no se recargue la página)
let _fullChatHistory = [];

function _appendFullChatMsg(container, role, content, agentLabel, agentColor) {
  const isUser = role === "user";
  const div = document.createElement("div");
  div.className = `chat-msg${isUser ? " user" : ""}`;
  div.innerHTML = `
    <div class="chat-msg-avatar">${isUser ? "U" : "🤖"}</div>
    <div class="fullchat-msg-body">
      ${!isUser ? `<div class="chat-msg-agent-tag" style="color:${escHtml(agentColor)}">${escHtml(agentLabel)}</div>` : ""}
      <div class="chat-msg-bubble">${isUser ? escHtml(content).replace(/\n/g, "<br>") : markdownToHtml(content)}</div>
    </div>`;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

async function _sendFullChatMsg() {
  const input     = document.getElementById("fullchatInput");
  const sendBtn   = document.getElementById("fullchatSend");
  const typing    = document.getElementById("fullchatTyping");
  const container = document.getElementById("fullchatMessages");
  if (!input || !container) return;

  const msg = input.value.trim();
  if (!msg) return;

  input.value      = "";
  input.disabled   = true;
  sendBtn.disabled = true;

  const cfg = getPanelConfig();
  _appendFullChatMsg(container, "user", msg, "", "");
  _fullChatHistory.push({ role: "user", content: msg });

  if (typing) typing.style.display = "flex";

  try {
    const res  = await fetch("/api/agents/chat", {
      method: "POST", headers: getHeaders(),
      body: JSON.stringify({ message: msg }),
    });
    const body = await res.json();
    const data = body.data || body;
    const reply     = data.response  || "Sin respuesta";
    const agentUsed = data.agent_used || cfg.agent;
    const emoji     = _AGENT_EMOJI_MAP[agentUsed] || "";
    const color     = _AGENT_COLOR_MAP[agentUsed]  || cfg.agent_color;
    const label     = `${emoji} ${_AGENT_LABEL_MAP[agentUsed] || agentUsed}`;

    _appendFullChatMsg(container, "bot", reply, label, color);
    _fullChatHistory.push({ role: "bot", content: reply, agentLabel: label, agentColor: color });
  } catch {
    _appendFullChatMsg(container, "bot", "Error al conectar con el agente. Intenta de nuevo.",
      cfg.agent_label, cfg.agent_color);
  } finally {
    if (typing) typing.style.display = "none";
    input.disabled   = false;
    sendBtn.disabled = false;
    input.focus();
  }
}

export async function renderFullPageChat(area) {
  // Ocultar FAB flotante (duplicaría el chat)
  document.getElementById("chatFabBtn")?.style.setProperty("display", "none", "important");
  area.classList.add("fullchat-active");
  document.getElementById("dashboardContent")?.classList.add("fullchat-active");

  const cfg   = getPanelConfig();
  const emoji = _AGENT_EMOJI_MAP[cfg.agent] || "";
  const label = `${emoji} ${cfg.agent_label}`;
  const chips = _CHAT_CHIPS[cfg.agent] || [];

  area.innerHTML = `
    <div class="fullchat-wrap">
      <div class="fullchat-header">
        <div class="fullchat-agent-info">
          <span class="fullchat-agent-dot" style="background:${escHtml(cfg.agent_color)};box-shadow:0 0 8px ${escHtml(cfg.agent_color)}40"></span>
          <span class="fullchat-agent-label">${escHtml(label)}</span>
        </div>
        <button class="fullchat-clear-btn" id="fullchatClear" title="Limpiar conversación">Limpiar</button>
      </div>
      <div class="fullchat-messages" id="fullchatMessages"></div>
      <div class="fullchat-typing" id="fullchatTyping" style="display:none">
        <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
        <span class="fullchat-typing-label">${escHtml(label)} está escribiendo…</span>
      </div>
      ${chips.length ? `<div class="fullchat-chips" id="fullchatChips">${chips.map(c => {
        const label = typeof c === "object" ? c.label : c;
        const msg   = typeof c === "object" ? c.msg   : c;
        return `<button class="fullchat-chip" data-msg="${escHtml(msg)}">${escHtml(label)}</button>`;
      }).join("")}</div>` : ""}
      <div class="fullchat-input-row">
        <textarea class="fullchat-input" id="fullchatInput" placeholder="Escribe tu mensaje para ${escHtml(label)}…" rows="1"></textarea>
        <button class="fullchat-send" id="fullchatSend" title="Enviar">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
        </button>
      </div>
    </div>`;

  const msgContainer = area.querySelector("#fullchatMessages");

  // Restaurar historial de sesión
  if (_fullChatHistory.length) {
    _fullChatHistory.forEach(m => _appendFullChatMsg(msgContainer, m.role, m.content, m.agentLabel || label, m.agentColor || cfg.agent_color));
  } else {
    _appendFullChatMsg(msgContainer, "bot", `¡Hola! Soy ${label}. ¿En qué puedo ayudarte hoy?`, label, cfg.agent_color);
  }
  msgContainer.scrollTop = msgContainer.scrollHeight;

  area.querySelector("#fullchatChips")?.addEventListener("click", e => {
    if (e.target.classList.contains("fullchat-chip")) {
      area.querySelector("#fullchatInput").value = e.target.dataset.msg || e.target.textContent;
      _sendFullChatMsg();
    }
  });

  area.querySelector("#fullchatSend").addEventListener("click", _sendFullChatMsg);
  area.querySelector("#fullchatInput").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); _sendFullChatMsg(); }
  });

  area.querySelector("#fullchatClear").addEventListener("click", () => {
    _fullChatHistory = [];
    msgContainer.innerHTML = "";
    _appendFullChatMsg(msgContainer, "bot", `¡Hola! Soy ${label}. ¿En qué puedo ayudarte hoy?`, label, cfg.agent_color);
  });
}
