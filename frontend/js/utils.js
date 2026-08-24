/* ── Utilidades reutilizables ─────────────────────────────────────────────── */

import { escapeHtml } from "./utils/string-utils.js";

export function formatFecha(f) {
  if (!f) return "—";
  const datePart = String(f).split("T")[0];
  const [y, m, d] = datePart.split("-");
  return d ? `${d}/${m}/${y}` : f;
}

// Re-export para compatibilidad con código existente
export { escapeHtml as escHtml };

export function autoResize(el) {
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 140) + "px";
}

// Tags y atributos permitidos en respuestas del AI (igual que chat-widget)
const _CHAT_ALLOWED = new Set([
  "strong","em","b","i","br","code","pre","ul","ol","li","p","h2","h3","h4",
  "table","thead","tbody","tr","th","td","span","div","hr",
]);
const _CHAT_SAFE_CLASSES = new Set(["highlight","tag","ok","warn","danger","chip","num"]);

// ── Markdown parser inline (negrita, cursiva, código inline) ──────────────
function _inlineMd(text) {
  return text
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/__(.+?)__/g, '<strong>$1</strong>')
    .replace(/\*([^*\n]+)\*/g, '<em>$1</em>')
    .replace(/_([^_\n]+)_/g, '<em>$1</em>');
}

// ── Markdown parser completo (bloque) ────────────────────────────────────
function _markdownParse(md) {
  if (!md) return '';
  const lines = md.replace(/\r\n/g, '\n').split('\n');
  let html = '';
  let i = 0;

  while (i < lines.length) {
    const raw = lines[i];

    // Bloque de código cercado ```
    if (/^```/.test(raw)) {
      let code = '';
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) {
        code += (code ? '\n' : '') + lines[i];
        i++;
      }
      i++; // saltar cierre ```
      html += `<pre><code>${code}</code></pre>`;
      continue;
    }

    // Encabezados ATX (# a ####)
    const hm = raw.match(/^(#{1,4})\s+(.+)$/);
    if (hm) {
      const lvl = hm[1].length;
      const tag = lvl <= 2 ? 'h2' : lvl === 3 ? 'h3' : 'h4';
      html += `<${tag}>${_inlineMd(hm[2])}</${tag}>`;
      i++;
      continue;
    }

    // Línea horizontal ---
    if (/^[-*_]{3,}\s*$/.test(raw)) {
      html += '<hr>';
      i++;
      continue;
    }

    // Lista no ordenada (- * + •) — los modelos suelen usar el bullet •
    if (/^[-*+•·] /.test(raw)) {
      html += '<ul>';
      while (i < lines.length && /^[-*+•·] /.test(lines[i])) {
        html += `<li>${_inlineMd(lines[i].replace(/^[-*+•·]\s+/, ''))}</li>`;
        i++;
      }
      html += '</ul>';
      continue;
    }

    // Lista ordenada (1. 2. ...)
    if (/^\d+\. /.test(raw)) {
      html += '<ol>';
      while (i < lines.length && /^\d+\. /.test(lines[i])) {
        html += `<li>${_inlineMd(lines[i].replace(/^\d+\.\s+/, ''))}</li>`;
        i++;
      }
      html += '</ol>';
      continue;
    }

    // Tabla pipe | col | col |
    if (/\|/.test(raw) && i + 1 < lines.length && /^[\s|:\-]+$/.test(lines[i + 1])) {
      const parseRow = row =>
        row.split('|').filter((_, j, a) => j > 0 && j < a.length - 1).map(c => c.trim());

      html += '<table><thead><tr>';
      parseRow(raw).forEach(h => { html += `<th>${_inlineMd(h)}</th>`; });
      html += '</tr></thead><tbody>';
      i += 2; // saltar header + separador
      while (i < lines.length && /\|/.test(lines[i]) && lines[i].trim() !== '') {
        const cells = parseRow(lines[i]);
        if (cells.length) {
          html += '<tr>';
          cells.forEach(c => { html += `<td>${_inlineMd(c)}</td>`; });
          html += '</tr>';
        }
        i++;
      }
      html += '</tbody></table>';
      continue;
    }

    // Línea vacía: los bloques ya separan visualmente. Emitir <br> aquí metía
    // saltos espurios entre párrafos, tablas y listas.
    if (raw.trim() === '') {
      i++;
      continue;
    }

    // Párrafo: líneas consecutivas se unen en uno solo (markdown estándar).
    // Antes cada línea era su propio <p>, así que un texto partido en
    // fragmentos se renderizaba troceado.
    const parrafo = [];
    while (
      i < lines.length &&
      lines[i].trim() !== '' &&
      !/^```/.test(lines[i]) &&
      !/^(#{1,4})\s+/.test(lines[i]) &&
      !/^[-*_]{3,}\s*$/.test(lines[i]) &&
      !/^[-*+•·] /.test(lines[i]) &&
      !/^\d+\. /.test(lines[i]) &&
      !/\|/.test(lines[i])
    ) {
      parrafo.push(lines[i]);
      i++;
    }
    if (parrafo.length) {
      html += `<p>${_inlineMd(parrafo.join(' '))}</p>`;
    } else {
      // Línea que abre un bloque pero no encajó arriba (ej. tabla sin
      // separador): emitirla tal cual y avanzar para no colgar el bucle.
      html += `<p>${_inlineMd(raw)}</p>`;
      i++;
    }
  }

  return html;
}

/**
 * Convierte markdown (o HTML parcial del AI) a HTML seguro para el chat.
 * Parsea markdown completo y sanea el resultado con DOMParser + whitelist.
 */
export function markdownToHtml(md) {
  if (!md) return '';
  try {
    const htmlStr = _markdownParse(md);
    const doc = new DOMParser().parseFromString(`<div>${htmlStr}</div>`, 'text/html');
    return _sanitizeChatNode(doc.querySelector('div'));
  } catch {
    return md.replace(/\n/g, '<br>');
  }
}

function _sanitizeChatNode(node) {
  let out = '';
  for (const child of node.childNodes) {
    if (child.nodeType === Node.TEXT_NODE) {
      // Normalizar saltos de línea en texto plano
      out += child.textContent
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/\n/g, '<br>');
    } else if (child.nodeType === Node.ELEMENT_NODE) {
      const tag = child.tagName.toLowerCase();
      if (!_CHAT_ALLOWED.has(tag)) { out += _sanitizeChatNode(child); continue; }
      let attrs = '';
      if (tag === 'span' || tag === 'div' || tag === 'td' || tag === 'th') {
        const cls = child.getAttribute('class');
        if (cls) {
          const safe = cls.split(/\s+/).filter(c => _CHAT_SAFE_CLASSES.has(c)).join(' ');
          if (safe) attrs = ` class="${safe}"`;
        }
      }
      out += `<${tag}${attrs}>${_sanitizeChatNode(child)}</${tag}>`;
    }
  }
  return out;
}

export function buildSparklineSVG(points) {
  if (!points || points.length < 2) return "";
  const W = 280, H = 44, PAD = 4;
  const min = Math.min(...points);
  const max = Math.max(...points);
  const range = max - min || 1;
  const coords = points.map((v, i) => {
    const x = PAD + (i / (points.length - 1)) * (W - PAD * 2);
    const y = H - PAD - ((v - min) / range) * (H - PAD * 2);
    return [x, y];
  });
  const path = coords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c[0].toFixed(1)},${c[1].toFixed(1)}`)
    .join(" ");
  const last = coords[coords.length - 1];
  return `
    <svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">
      <path d="${path}" fill="none" stroke="#c47729" stroke-width="2" stroke-linejoin="round"/>
      <circle cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="3" fill="#84e87a"/>
    </svg>`;
}

// ── Familias tipográficas ──────────────────────────────────────────────────
// Chart.js no lee variables CSS, así que aquí viven los nombres reales. Es el
// único sitio del JS donde se escribe una familia: todo lo demás usa clases CSS.
// Criterio: mono solo para datos numéricos; lo descriptivo, en la de cuerpo.
export const FONT = { body: "DM Sans", mono: "IBM Plex Mono" };
