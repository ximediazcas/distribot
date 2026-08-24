export const inputStyle = (extra = "") =>
  `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;

export function btnActions(id, tipo) {
  return `<span style="display:inline-flex;gap:4px">
    <button class="mv-edit-btn" data-id="${id}" data-tipo="${tipo}" title="Editar"
      style="padding:2px 7px;font-size:10px;background:var(--surface2);border:1px solid var(--border);border-radius:4px;color:var(--text);cursor:pointer">✏</button>
    <button class="mv-del-btn" data-id="${id}" data-tipo="${tipo}" title="Eliminar"
      style="padding:2px 7px;font-size:10px;background:transparent;border:1px solid var(--red);border-radius:4px;color:var(--red);cursor:pointer">✕</button>
  </span>`;
}

export function tableWithActions(cols, rows, emptyMsg) {
  if (!rows.length) return `<p style="color:var(--text-muted);padding:24px;text-align:center;">${emptyMsg}</p>`;
  const ths = [...cols.map(c => `<th>${c.label}</th>`), "<th></th>"].join("");
  const trs = rows.map(r =>
    `<tr>${cols.map(c => `<td>${r[c.key] ?? "—"}</td>`).join("")}<td>${r._actions}</td></tr>`
  ).join("");
  return `<div class="data-table-wrap"><table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
}
