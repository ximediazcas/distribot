/* ── Wizard de onboarding (primera vez sin agente) ───────────────────────── */

let _shown = false;

export function showOnboarding() {
  if (_shown || localStorage.getItem("ob_dismissed")) return;
  _shown = true;
  const el = document.getElementById("onboarding");
  if (el) el.style.display = "flex";
  _goStep(1);
}

function _goStep(step) {
  [1, 2, 3].forEach(n => {
    const panel = document.getElementById(`ob-${n}`);
    const dot   = document.getElementById(`ob-dot-${n}`);
    if (panel) panel.style.display = n === step ? "block" : "none";
    if (dot)   dot.classList.toggle("ob-active", n === step);
  });
}

function _close() {
  const el = document.getElementById("onboarding");
  if (el) el.style.display = "none";
  localStorage.setItem("ob_dismissed", "1");
}

export function initOnboarding() {
  // Event delegation — los botones usan data-ob-go y data-ob-close
  document.getElementById("onboarding")?.addEventListener("click", e => {
    const btn = e.target.closest("[data-ob-go], [data-ob-close]");
    if (!btn) return;
    if (btn.dataset.obClose !== undefined) _close();
    if (btn.dataset.obGo   !== undefined) _goStep(parseInt(btn.dataset.obGo));
  });
}
