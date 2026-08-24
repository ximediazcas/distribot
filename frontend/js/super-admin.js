/**
 * Super-Admin Panel — Gestión centralizada de suscripciones
 */

// ═══════════════════════════════════════════════════════════════════════════════
// HELPERS
// ═══════════════════════════════════════════════════════════════════════════════
const _escapeHtml = str => {
  if (typeof str !== "string") return String(str ?? "");
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
};

// ═══════════════════════════════════════════════════════════════════════════════
// STATE MANAGEMENT
// ═══════════════════════════════════════════════════════════════════════════════

class SuperAdminApp {
    constructor() {
        this.secret = null;
        this.currentTenant = null;
        this.tenants = [];
        this.dashboard = null;
        this.plans = [];

        // Estado del filtro
        this.filterSearch = '';
        this.filterStatus = '';

        this.bindElements();
        this.bindEvents();
        this.showLoginScreen();
    }

    bindElements() {
        // Login
        this.loginScreen = document.getElementById('login-screen');
        this.dashboardScreen = document.getElementById('dashboard-screen');
        this.secretInput = document.getElementById('secret-input');
        this.loginBtn = document.getElementById('login-btn');
        this.loginError = document.getElementById('login-error');

        // Dashboard
        this.mrrValue = document.getElementById('mrr-value');
        this.arrValue = document.getElementById('arr-value');
        this.activosValue = document.getElementById('activos-value');
        this.vencidosValue = document.getElementById('vencidos-value');
        this.suspendidosValue = document.getElementById('suspendidos-value');
        this.alertsList = document.getElementById('alerts-list');
        this.tenantGrid = document.getElementById('tenant-grid');
        this.detailPanel = document.getElementById('tenant-detail-panel');

        // Detail
        this.closeDetailBtn = document.getElementById('close-detail-btn');
        this.logoutBtn = document.getElementById('logout-btn');

        // Tabs
        this.tabBtns = document.querySelectorAll('.tab-btn');
        this.tabContents = document.querySelectorAll('.tab-content');

        // Forms
        this.planSelect = document.getElementById('plan-select');
        this.precioInput = document.getElementById('precio-input');
        this.cicloSelect = document.getElementById('ciclo-select');
        this.notasInput = document.getElementById('notas-input');

        // Buttons
        this.saveSubscriptionBtn = document.getElementById('save-subscription-btn');
        this.suspendBtn = document.getElementById('suspend-btn');
        this.activateBtn = document.getElementById('activate-btn');

        // Filter bar
        this.filterSearchEl = document.getElementById('filter-search');
        this.filterChips = document.querySelectorAll('.filter-chip');
        this.filterCount = document.getElementById('filter-count');

        // Toast
        this.toast = document.getElementById('sa-toast');
        this._toastTimer = null;

        // Modal
        this.modal = document.getElementById('sa-modal');
        this.modalTitle = document.getElementById('sa-modal-title');
        this.modalBody = document.getElementById('sa-modal-body');
        this.modalConfirm = document.getElementById('sa-modal-confirm');
        this.modalCancel = document.getElementById('sa-modal-cancel');
        this._modalResolve = null;
    }

    bindEvents() {
        this.loginBtn.addEventListener('click', () => this.handleLogin());
        this.secretInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.handleLogin();
        });

        this.closeDetailBtn.addEventListener('click', () => this.closeDetail());
        this.logoutBtn.addEventListener('click', () => this.handleLogout());

        this.tabBtns.forEach(btn => {
            btn.addEventListener('click', (e) => this.switchTab(e.target.dataset.tab));
        });

        this.saveSubscriptionBtn.addEventListener('click', () => this.saveSubscription());
        this.suspendBtn.addEventListener('click', () => this.suspendTenant());
        this.activateBtn.addEventListener('click', () => this.activateTenant());

        // Filter bar
        this.filterSearchEl.addEventListener('input', () => {
            this.filterSearch = this.filterSearchEl.value.toLowerCase().trim();
            this.renderTenants();
        });

        this.filterChips.forEach(chip => {
            chip.addEventListener('click', () => {
                this.filterStatus = chip.dataset.status;
                this.filterChips.forEach(c => c.classList.remove('is-active'));
                chip.classList.add('is-active');
                this.renderTenants();
            });
        });

        // Métrica "Vencidas" enlaza al filtro
        const metricVencidos = document.getElementById('metric-vencidos');
        if (metricVencidos) {
            metricVencidos.addEventListener('click', () => {
                this.filterStatus = 'vencido';
                this.filterChips.forEach(c => {
                    c.classList.toggle('is-active', c.dataset.status === 'vencido');
                });
                this.renderTenants();
                // Scroll a la lista de tenants
                document.querySelector('.tenants-panel').scrollIntoView({ behavior: 'smooth' });
            });
        }

        // Modal
        this.modalCancel.addEventListener('click', () => this._resolveModal(false));
        this.modalConfirm.addEventListener('click', () => this._resolveModal(true));
        this.modal.addEventListener('click', (e) => {
            if (e.target === this.modal) this._resolveModal(false);
        });
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // TOAST
    // ═══════════════════════════════════════════════════════════════════════════════

    showToast(msg, type = 'default') {
        this.toast.innerHTML = msg;
        if (type === 'ok') {
            this.toast.style.background = 'var(--ok)';
        } else if (type === 'warn') {
            this.toast.style.background = 'var(--warn)';
        } else {
            this.toast.style.background = 'var(--ink)';
        }
        this.toast.classList.add('show');
        clearTimeout(this._toastTimer);
        this._toastTimer = setTimeout(() => this.toast.classList.remove('show'), 3500);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // MODAL DE CONFIRMACIÓN
    // ═══════════════════════════════════════════════════════════════════════════════

    confirm(title, body) {
        this.modalTitle.textContent = title;
        this.modalBody.textContent = body;
        this.modal.style.display = 'flex';
        return new Promise(resolve => { this._modalResolve = resolve; });
    }

    _resolveModal(result) {
        this.modal.style.display = 'none';
        if (this._modalResolve) {
            this._modalResolve(result);
            this._modalResolve = null;
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // AUTH
    // ═══════════════════════════════════════════════════════════════════════════════

    handleLogin() {
        const secret = this.secretInput.value.trim();
        if (!secret) {
            this.showLoginError('Ingresa la clave');
            return;
        }
        this.secret = secret;
        this.loadDashboard();
    }

    handleLogout() {
        this.secret = null;
        this.currentTenant = null;
        this.showLoginScreen();
        this.secretInput.value = '';
    }

    showLoginScreen() {
        this.loginScreen.style.display = 'flex';
        this.dashboardScreen.style.display = 'none';
    }

    showLoginError(msg) {
        this.loginError.textContent = msg;
        this.loginError.style.display = 'block';
        setTimeout(() => {
            this.loginError.style.display = 'none';
        }, 5000);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // API CALLS
    // ═══════════════════════════════════════════════════════════════════════════════

    async apiCall(endpoint, options = {}) {
        const url = new URL(endpoint, window.location.origin);
        url.searchParams.set('secret', this.secret);

        const config = {
            method: options.method || 'GET',
            headers: {
                'Content-Type': 'application/json',
                ...options.headers,
            },
        };

        if (options.body) {
            config.body = typeof options.body === 'string' ? options.body : JSON.stringify(options.body);
        }

        try {
            const res = await fetch(url.toString(), config);
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
            return data;
        } catch (err) {
            console.error('API Error:', err);
            throw err;
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // DASHBOARD LOAD
    // ═══════════════════════════════════════════════════════════════════════════════

    async loadDashboard() {
        try {
            const dashRes = await this.apiCall('/api/super-admin/dashboard');
            this.dashboard = dashRes.data;
            this.renderMetrics();

            const plansRes = await this.apiCall('/api/super-admin/plans');
            this.plans = plansRes.data;
            this.populatePlanSelect();

            const tenantsRes = await this.apiCall('/api/super-admin/tenants');
            this.tenants = tenantsRes.data;
            this.renderTenants();

            this.loginScreen.style.display = 'none';
            this.dashboardScreen.style.display = 'flex';
        } catch (err) {
            console.error('Dashboard load error:', err);
            this.showLoginError('Contraseña incorrecta o error en servidor');
        }
    }

    renderMetrics() {
        const d = this.dashboard;
        this.mrrValue.textContent = `S/ ${d.mrr.toFixed(2)}`;
        this.arrValue.textContent = `S/ ${d.arr.toFixed(2)}`;
        this.activosValue.textContent = d.resumen_estado.activos;
        this.vencidosValue.textContent = d.resumen_estado.vencidos;
        this.suspendidosValue.textContent = d.resumen_estado.suspendidos;

        // Alerts
        this.alertsList.innerHTML = '';
        if (d.proximos_a_vencer && d.proximos_a_vencer.length > 0) {
            d.proximos_a_vencer.forEach(t => {
                const el = document.createElement('div');
                el.className = 'alert-item';
                el.innerHTML = `
                    <strong>${_escapeHtml(t.nombre)}</strong>
                    Plan: ${_escapeHtml(t.plan)} · Vence en <strong>${t.dias_restantes} días</strong>
                `;
                this.alertsList.appendChild(el);
            });
        } else {
            this.alertsList.innerHTML = '<p style="color:var(--ink-mute);font-size:13px">Sin clientes próximos a vencer</p>';
        }
    }

    populatePlanSelect() {
        this.planSelect.innerHTML = '';
        this.plans.forEach(p => {
            const opt = document.createElement('option');
            opt.value = p.id;
            opt.textContent = `${p.nombre} (S/ ${p.precio_mes})`;
            this.planSelect.appendChild(opt);
        });
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // RENDER TENANTS CON FILTRO
    // ═══════════════════════════════════════════════════════════════════════════════

    renderTenants() {
        const filtered = this.tenants.filter(t => {
            const matchSearch = !this.filterSearch ||
                t.nombre.toLowerCase().includes(this.filterSearch) ||
                t.tenant_id.toLowerCase().includes(this.filterSearch);
            const matchStatus = !this.filterStatus || t.estado === this.filterStatus;
            return matchSearch && matchStatus;
        });

        this.filterCount.textContent = filtered.length !== this.tenants.length
            ? `${filtered.length} de ${this.tenants.length}`
            : `${this.tenants.length} empresas`;

        this.tenantGrid.innerHTML = '';

        if (filtered.length === 0) {
            const empty = document.createElement('div');
            empty.className = 'empty-state';
            empty.innerHTML = `
                <div class="empty-state-icon">◎</div>
                <div class="empty-state-title">Sin resultados</div>
                <div class="empty-state-sub">Ajusta los filtros para ver empresas</div>
            `;
            this.tenantGrid.appendChild(empty);
            return;
        }

        filtered.forEach(t => {
            const card = document.createElement('div');
            card.className = 'tenant-card';
            card.innerHTML = `
                <div class="tenant-card-header">
                    <div>
                        <div class="tenant-card-name">${_escapeHtml(t.nombre)}</div>
                        <div class="tenant-card-id">${_escapeHtml(t.tenant_id)}</div>
                    </div>
                    <span class="badge ${this._estadoBadgeClass(t.estado)}">${_escapeHtml(this.translateStatus(t.estado))}</span>
                </div>
                <div class="tenant-card-body">
                    <div class="tenant-card-item">
                        <span class="tenant-card-label">Plan</span>
                        <span class="tenant-card-value">${_escapeHtml(t.plan_nombre)}</span>
                    </div>
                    <div class="tenant-card-item">
                        <span class="tenant-card-label">MRR</span>
                        <span class="tenant-card-value">S/ ${t.mrr.toFixed(2)}</span>
                    </div>
                    <div class="tenant-card-item">
                        <span class="tenant-card-label">Uso IA</span>
                        <span class="tenant-card-value">${t.pct_uso}%</span>
                    </div>
                </div>
            `;
            card.addEventListener('click', () => this.showDetail(t.tenant_id));
            this.tenantGrid.appendChild(card);
        });
    }

    _estadoBadgeClass(estado) {
        const map = {
            activo: 'badge-ok',
            trial: 'badge-accent',
            vencido: 'badge-warn',
            suspendido: 'badge-warn',
        };
        return map[estado] || '';
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // DETAIL PANEL
    // ═══════════════════════════════════════════════════════════════════════════════

    async showDetail(tenantId) {
        try {
            const res = await this.apiCall(`/api/super-admin/tenants/${tenantId}`);
            const detail = res.data;
            this.currentTenant = detail;

            // Header
            document.getElementById('detail-tenant-name').textContent = detail.nombre;
            document.getElementById('detail-tenant-id').textContent = detail.tenant_id;

            // Info tab
            document.getElementById('detail-activo').textContent = detail.activo ? 'Activo' : 'Inactivo';
            document.getElementById('detail-plan-name').textContent = detail.plan.nombre;
            document.getElementById('detail-usuarios').textContent = detail.usuarios_activos;
            document.getElementById('detail-sedes').textContent = detail.sedes_activas;

            // Subscription tab
            this.planSelect.value = detail.plan.id;
            this.precioInput.value = detail.suscripcion.precio_pactado || detail.plan.precio;
            this.cicloSelect.value = detail.suscripcion.ciclo;
            this.notasInput.value = detail.suscripcion.notas || '';

            const renovDate = new Date(detail.suscripcion.fecha_renovacion);
            document.getElementById('detail-renovacion').textContent = renovDate.toLocaleDateString('es-PE');
            document.getElementById('detail-estado').textContent = this.translateStatus(detail.suscripcion.estado);

            // Consumption tab
            this.renderConsumption(detail);

            // Add-ons tab
            this.renderAddons(detail);

            // Show panel
            this.detailPanel.style.display = 'flex';
            this.switchTab('info');
        } catch (err) {
            console.error('Error loading detail:', err);
            this.showToast('Error al cargar el detalle', 'warn');
        }
    }

    closeDetail() {
        this.detailPanel.style.display = 'none';
        this.currentTenant = null;
    }

    switchTab(tabName) {
        this.tabBtns.forEach(btn => btn.classList.remove('active'));
        this.tabContents.forEach(el => el.classList.remove('active'));

        document.querySelector(`.tab-btn[data-tab="${tabName}"]`).classList.add('active');
        document.getElementById(`tab-${tabName}`).classList.add('active');
    }

    renderConsumption(detail) {
        const limit = detail.consumo.consultas_limite;
        const used = detail.consumo.consultas_usadas;
        const pct = limit ? (used / limit * 100).toFixed(1) : 0;

        const fill = document.querySelector('#tab-consumption .consumption-fill');
        if (fill) fill.style.width = pct + '%';

        const text = limit
            ? `${used} / ${limit} (${pct}%)`
            : `${used} / Ilimitado`;
        document.getElementById('consumption-text').textContent = text;

        const chart = document.getElementById('consumption-chart');
        if (detail.consumo_ultimos_3_meses && detail.consumo_ultimos_3_meses.length > 0) {
            const maxC = Math.max(...detail.consumo_ultimos_3_meses.map(d => d.consultas), 1);
            const bars = detail.consumo_ultimos_3_meses.map(d => {
                const h = Math.round((d.consultas / maxC) * 100);
                return `
                    <div style="display:flex;flex-direction:column;align-items:center;flex:1;gap:6px">
                        <div style="width:100%;background:var(--amber-wash);border-radius:4px 4px 0 0;
                                    height:${h * 1.4}px;min-height:4px;
                                    background:linear-gradient(180deg,var(--amber),var(--amber-deep))"></div>
                        <small class="mono" style="font-size:10px;color:var(--ink-mute)">${_escapeHtml(d.fecha.substring(5))}</small>
                    </div>
                `;
            }).join('');
            chart.innerHTML = `<div style="display:flex;align-items:flex-end;gap:8px;width:100%;height:100%">${bars}</div>`;
        } else {
            chart.innerHTML = '<p style="color:var(--ink-mute);font-size:13px">Sin datos de consumo</p>';
        }
    }

    renderAddons(detail) {
        const list = document.getElementById('addons-list');
        list.innerHTML = '';

        if (!detail.addons || detail.addons.length === 0) {
            list.innerHTML = '<p style="color:var(--ink-mute);font-size:13px">Sin add-ons configurados</p>';
            return;
        }

        detail.addons.forEach(addon => {
            const el = document.createElement('div');
            el.className = 'addon-item';
            el.innerHTML = `
                <div class="addon-code">${_escapeHtml(addon.code)}</div>
                <div class="addon-meta">
                    S/ ${addon.precio_mes}${addon.limite_mes ? ` · Límite: ${_escapeHtml(addon.limite_mes.toString())}` : ' · Ilimitado'}
                    ${addon.activo ? '<span class="badge badge-ok" style="margin-left:8px">Activo</span>' : '<span class="badge badge-warn" style="margin-left:8px">Inactivo</span>'}
                </div>
            `;
            list.appendChild(el);
        });
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ACTIONS
    // ═══════════════════════════════════════════════════════════════════════════════

    async saveSubscription() {
        if (!this.currentTenant) return;

        const planId = this.planSelect.value;
        const precio = parseFloat(this.precioInput.value);
        const ciclo = this.cicloSelect.value;
        const notas = this.notasInput.value;

        try {
            await this.apiCall(
                `/api/super-admin/tenants/${this.currentTenant.tenant_id}/subscription`,
                {
                    method: 'POST',
                    body: JSON.stringify({ plan_id: planId, ciclo, precio_pactado: precio, notas }),
                }
            );
            this.showToast('<strong>Listo</strong> — Suscripción guardada', 'ok');
            await this.loadDashboard();
            await this.showDetail(this.currentTenant.tenant_id);
        } catch (err) {
            this.showToast('Error guardando suscripción', 'warn');
        }
    }

    async suspendTenant() {
        if (!this.currentTenant) return;

        const ok = await this.confirm(
            'Suspender suscripción',
            `¿Suspender la suscripción de ${this.currentTenant.nombre}? El cliente perderá acceso hasta que se reactive.`
        );
        if (!ok) return;

        try {
            await this.apiCall(
                `/api/super-admin/tenants/${this.currentTenant.tenant_id}/subscription/suspend`,
                {
                    method: 'PATCH',
                    body: JSON.stringify({ reason: 'Suspendido por super-admin' }),
                }
            );
            this.showToast('<strong>Suspendida</strong> — Suscripción desactivada', 'warn');
            await this.loadDashboard();
            await this.showDetail(this.currentTenant.tenant_id);
        } catch (err) {
            this.showToast('Error al suspender', 'warn');
        }
    }

    async activateTenant() {
        if (!this.currentTenant) return;

        try {
            await this.apiCall(
                `/api/super-admin/tenants/${this.currentTenant.tenant_id}/subscription/activate`,
                { method: 'PATCH' }
            );
            this.showToast('<strong>Activada</strong> — Suscripción reactivada', 'ok');
            await this.loadDashboard();
            await this.showDetail(this.currentTenant.tenant_id);
        } catch (err) {
            this.showToast('Error al activar', 'warn');
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // HELPERS
    // ═══════════════════════════════════════════════════════════════════════════════

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    translateStatus(status) {
        const map = {
            'activo':           'Activo',
            'trial':            'Trial',
            'vencido':          'Vencido',
            'suspendido':       'Suspendido',
            'sin_suscripcion':  'Sin suscripción',
        };
        return map[status] || status;
    }
}

// ═══════════════════════════════════════════════════════════════════════════════
// INIT
// ═══════════════════════════════════════════════════════════════════════════════

document.addEventListener('DOMContentLoaded', () => {
    window.app = new SuperAdminApp();
});
