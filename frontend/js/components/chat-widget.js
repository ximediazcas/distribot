/* ══════════════════════════════════════════════════════════════════════════
   DistriBot — chat-widget.js
   Widget de chat flotante (bottom-right). Llama POST /api/agents/chat.
══════════════════════════════════════════════════════════════════════════ */

import { getHeaders }     from "../auth.js";
import { markdownToHtml } from "../utils.js";

let _agentName  = "Agente IA";
let _agentColor = "#c47729";
let _isOpen     = false;
let _sending    = false;

// ── Inicializar el widget ─────────────────────────────────────────────────
export function initChatWidget({ agentName, agentColor } = {}) {
  _agentName  = agentName  || "Agente IA";
  _agentColor = agentColor || "#c47729";

  const fab    = document.getElementById("chatFabBtn");
  const widget = document.getElementById("chatWidget");

  if (!fab || !widget) return;

  // Aplicar color del agente
  _applyAgentColor();

  // Mostrar FAB
  fab.style.display = "";

  // Mensaje de bienvenida inicial (sin agentUsed/classifiedAs → usa _agentName)
  _appendBotMsg(`¡Hola! Soy <strong>${_escHtml(agentName)}</strong>. ¿En qué puedo ayudarte?`, null, null, null);

  // Eventos
  fab.addEventListener("click", _toggleWidget);
  document.getElementById("chatClose")?.addEventListener("click", _closeWidget);
  document.getElementById("chatClear")?.addEventListener("click", _clearChat);
  document.getElementById("chatSend")?.addEventListener("click", _sendMessage);

  const input = document.getElementById("chatInput");
  input?.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      _sendMessage();
    }
  });

  // Auto-resize del textarea
  input?.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 80) + "px";
  });
}

// ── Toggle ────────────────────────────────────────────────────────────────
function _toggleWidget() {
  _isOpen ? _closeWidget() : _openWidget();
}

function _openWidget() {
  _isOpen = true;
  const widget = document.getElementById("chatWidget");
  const notif  = document.getElementById("chatFabNotif");
  widget.style.display = "";
  if (notif) notif.style.display = "none";
  document.getElementById("chatInput")?.focus();
  _scrollToBottom();
}

function _closeWidget() {
  _isOpen = false;
  document.getElementById("chatWidget").style.display = "none";
}

// ── Enviar mensaje ─────────────────────────────────────────────────────────
async function _sendMessage() {
  if (_sending) return;
  const input = document.getElementById("chatInput");
  const msg   = input?.value.trim();
  if (!msg) return;

  input.value = "";
  input.style.height = "auto";
  _appendUserMsg(msg);
  _showTyping(true);
  _setSendDisabled(true);
  _sending = true;

  try {
    const res = await fetch("/api/agents/chat", {
      method:  "POST",
      headers: getHeaders(),
      body:    JSON.stringify({ message: msg }),
    });

    const body = await res.json();

    if (!res.ok) {
      const errMsg = body?.detail || "Error al conectar con el agente";
      _appendBotMsg(`❌ ${_escHtml(errMsg)}`, null);
      return;
    }

    const data        = body.data;
    const response    = data?.response  || "Sin respuesta";
    const structData  = data?.data      || null;
    const agentUsed   = data?.agent_used;
    const classifiedAs = data?.classified_as;

    _appendBotMsg(response, structData, agentUsed, classifiedAs);

  } catch (err) {
    _appendBotMsg(`❌ Error de red: ${_escHtml(err.message)}`, null);
  } finally {
    _showTyping(false);
    _setSendDisabled(false);
    _sending = false;
    _scrollToBottom();
  }
}

// ── Limpiar conversación ───────────────────────────────────────────────────
function _clearChat() {
  const container = document.getElementById("chatMessages");
  if (!container) return;
  container.innerHTML = "";
  _appendBotMsg(`Historial limpiado. ¿En qué puedo ayudarte?`, null);
}

// ── Render de mensajes ────────────────────────────────────────────────────
function _appendUserMsg(text) {
  const container = document.getElementById("chatMessages");
  if (!container) return;

  const div = document.createElement("div");
  div.className = "chat-msg user";
  div.innerHTML = `
    <div class="chat-msg-avatar">U</div>
    <div class="chat-msg-bubble">${_escHtml(text)}</div>
  `;
  container.appendChild(div);
  _scrollToBottom();
}

function _appendBotMsg(htmlText, structData, agentUsed, classifiedAs) {
  const container = document.getElementById("chatMessages");
  if (!container) return;

  // Para el admin (orquestador) mostramos el agente que realmente respondió;
  // para otros roles mostramos siempre el agente asignado al panel.
  const respondingKey = classifiedAs || agentUsed;
  const agentLabel    = respondingKey ? _agentLabelFromKey(respondingKey) : _agentName;
  const agentEmoji    = respondingKey ? _agentEmojiFromKey(respondingKey) : "";

  let dataHtml = "";
  if (structData && typeof structData === "object") {
    dataHtml = `
      <div class="chat-data-block">
        <div class="chat-data-title">Datos estructurados</div>
        <div class="chat-data-content">${_escHtml(JSON.stringify(structData, null, 2))}</div>
      </div>`;
  }

  const div = document.createElement("div");
  div.className = "chat-msg bot";
  div.innerHTML = `
    <div class="chat-msg-avatar" style="color:${_escHtml(_agentColor)}">▦</div>
    <div>
      <div class="chat-msg-agent-tag">${agentEmoji ? agentEmoji + " " : ""}${_escHtml(agentLabel)}</div>
      <div class="chat-msg-bubble">${markdownToHtml(htmlText)}${dataHtml}</div>
    </div>
  `;
  container.appendChild(div);

  // Notificación si widget cerrado
  if (!_isOpen) {
    const notif = document.getElementById("chatFabNotif");
    if (notif) notif.style.display = "";
  }

  _scrollToBottom();
}

// ── Helpers ───────────────────────────────────────────────────────────────
function _showTyping(show) {
  const el = document.getElementById("chatTyping");
  if (el) el.style.display = show ? "flex" : "none";
  if (show) _scrollToBottom();
}

function _setSendDisabled(disabled) {
  const btn = document.getElementById("chatSend");
  if (btn) btn.disabled = disabled;
}

function _scrollToBottom() {
  const container = document.getElementById("chatMessages");
  if (container) container.scrollTop = container.scrollHeight;
}

function _applyAgentColor() {
  const dot      = document.getElementById("chatAgentDot");
  const name     = document.getElementById("chatAgentName");
  const fabBtn   = document.getElementById("chatFabBtn");
  const fabLabel = document.getElementById("chatFabLabel");

  if (dot)      dot.style.background = _agentColor;
  if (name)     name.textContent     = _agentName;
  if (fabLabel) fabLabel.textContent = _agentName;
  if (fabBtn) {
    fabBtn.style.background = _agentColor;
    fabBtn.style.color      = "#ffffff";
    fabBtn.style.boxShadow  = `0 4px 20px ${_agentColor}44`;
  }
}

// Emoji + label por clave de agente (spec CLAUDE.md)
const _AGENT_META = {
  financial:    { label: "AgenteFinanciero", emoji: "🟢" },
  logistics:    { label: "AgenteLogístico",  emoji: "🟠" },
  commercial:   { label: "AgenteComercial",  emoji: "🔵" },
  analytics:    { label: "AgenteAnalítico",  emoji: "🟣" },
  orchestrator: { label: "Orquestador",      emoji: "⚡" },
};

function _agentLabelFromKey(key) {
  return _AGENT_META[key]?.label || key;
}

function _agentEmojiFromKey(key) {
  return _AGENT_META[key]?.emoji || "▦";
}

function _escHtml(str) {
  if (typeof str !== "string") return String(str ?? "");
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

