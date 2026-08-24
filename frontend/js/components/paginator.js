/**
 * Componente reutilizable de paginación.
 * Uso: attachPaginator(container, { onPageChange, total, page, perPage })
 */

export function attachPaginator(container, { onPageChange, total, page, perPage }) {
  const pages = Math.ceil(total / perPage);
  if (pages <= 1) return; // No mostrar si hay solo una página

  const paginationDiv = document.createElement("div");
  paginationDiv.className = "pagination-container";
  paginationDiv.style.cssText = `
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 8px;
    margin-top: 20px;
    padding: 12px 0;
    border-top: 1px solid #e0e0e0;
  `;

  // Botón anterior
  const prevBtn = document.createElement("button");
  prevBtn.textContent = "‹";
  prevBtn.disabled = page === 1;
  prevBtn.style.cssText = `
    padding: 6px 10px;
    cursor: ${page === 1 ? "not-allowed" : "pointer"};
    opacity: ${page === 1 ? "0.5" : "1"};
    border: 1px solid #ccc;
    background: white;
    border-radius: 4px;
  `;
  prevBtn.addEventListener("click", () => {
    if (page > 1) onPageChange(page - 1);
  });
  paginationDiv.appendChild(prevBtn);

  // Números de página (máximo 7 botones)
  const start = Math.max(1, page - 3);
  const end = Math.min(pages, page + 3);

  if (start > 1) {
    const firstBtn = createPageBtn(1, page, onPageChange);
    paginationDiv.appendChild(firstBtn);

    if (start > 2) {
      const dots = document.createElement("span");
      dots.textContent = "...";
      dots.style.cssText = "padding: 0 4px;";
      paginationDiv.appendChild(dots);
    }
  }

  for (let i = start; i <= end; i++) {
    const btn = createPageBtn(i, page, onPageChange);
    paginationDiv.appendChild(btn);
  }

  if (end < pages) {
    if (end < pages - 1) {
      const dots = document.createElement("span");
      dots.textContent = "...";
      dots.style.cssText = "padding: 0 4px;";
      paginationDiv.appendChild(dots);
    }

    const lastBtn = createPageBtn(pages, page, onPageChange);
    paginationDiv.appendChild(lastBtn);
  }

  // Botón siguiente
  const nextBtn = document.createElement("button");
  nextBtn.textContent = "›";
  nextBtn.disabled = page === pages;
  nextBtn.style.cssText = `
    padding: 6px 10px;
    cursor: ${page === pages ? "not-allowed" : "pointer"};
    opacity: ${page === pages ? "0.5" : "1"};
    border: 1px solid #ccc;
    background: white;
    border-radius: 4px;
  `;
  nextBtn.addEventListener("click", () => {
    if (page < pages) onPageChange(page + 1);
  });
  paginationDiv.appendChild(nextBtn);

  // Info de página
  const info = document.createElement("span");
  info.textContent = `Página ${page} de ${pages}`;
  info.style.cssText = "padding: 0 12px; font-size: 12px; color: #666;";
  paginationDiv.appendChild(info);

  container.innerHTML = "";
  container.appendChild(paginationDiv);
}

function createPageBtn(pageNum, currentPage, onPageChange) {
  const btn = document.createElement("button");
  btn.textContent = pageNum;
  btn.style.cssText = `
    padding: 6px 10px;
    border: 1px solid #ccc;
    background: ${pageNum === currentPage ? "#0066cc" : "white"};
    color: ${pageNum === currentPage ? "white" : "black"};
    border-radius: 4px;
    cursor: pointer;
    min-width: 36px;
  `;
  btn.addEventListener("click", () => onPageChange(pageNum));
  return btn;
}
