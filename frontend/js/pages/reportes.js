/* ── Página Reportes (gráficos Chart.js) ─────────────────────────────────── */
import { getPlan, getHeaders } from "../auth.js";
import { API_BASE }            from "../config.js";
import { UPGRADE_URL }         from "../config.js";
import { planAlMenos }         from "../data/planes.js";
import { formatFecha, escHtml, FONT } from "../utils.js";

// Starter incluye reportes diario y mensual, sin filtros. Los filtros por sede
// y categoría empiezan en Comercial. Es lo que promete la grilla de la landing.
const _tieneFiltros = () => planAlMenos(getPlan(), "comercial");

// ── Chart.js está disponible como global desde el CDN ─────────────────────
/* global Chart */

// Paleta de colores — Paper Edition (tema claro único)
const CHART_DEFAULTS = {
  get color()   { return "#334155"; },
  get grid()    { return "rgba(0,0,0,0.07)"; },
  get green()   { return "#c47729"; },
  get red()     { return "#c4392f"; },
  get yellow()  { return "#8c6b0c"; },
  get amber()   { return "#c47729"; },
  get amberBg() { return "rgba(196,119,41,.55)"; },
  get palette() { return ["#c47729","#2a6fdb","#1f7a45","#c4392f","#7a89a3","#0b1f3a"]; },
};

let _charts = {};

function _destroyCharts() {
  Object.values(_charts).forEach(c => c.destroy());
  _charts = {};
}

function _newChart(id, config) {
  const canvas = document.getElementById(id);
  if (!canvas) return;
  _charts[id] = new Chart(canvas, config);
}

// ── Inicialización ────────────────────────────────────────────────────────
export function initReportesControls() {
  document.getElementById("generarReporte").addEventListener("click", generarReporte);
  document.getElementById("reporteTipo").addEventListener("change", () => {
    _adjustDateInputs();
    _toggleExtraFilters();
  });
  _adjustDateInputs();
  _loadExtraFilters();
  _notaFiltrosBloqueados();

}

function _toggleExtraFilters() {
  const tipo  = document.getElementById("reporteTipo").value;
  const sedeEl = document.getElementById("reporteSede");
  const catEl  = document.getElementById("reporteCategoria");
  // Mostrar filtros en reportes diario y mensual; ocultar en "top"
  const show = tipo !== "top" && _tieneFiltros();
  if (sedeEl) sedeEl.style.display = show ? "" : "none";
  if (catEl)  catEl.style.display  = show ? "" : "none";
}

async function _loadExtraFilters() {
  if (!_tieneFiltros()) return;   // sin filtros contratados no hay nada que poblar
  const sedeEl = document.getElementById("reporteSede");
  const catEl  = document.getElementById("reporteCategoria");
  if (!sedeEl || !catEl) return;

  try {
    // Cargar sedes
    const sedesRes = await fetch(`${API_BASE}/sedes`, { headers: getHeaders() });
    if (sedesRes.ok) {
      const body  = await sedesRes.json();
      const sedes = Array.isArray(body) ? body : (body.data || []);
      sedes.forEach(s => {
        const opt = document.createElement("option");
        opt.value       = s.id;
        opt.textContent = s.nombre;
        sedeEl.appendChild(opt);
      });
      if (sedes.length > 0) sedeEl.style.display = "";
    }

    // Cargar categorías desde el stock
    const stockRes = await fetch(`${API_BASE}/stock`, { headers: getHeaders() });
    if (stockRes.ok) {
      const body  = await stockRes.json();
      const rows  = Array.isArray(body) ? body : (body.data || body.stock || []);
      const cats  = [...new Set(rows.map(r => r.categoria).filter(Boolean))].sort();
      cats.forEach(c => {
        const opt = document.createElement("option");
        opt.value       = c;
        opt.textContent = c;
        catEl.appendChild(opt);
      });
      if (cats.length > 0) catEl.style.display = "";
    }
  } catch(e) {
    console.warn("[Reportes filtros]", e.message);
  }
}

function _adjustDateInputs() {
  const tipo    = document.getElementById("reporteTipo").value;
  const inputDe = document.getElementById("reporteFecha");
  const inputHa = document.getElementById("reporteFechaHasta");
  const now     = new Date();

  if (tipo === "mensual") {
    const primer = new Date(now.getFullYear(), now.getMonth(), 1);
    const ultimo = new Date(now.getFullYear(), now.getMonth() + 1, 0);
    if (!inputDe.value) inputDe.value = primer.toISOString().slice(0, 10);
    if (!inputHa.value) inputHa.value = ultimo.toISOString().slice(0, 10);
    inputDe.style.display = "";
    inputHa.style.display = "";
  } else if (tipo === "diario") {
    inputDe.style.display = "";
    inputHa.style.display = "none";
    inputHa.value         = "";
  } else {
    inputDe.style.display = "none";
    inputHa.style.display = "none";
  }
}

async function generarReporte() {
  const tipo       = document.getElementById("reporteTipo").value;
  const fecha      = document.getElementById("reporteFecha").value;
  // Sin filtros contratados no se mandan al backend aunque el DOM los tenga.
  const sedeId     = _tieneFiltros() ? (document.getElementById("reporteSede")?.value      || "") : "";
  const categoria  = _tieneFiltros() ? (document.getElementById("reporteCategoria")?.value || "") : "";
  const out        = document.getElementById("reporteOutput");

  // Helper para construir query string con filtros extra
  const _qs = base => {
    const p = new URLSearchParams(base ? [base] : []);
    if (sedeId)    p.set("sede_id",   sedeId);
    if (categoria) p.set("categoria", categoria);
    const s = p.toString();
    return s ? `?${s}` : "";
  };

  _destroyCharts();
  out.innerHTML = `<div class="empty-state"><div class="empty-text">Generando…</div></div>`;

  try {
    if (tipo === "diario") {
      const base = fecha ? `fecha=${fecha}` : "";
      const res  = await fetch(
        `${API_BASE}/reportes/diario${_qs(base)}`,
        { headers: getHeaders() }
      );
      const data = await res.json();
      out.innerHTML = _renderDiario(data);
      _chartDiario(data);

    } else if (tipo === "mensual") {
      const fechaHasta = document.getElementById("reporteFechaHasta").value;
      let base = "";
      if (fecha && fechaHasta) base = `fecha_desde=${fecha}&fecha_hasta=${fechaHasta}`;
      else if (fecha)          base = `mes=${fecha.slice(0, 7)}`;

      const res  = await fetch(`${API_BASE}/reportes/mensual${_qs(base)}`, { headers: getHeaders() });
      const data = await res.json();
      out.innerHTML = _renderMensual(data);
      _chartMensual(data);

    } else {
      const base = "tipo=salidas&limite=15";
      const res  = await fetch(
        `${API_BASE}/movimientos/top${_qs(base)}`,
        { headers: getHeaders() }
      );
      const data = await res.json();
      out.innerHTML = _renderTop(data);
      _chartTop(data);
    }
  } catch (err) {
    out.innerHTML = `<div class="empty-state"><div class="empty-text">⚠️ ${escHtml(err.message)}</div></div>`;
  }
}

// ── Render helpers ────────────────────────────────────────────────────────
const _fmtSol = v => (v != null && v > 0)
  ? `S/ ${Number(v).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
  : "—";

// Formatea "YYYY-MM" → "MM/YYYY"
const _fmtMes = v => {
  if (!v) return "—";
  const p = String(v).split("-");
  return p.length === 2 ? `${p[1]}/${p[0]}` : formatFecha(v);
};

function _renderDiario(d) {
  const tabla = (rows, color, sign) => rows.length
    ? rows.map(r => `<tr>
        <td>${escHtml(r.nombre)}</td><td>${escHtml(r.categoria)}</td>
        <td><span class="num" style="color:${color}">${sign}${r.cantidad}</span></td>
        <td><span class="num" style="color:${color};font-variant-numeric:lining-nums tabular-nums">${_fmtSol(r.valor_total)}</span></td>
      </tr>`).join("")
    : `<tr><td colspan="4" class="empty-row">Sin movimientos</td></tr>`;

  const top10E  = d.entradas.slice(0, 10);
  const top10S  = d.salidas.slice(0, 10);
  const hasChart = top10E.length > 0 || top10S.length > 0;

  return `
    <div style="margin-bottom:24px;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap">
      <span class="display-figure">${formatFecha(d.fecha)}</span>
      <span class="mono" style="color:var(--green);font-size:13px;font-variant-numeric:lining-nums">+${d.total_entradas} entradas</span>
      ${d.valor_entradas > 0 ? `<span class="mono" style="color:var(--green);font-size:13px;opacity:.75">(${_fmtSol(d.valor_entradas)})</span>` : ""}
      <span style="color:var(--text-muted)">·</span>
      <span class="mono" style="color:var(--red);font-size:13px;font-variant-numeric:lining-nums">-${d.total_salidas} salidas</span>
      ${d.valor_salidas > 0 ? `<span class="mono" style="color:var(--red);font-size:13px;opacity:.75">(${_fmtSol(d.valor_salidas)})</span>` : ""}
    </div>
    ${hasChart ? `
      <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;
                  padding:16px;margin-bottom:24px;max-height:260px">
        <canvas id="chart-diario"></canvas>
      </div>` : ""}
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:24px">
      <div>
        <h3 class="section-title" style="margin-bottom:12px;color:var(--green)">
          ENTRADAS — <span class="mono" style="font-variant-numeric:lining-nums">${d.total_entradas} unidades</span>
        </h3>
        <table class="data-table">
          <thead><tr><th>Producto</th><th>Categoría</th><th>Cant.</th><th>Valor S/</th></tr></thead>
          <tbody>${tabla(d.entradas, "var(--green)", "+")}</tbody>
        </table>
      </div>
      <div>
        <h3 class="section-title" style="margin-bottom:12px;color:var(--red)">
          SALIDAS — <span class="mono" style="font-variant-numeric:lining-nums">${d.total_salidas} unidades</span>
        </h3>
        <table class="data-table">
          <thead><tr><th>Producto</th><th>Categoría</th><th>Cant.</th><th>Valor S/</th></tr></thead>
          <tbody>${tabla(d.salidas, "var(--red)", "-")}</tbody>
        </table>
      </div>
    </div>`;
}

function _renderMensual(d) {
  const tabla = (rows, color) => rows.length
    ? rows.map(r => `<tr>
        <td>${escHtml(r.categoria)}</td>
        <td><span class="num" style="color:${color}">${r.total?.toLocaleString()}</span></td>
        <td><span class="num" style="color:${color};font-variant-numeric:lining-nums tabular-nums">${_fmtSol(r.valor_total)}</span></td>
      </tr>`).join("")
    : `<tr><td colspan="3" class="empty-row">Sin datos</td></tr>`;

  const hasE = d.entradas_por_categoria.length > 0;
  const hasS = d.salidas_por_categoria.length  > 0;

  return `
    <div style="margin-bottom:24px;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap">
      <span class="display-figure">${_fmtMes(d.mes)}</span>
      ${d.valor_entradas > 0 ? `<span class="mono" style="color:var(--green);font-size:13px;opacity:.75">entradas ${_fmtSol(d.valor_entradas)}</span>` : ""}
      ${d.valor_salidas  > 0 ? `<span class="mono" style="color:var(--red);font-size:13px;opacity:.75">salidas ${_fmtSol(d.valor_salidas)}</span>` : ""}
    </div>
    ${(hasE || hasS) ? `
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:24px">
        ${hasE ? `<div style="background:var(--surface2);border:1px solid var(--border);
                    border-radius:10px;padding:16px;max-height:240px;
                    display:flex;align-items:center;justify-content:center">
            <canvas id="chart-mes-entradas"></canvas>
          </div>` : ""}
        ${hasS ? `<div style="background:var(--surface2);border:1px solid var(--border);
                    border-radius:10px;padding:16px;max-height:240px;
                    display:flex;align-items:center;justify-content:center">
            <canvas id="chart-mes-salidas"></canvas>
          </div>` : ""}
      </div>` : ""}
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:24px">
      <div>
        <h3 class="section-title" style="margin-bottom:12px;color:var(--green)">
          ENTRADAS POR CATEGORÍA
        </h3>
        <table class="data-table">
          <thead><tr><th>Categoría</th><th>Unidades</th><th>Valor S/</th></tr></thead>
          <tbody>${tabla(d.entradas_por_categoria, "var(--green)")}</tbody>
        </table>
      </div>
      <div>
        <h3 class="section-title" style="margin-bottom:12px;color:var(--red)">
          SALIDAS POR CATEGORÍA
        </h3>
        <table class="data-table">
          <thead><tr><th>Categoría</th><th>Unidades</th><th>Valor S/</th></tr></thead>
          <tbody>${tabla(d.salidas_por_categoria, "var(--red)")}</tbody>
        </table>
      </div>
    </div>`;
}

function _renderTop(data) {
  return `
    <h3 class="section-title" style="margin-bottom:16px">
      TOP PRODUCTOS MÁS VENDIDOS
    </h3>
    ${data.length ? `
      <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;
                  padding:16px;margin-bottom:24px;max-height:340px">
        <canvas id="chart-top"></canvas>
      </div>` : ""}
    <table class="data-table">
      <thead><tr><th>#</th><th>Producto</th><th>Categoría</th><th>Total vendido</th></tr></thead>
      <tbody>
        ${data.map((r, i) => `<tr>
          <td><span class="num" style="color:var(--text-muted)">${i + 1}</span></td>
          <td>${escHtml(r.nombre)}</td>
          <td>${escHtml(r.categoria)}</td>
          <td><span class="num" style="color:var(--green)">${r.total?.toLocaleString()}</span></td>
        </tr>`).join("")}
      </tbody>
    </table>`;
}

// ── Chart initializers ────────────────────────────────────────────────────
function _chartDiario(d) {
  const top10E = d.entradas.slice(0, 10);
  const top10S = d.salidas.slice(0, 10);
  if (!top10E.length && !top10S.length) return;

  const names = [...new Set([...top10E.map(r => r.nombre), ...top10S.map(r => r.nombre)])].slice(0, 12);
  const eMap  = Object.fromEntries(top10E.map(r => [r.nombre, r.cantidad]));
  const sMap  = Object.fromEntries(top10S.map(r => [r.nombre, r.cantidad]));

  _newChart("chart-diario", {
    type: "bar",
    data: {
      labels: names.map(n => n.length > 18 ? n.slice(0, 16) + "…" : n),
      datasets: [
        { label: "Entradas", data: names.map(n => eMap[n] || 0),
          backgroundColor: CHART_DEFAULTS.amberBg, borderColor: CHART_DEFAULTS.amber, borderWidth: 1 },
        { label: "Salidas",  data: names.map(n => sMap[n] || 0),
          backgroundColor: "rgba(244,112,103,.6)", borderColor: CHART_DEFAULTS.red,   borderWidth: 1 },
      ],
    },
    options: _barOptions(),
  });
}

function _chartMensual(d) {
  const doughnutOpts = title => ({
    responsive: true, maintainAspectRatio: true,
    plugins: {
      legend: {
        position: "bottom",
        labels: { color: CHART_DEFAULTS.color, font: { family: FONT.body, size: 10 }, padding: 10, boxWidth: 12 },
      },
      title: { display: true, text: title, color: CHART_DEFAULTS.color, font: { family: FONT.body, size: 11 } },
    },
  });

  if (d.entradas_por_categoria.length) {
    _newChart("chart-mes-entradas", {
      type: "doughnut",
      data: {
        labels:   d.entradas_por_categoria.map(r => r.categoria),
        datasets: [{ data: d.entradas_por_categoria.map(r => r.total),
                     backgroundColor: CHART_DEFAULTS.palette, borderWidth: 0 }],
      },
      options: doughnutOpts("ENTRADAS"),
    });
  }

  if (d.salidas_por_categoria.length) {
    _newChart("chart-mes-salidas", {
      type: "doughnut",
      data: {
        labels:   d.salidas_por_categoria.map(r => r.categoria),
        datasets: [{ data: d.salidas_por_categoria.map(r => r.total),
                     backgroundColor: CHART_DEFAULTS.palette, borderWidth: 0 }],
      },
      options: doughnutOpts("SALIDAS"),
    });
  }
}

function _chartTop(data) {
  if (!data.length) return;
  const top  = data.slice(0, 12);
  const opts = _barOptions();
  _newChart("chart-top", {
    type: "bar",
    data: {
      labels:   top.map(r => r.nombre.length > 20 ? r.nombre.slice(0, 18) + "…" : r.nombre),
      datasets: [{
        label:           "Unidades vendidas",
        data:            top.map(r => r.total),
        backgroundColor: top.map((_, i) => CHART_DEFAULTS.palette[i % CHART_DEFAULTS.palette.length] + "99"),
        borderColor:     top.map((_, i) => CHART_DEFAULTS.palette[i % CHART_DEFAULTS.palette.length]),
        borderWidth: 1,
      }],
    },
    options: { ...opts, indexAxis: "y" },
  });
}

function _barOptions() {
  return {
    responsive: true,
    maintainAspectRatio: true,
    plugins: {
      legend: { labels: { color: CHART_DEFAULTS.color, font: { family: FONT.body, size: 11 } } },
    },
    scales: {
      x: { ticks: { color: CHART_DEFAULTS.color, font: { size: 10 } }, grid: { color: CHART_DEFAULTS.grid } },
      y: { ticks: { color: CHART_DEFAULTS.color, font: { size: 10 } }, grid: { color: CHART_DEFAULTS.grid } },
    },
  };
}

// ── Aviso de upgrade para los filtros ─────────────────────────────────────
// Antes esto bloqueaba la página entera al plan de entrada, contradiciendo a la
// landing, que le promete a Starter los reportes diario y mensual. Ahora solo
// explica por qué faltan los filtros, que empiezan en Comercial.
function _notaFiltrosBloqueados() {
  if (_tieneFiltros()) return;
  const tipo = document.getElementById("reporteTipo");
  if (!tipo || document.getElementById("reporteFiltrosNota")) return;

  const nota = document.createElement("p");
  nota.id = "reporteFiltrosNota";
  nota.style.cssText = "margin:8px 0 0;font-size:12px;color:var(--text-muted)";
  nota.textContent = "Los filtros por sede y categoría están disponibles desde el plan Comercial. ";

  const link = document.createElement("a");
  link.href = UPGRADE_URL;          // textContent + href: nada de este texto se interpola en HTML
  link.target = "_blank";
  link.rel = "noopener";
  link.style.color = "var(--green)";
  link.textContent = "Mejorar mi plan";

  nota.appendChild(link);
  tipo.parentElement?.appendChild(nota);
}
