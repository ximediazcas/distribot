/* ── Sidebar, navegación entre páginas y toggle ──────────────────────────── */

export function initSidebar() {
  const sidebar = document.getElementById("sidebar");
  const main    = document.getElementById("main");

  document.getElementById("menuBtn").addEventListener("click", () => {
    if (window.innerWidth <= 768) sidebar.classList.toggle("visible");
    else { sidebar.classList.toggle("hidden"); main.classList.toggle("full"); }
  });

  document.getElementById("sidebarToggle").addEventListener("click", () => {
    if (window.innerWidth <= 768) sidebar.classList.remove("visible");
    else { sidebar.classList.add("hidden"); main.classList.add("full"); }
  });
}

export function initNav() {
  const items  = document.querySelectorAll(".nav-item");
  const titles = {
    chat: "Chat IA", stock: "Stock", entradas: "Entradas",
    salidas: "Salidas", transferencias: "Transferencias", lotes: "Lotes",
    reportes: "Reportes", historial: "Historial",
  };

  items.forEach(item => {
    item.addEventListener("click", e => {
      e.preventDefault();
      const page = item.dataset.page;

      items.forEach(i => i.classList.remove("active"));
      item.classList.add("active");
      document.getElementById("topbarTitle").textContent = titles[page] || page;
      activatePage(page);

      if (window.innerWidth <= 768) {
        document.getElementById("sidebar").classList.remove("visible");
      }
    });
  });
}

export function activatePage(name) {
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  const target = document.getElementById(`page-${name}`);
  if (target) target.classList.add("active");

  // Notificar a otros módulos del cambio de página
  document.dispatchEvent(new CustomEvent("app:page-change", { detail: { page: name } }));
}

// El banner que bloqueaba Reportes al plan de entrada vivía aquí. Se eliminó:
// Starter sí tiene reportes diario y mensual según la grilla, y lo único que no
// tiene son los filtros. Ese aviso ahora lo pinta reportes.js junto a ellos.
