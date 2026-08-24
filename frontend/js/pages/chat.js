/* ── Página Chat IA ───────────────────────────────────────────────────────── */
import { escHtml, autoResize, markdownToHtml } from "../utils.js";
import { sendMessage }         from "../api/chat.js";

const chatHistory = [];

export function initChat() {
  const input = document.getElementById("userInput");
  document.getElementById("sendBtn").addEventListener("click", () => handleSend());
  input.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  });
  input.addEventListener("input", () => autoResize(input));
}

export function initSuggestions() {
  document.querySelectorAll(".sug-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      handleSend(btn.textContent.trim());
      document.getElementById("suggestions").style.display = "none";
    });
  });
}

export async function handleSend(override = null) {
  const input = document.getElementById("userInput");
  const text  = override || input.value.trim();
  if (!text) return;

  input.value = "";
  autoResize(input);
  appendMsg("user", text);
  chatHistory.push({ role: "user", content: text });

  document.getElementById("sendBtn").disabled = true;
  const typingId = _appendTyping();

  try {
    const data  = await sendMessage(chatHistory);
    const reply = data.reply;
    _removeTyping(typingId);
    appendMsg("bot", markdownToHtml(reply), true);
    chatHistory.push({ role: "assistant", content: reply });
  } catch (err) {
    _removeTyping(typingId);
    appendMsg("bot", `<span class="chip">⚠️ Error: ${err.message}</span>`, true);
  }

  document.getElementById("sendBtn").disabled = false;
  document.getElementById("userInput").focus();
}

export function appendMsg(role, content, isHtml = false) {
  const msgs = document.getElementById("messages");
  const div  = document.createElement("div");
  div.className = `msg ${role}`;
  div.innerHTML = `
    <div class="msg-avatar">${role === "bot" ? "▦" : "U"}</div>
    <div class="msg-bubble">${isHtml ? content : escHtml(content)}</div>`;
  msgs.appendChild(div);
  msgs.scrollTop = msgs.scrollHeight;
}

function _appendTyping() {
  const msgs = document.getElementById("messages");
  const id   = "typing-" + Date.now();
  const div  = document.createElement("div");
  div.className = "msg bot";
  div.id        = id;
  div.innerHTML = `
    <div class="msg-avatar">▦</div>
    <div class="msg-bubble">
      <div class="typing"><span></span><span></span><span></span></div>
    </div>`;
  msgs.appendChild(div);
  msgs.scrollTop = msgs.scrollHeight;
  return id;
}

function _removeTyping(id) { document.getElementById(id)?.remove(); }
