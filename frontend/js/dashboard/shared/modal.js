/**
 * Helper compartido para crear modales overlay
 * Encapsula el patrón repetido de crear/cerrar modales
 */

export function createModal(innerHtml, { onClose } = {}) {
  const m = document.createElement("div");
  m.className = "modal-overlay";
  m.innerHTML = `<div class="modal-box">${innerHtml}</div>`;

  let _md = false;
  m.addEventListener("mousedown", e => { _md = (e.target === m); });
  m.addEventListener("click", e => {
    if (e.target === m && _md) {
      onClose?.();
      m.remove();
    }
  });

  m.querySelector(".modal-box").addEventListener("mousedown", e => e.stopPropagation());

  document.body.appendChild(m);
  return m;
}
