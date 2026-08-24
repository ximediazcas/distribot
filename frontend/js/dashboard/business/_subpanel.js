/* ── Sub-panel helpers (navegación inline sin modal) ───────────────────────
   Compartido por todos los módulos de business/.
   Cada `area` DOM tiene su propio stack de historial (WeakMap keyed by area).
──────────────────────────────────────────────────────────────────────────── */

import { escHtml } from "../../utils.js";

const _stacks = new WeakMap();

export function pushSubPanel(area, title, renderFn) {
  const stack = _stacks.get(area) ?? [];
  stack.push({ html: area.innerHTML });
  _stacks.set(area, stack);
  area.innerHTML = `
    <div class="subpanel-header">
      <button class="subpanel-back btn-secondary" style="padding:4px 12px;font-size:12px">← Volver</button>
      <span class="subpanel-title">${escHtml(title)}</span>
    </div>
    <div class="subpanel-body" id="subpanelBody"></div>`;
  area.querySelector(".subpanel-back").addEventListener("click", () => popSubPanel(area));
  renderFn(area.querySelector("#subpanelBody"));
}

export function popSubPanel(area) {
  const stack = _stacks.get(area);
  if (!stack?.length) return;
  const prev = stack.pop();
  area.innerHTML = prev.html;
}
