/** @odoo-module **/

import { Component, onWillStart, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";

const ROLES = {
    management: "Management",
    project_manager: "Project Manager",
    engineer: "Engineering",
    inspector: "Senior Inspector",
    technician: "Installation",
    sales: "Sales",
    user: "Operations",
};

const STAGE_COLOR_MAP = {
    installation: "#3d5a80",
    testing: "#c47b2b",
    handover: "#714B67",
    warranty: "#0c7a72",
    no_agreement: "#b02a37",
};
const STAGE_COLORS = ["#3d5a80", "#c47b2b", "#714B67", "#0c7a72", "#017e84", "#198754", "#6f42c1"];
const SCHEDULE_COLORS = {
    delayed: "#dc3545",
    on_time: "#198754",
    contract: "#4e95da",
    others: "#ffc107",
    warranty: "#6f42c1",
};
const TEAL = "#714B67";
const BLUE = "#017e84";
const INK = "#212529";
const MUTED = "#6c757d";
const GRID = "#e9ecef";

const DATE_PRESETS = [
    { key: "1m", label: "1M", months: 1 },
    { key: "3m", label: "3M", months: 3 },
    { key: "6m", label: "6M", months: 6 },
    { key: "ytd", label: "YTD", ytd: true },
    { key: "1y", label: "1Y", months: 12 },
];

export class TeimDashboard extends Component {
    static template = "teim.TeimDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.statusRef = useRef("statusChart");
        this.scheduleRef = useRef("scheduleChart");
        this.trendRef = useRef("trendChart");
        this.serviceRef = useRef("serviceChart");
        this.serviceTypeRef = useRef("serviceTypeChart");
        this.installationRef = useRef("installationChart");
        this.expiryRef = useRef("expiryChart");
        this.attentionRef = useRef("attentionChart");
        this.financeRef = useRef("financeChart");
        this.managerRef = useRef("managerChart");
        this.charts = {};
        this.state = useState({
            loading: true,
            refreshing: false,
            error: false,
            data: null,
            projects: { records: [], total: 0, offset: 0, limit: 8 },
            projectsLoading: false,
            dateFrom: "",
            dateTo: "",
            datePreset: "6m",
            companyId: "",
            projectSearch: "",
            projectStage: "",
            projectOrder: "create_date desc",
            chartToken: 0,
        });

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            await this.load(true);
        });

        useEffect(
            () => {
                this.renderCharts();
                return () => this.destroyCharts();
            },
            () => [this.state.chartToken]
        );
    }

    get greeting() {
        const hour = new Date().getHours();
        const part = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
        const name = this.state.data?.meta.user_name || "";
        return name ? `${part}, ${name}` : part;
    }

    get roleLabel() {
        return ROLES[this.state.data?.meta.role] || ROLES.user;
    }

    get datePresets() {
        return DATE_PRESETS;
    }

    sortIcon(key) {
        if (this.state.projectOrder === key) {
            return "fa-sort-asc";
        }
        if (this.state.projectOrder === `${key} desc`) {
            return "fa-sort-desc";
        }
        return "fa-sort";
    }

    isSorted(key) {
        return this.state.projectOrder === key || this.state.projectOrder === `${key} desc`;
    }

    get projectPage() {
        const { offset, limit, total } = this.state.projects;
        if (!total) {
            return "0";
        }
        const start = offset + 1;
        const end = Math.min(offset + limit, total);
        return `${start}–${end} of ${total}`;
    }

    formatDate(value) {
        if (!value) {
            return "";
        }
        const date = new Date(`${value}T00:00:00`);
        if (Number.isNaN(date.getTime())) {
            return value;
        }
        return date.toLocaleDateString(undefined, {
            day: "numeric",
            month: "short",
            year: "numeric",
        });
    }

    normalizeDashboard(data) {
        data.schedule = Array.isArray(data.schedule) ? data.schedule : [];
        data.units = data.units || { total: 0, multi_unit_projects: 0, stages: [] };
        data.units.stages = Array.isArray(data.units.stages) ? data.units.stages : [];
        if (data.service) {
            data.service.by_state = Array.isArray(data.service.by_state) ? data.service.by_state : [];
            data.service.requests = Array.isArray(data.service.requests) ? data.service.requests : [];
        }
        const maintenance = data.maintenance;
        if (!maintenance) {
            return;
        }
        maintenance.warranty_expiring = this.asWindowList(maintenance.warranty_expiring);
        maintenance.contract_expiring = this.asWindowList(maintenance.contract_expiring);
        maintenance.cards = Array.isArray(maintenance.cards) ? maintenance.cards : [];
    }

    asWindowList(value) {
        if (Array.isArray(value)) {
            return value;
        }
        if (value && typeof value === "object") {
            return Object.keys(value).map((key) => ({
                key,
                label: key,
                count: value[key],
                domain: [],
                title: key,
            }));
        }
        return [];
    }

    hasStatusChart() {
        return (this.state.data?.lifecycle || []).some((stage) => stage.count > 0);
    }

    hasScheduleChart() {
        return (this.state.data?.schedule || []).some((slice) => slice.count > 0);
    }

    hasTrendChart() {
        const trends = this.state.data?.trends;
        if (!trends) {
            return false;
        }
        return trends.created.some((value) => value) || trends.completed.some((value) => value);
    }

    clampPercent(value) {
        const number = Number(value) || 0;
        return Math.max(0, Math.min(100, number));
    }

    hasServiceChart() {
        return (this.state.data?.service?.by_state || []).some((row) => row.count > 0);
    }

    hasServiceTypeChart() {
        return (this.state.data?.service?.by_type || []).some((row) => row.count > 0);
    }

    hasInstallationChart() {
        return (this.state.data?.installation?.groups || []).some((g) => g.total > 0);
    }

    hasExpiryChart() {
        const m = this.state.data?.maintenance;
        if (!m) {
            return false;
        }
        return (m.warranty_expiring || []).some((w) => w.count > 0)
            || (m.contract_expiring || []).some((w) => w.count > 0);
    }

    hasAttentionChart() {
        return (this.state.data?.attention || []).length > 0;
    }

    hasFinanceChart() {
        const f = this.state.data?.finance;
        if (!f) {
            return false;
        }
        return Boolean(f.contract_raw || f.invoiced_raw || f.cost_raw || f.profit_raw);
    }

    hasManagerChart() {
        return (this.state.data?.finance?.managers || []).length > 0;
    }

    async load(initial = false) {
        if (initial || !this.state.data) {
            this.state.loading = true;
        } else {
            this.state.refreshing = true;
        }
        this.state.error = false;
        try {
            const kwargs = this.filterKwargs();
            const [data, projects] = await Promise.all([
                this.orm.call("teim.elevator.project", "get_teim_dashboard_data", [], kwargs),
                this.fetchProjects(0),
            ]);
            this.normalizeDashboard(data);
            this.state.data = data;
            this.state.projects = projects;
            this.state.dateFrom = data.meta.date_from;
            this.state.dateTo = data.meta.date_to;
            this.state.chartToken += 1;
        } catch {
            this.state.error = !this.state.data;
            this.notification.add("The dashboard could not be loaded.", { type: "danger" });
        }
        this.state.loading = false;
        this.state.refreshing = false;
    }

    filterKwargs() {
        return {
            date_from: this.state.dateFrom || false,
            date_to: this.state.dateTo || false,
            company_id: this.state.companyId ? parseInt(this.state.companyId, 10) : false,
        };
    }

    async fetchProjects(offset = this.state.projects.offset) {
        return this.orm.call("teim.elevator.project", "get_teim_dashboard_projects", [], {
            search: this.state.projectSearch,
            order: this.state.projectOrder,
            offset,
            limit: 8,
            company_id: this.state.companyId ? parseInt(this.state.companyId, 10) : false,
            stage: this.state.projectStage || false,
        });
    }

    async filterProjectStage(stage) {
        this.state.projectStage = stage || "";
        await this.reloadProjects(0);
    }

    async reloadProjects(offset = 0) {
        this.state.projectsLoading = true;
        try {
            this.state.projects = await this.fetchProjects(offset);
        } catch {
            this.notification.add("Projects could not be loaded.", { type: "danger" });
        }
        this.state.projectsLoading = false;
    }

    async applyFilters() {
        this.state.datePreset = "";
        await this.load(false);
    }

    async applyDatePreset(preset) {
        const todayStr = this.state.data?.meta?.today;
        const base = todayStr ? new Date(`${todayStr}T00:00:00`) : new Date();
        const toDate = new Date(base.getTime());
        let fromDate;
        if (preset.ytd) {
            fromDate = new Date(toDate.getFullYear(), 0, 1);
        } else {
            fromDate = new Date(toDate.getFullYear(), toDate.getMonth() - preset.months, toDate.getDate());
        }
        const pad = (n) => String(n).padStart(2, "0");
        const fmt = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
        this.state.dateFrom = fmt(fromDate);
        this.state.dateTo = fmt(toDate);
        this.state.datePreset = preset.key;
        await this.load(false);
    }

    async clearProjectSearch() {
        this.state.projectSearch = "";
        await this.reloadProjects(0);
    }

    onSearchKeydown(event) {
        if (event.key === "Enter") {
            this.reloadProjects(0);
        }
    }

    async toggleSort(key) {
        const current = this.state.projectOrder;
        this.state.projectOrder = current === key ? `${key} desc` : key;
        if (current === `${key} desc`) {
            this.state.projectOrder = key;
        }
        await this.reloadProjects(0);
    }

    async previousPage() {
        const next = Math.max(this.state.projects.offset - this.state.projects.limit, 0);
        await this.reloadProjects(next);
    }

    async nextPage() {
        const { offset, limit, total } = this.state.projects;
        if (offset + limit >= total) {
            return;
        }
        await this.reloadProjects(offset + limit);
    }

    openList(model, domain, title) {
        const meta = this.state.data?.meta || {};
        const views = model === "teim.elevator.project"
            ? [
                [meta.project_list_view_id || false, "list"],
                [meta.project_form_view_id || false, "form"],
            ]
            : [[false, "list"], [false, "form"]];
        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: model,
            views,
            domain: domain || [],
        });
    }

    openForm(model, resId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: resId,
            views: [[false, "form"]],
        });
    }

    openKpi(kpi) {
        this.openList(kpi.model, kpi.domain, kpi.title);
    }

    openStage(stage) {
        this.openList("teim.elevator.project", stage.domain, stage.label);
    }

    openDelayed(stage) {
        const domain = (stage.domain || []).concat([["is_delayed", "=", true]]);
        this.openList("teim.elevator.project", domain, `${stage.label} delayed`);
    }

    openInstall(group) {
        this.openList(group.model, group.domain, group.label);
    }

    openAttention(item) {
        if (item.res_id) {
            this.openForm(item.model, item.res_id);
            return;
        }
        this.openList(item.model, item.domain, item.title);
    }

    openProject(project) {
        this.openForm("teim.elevator.project", project.id);
    }

    openMaintenance(card) {
        this.openList(card.model, card.domain, card.title);
    }

    openRequest(request) {
        this.openForm("teim.service.request", request.id);
    }

    openCpsi() {
        const maintenance = this.state.data.maintenance;
        this.openMaintenanceList(maintenance.cpsi_domain, "CPSI due");
    }

    openWarranty() {
        const stage = (this.state.data.lifecycle || []).find((item) => item.key === "warranty");
        if (stage) {
            this.openMaintenanceList(stage.domain, stage.label);
        }
    }

    openActiveContracts() {
        const maintenance = this.state.data.maintenance;
        this.openMaintenanceList(maintenance.active_contract_domain, "Active maintenance contracts");
    }

    openMaintainedByOthers() {
        const maintenance = this.state.data.maintenance;
        this.openMaintenanceList(maintenance.others_domain, "Under maintenance by others");
    }

    openMaintenanceWindow(window) {
        this.openMaintenanceList(window.domain, window.title);
    }

    openMaintenanceList(domain, title) {
        const viewId = this.state.data.maintenance?.view_id || false;
        const formId = this.state.data?.meta.project_form_view_id || false;
        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "teim.elevator.project",
            views: [[viewId, "list"], [formId, "form"]],
            domain: domain || [],
        });
    }

    destroyCharts() {
        for (const chart of Object.values(this.charts)) {
            chart.destroy();
        }
        this.charts = {};
    }

    baseOptions(onClick) {
        return {
            responsive: true,
            maintainAspectRatio: false,
            onClick,
            plugins: {
                legend: {
                    position: "bottom",
                    labels: { color: MUTED, boxWidth: 10, boxHeight: 10, padding: 14 },
                },
                tooltip: {
                    backgroundColor: "#12232e",
                    titleColor: "#fff",
                    bodyColor: "#fff",
                    padding: 10,
                    cornerRadius: 8,
                },
            },
        };
    }

    renderCharts() {
        this.destroyCharts();
        const Chart = window.Chart;
        if (!Chart || !this.state.data) {
            return;
        }
        this.renderStatus(Chart);
        this.renderSchedule(Chart);
        this.renderTrend(Chart);
        this.renderInstallation(Chart);
        this.renderAttention(Chart);
        this.renderExpiry(Chart);
        this.renderService(Chart);
        this.renderServiceType(Chart);
        this.renderFinance(Chart);
        this.renderManagers(Chart);
    }

    renderStatus(Chart) {
        const canvas = this.statusRef.el;
        if (!canvas || !this.hasStatusChart()) {
            return;
        }
        const stages = this.state.data.lifecycle;
        this.charts.status = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: stages.map((stage) => stage.label),
                datasets: [{
                    data: stages.map((stage) => stage.count),
                    backgroundColor: stages.map((stage, idx) => STAGE_COLOR_MAP[stage.key] || STAGE_COLORS[idx % STAGE_COLORS.length]),
                    borderWidth: 2,
                    borderColor: "#fff",
                    hoverOffset: 6,
                }],
            },
            options: {
                ...this.baseOptions((_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    this.openStage(stages[elements[0].index]);
                }),
                cutout: "68%",
            },
        });
    }

    renderSchedule(Chart) {
        const canvas = this.scheduleRef.el;
        if (!canvas || !this.hasScheduleChart()) {
            return;
        }
        const slices = (this.state.data.schedule || []).filter((slice) => slice.count > 0);
        this.charts.schedule = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: slices.map((slice) => slice.label),
                datasets: [{
                    data: slices.map((slice) => slice.count),
                    backgroundColor: slices.map((slice) => SCHEDULE_COLORS[slice.key] || TEAL),
                    borderWidth: 2,
                    borderColor: "#fff",
                    hoverOffset: 4,
                }],
            },
            options: {
                ...this.baseOptions((_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    const slice = slices[elements[0].index];
                    this.openList(slice.model, slice.domain, slice.label);
                }),
                cutout: "68%",
            },
        });
    }

    renderTrend(Chart) {
        const canvas = this.trendRef.el;
        if (!canvas || !this.hasTrendChart()) {
            return;
        }
        const trends = this.state.data.trends;
        const datasets = [{
            label: "Projects created",
            data: trends.created,
            borderColor: TEAL,
            backgroundColor: "rgba(113, 75, 103, 0.12)",
            fill: true,
            tension: 0.35,
            pointRadius: 3,
            pointHoverRadius: 5,
            pointBackgroundColor: TEAL,
        }];
        if (trends.completion_available) {
            datasets.push({
                label: trends.completion_label,
                data: trends.completed,
                borderColor: BLUE,
                backgroundColor: "rgba(1, 126, 132, 0.08)",
                fill: false,
                tension: 0.35,
                pointRadius: 3,
                pointHoverRadius: 5,
                pointBackgroundColor: BLUE,
            });
        }
        this.charts.trend = new Chart(canvas, {
            type: "line",
            data: { labels: trends.labels, datasets },
            options: {
                ...this.baseOptions(),
                scales: {
                    x: { ticks: { color: MUTED }, grid: { display: false } },
                    y: {
                        beginAtZero: true,
                        ticks: { color: MUTED, precision: 0 },
                        grid: { color: GRID },
                    },
                },
            },
        });
    }

    renderService(Chart) {
        const canvas = this.serviceRef.el;
        if (!canvas || !this.hasServiceChart()) {
            return;
        }
        const rows = this.state.data.service.by_state;
        this.charts.service = new Chart(canvas, {
            type: "bar",
            data: {
                labels: rows.map((row) => row.label),
                datasets: [{
                    label: "Created in selected period",
                    data: rows.map((row) => row.count),
                    backgroundColor: TEAL,
                    borderRadius: 6,
                    maxBarThickness: 28,
                }],
            },
            options: {
                ...this.baseOptions((_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    const row = rows[elements[0].index];
                    this.openList(row.model, row.domain, row.label);
                }),
                indexAxis: "y",
                scales: {
                    x: {
                        beginAtZero: true,
                        ticks: { color: MUTED, precision: 0 },
                        grid: { color: GRID },
                    },
                    y: { ticks: { color: INK }, grid: { display: false } },
                },
            },
        });
    }

    renderInstallation(Chart) {
        const canvas = this.installationRef.el;
        if (!canvas || !this.hasInstallationChart()) {
            return;
        }
        const groups = this.state.data.installation.groups;
        this.charts.installation = new Chart(canvas, {
            type: "bar",
            data: {
                labels: groups.map((g) => g.label),
                datasets: [
                    {
                        label: "Done",
                        data: groups.map((g) => g.completed || 0),
                        backgroundColor: "#0c7a72",
                        borderRadius: 4,
                        maxBarThickness: 22,
                    },
                    {
                        label: "Pending",
                        data: groups.map((g) => g.pending || 0),
                        backgroundColor: "#adb5bd",
                        borderRadius: 4,
                        maxBarThickness: 22,
                    },
                    {
                        label: "Blocked",
                        data: groups.map((g) => g.attention || 0),
                        backgroundColor: "#dc3545",
                        borderRadius: 4,
                        maxBarThickness: 22,
                    },
                ],
            },
            options: {
                ...this.baseOptions((_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    this.openInstall(groups[elements[0].index]);
                }),
                indexAxis: "y",
                scales: {
                    x: {
                        stacked: true,
                        beginAtZero: true,
                        ticks: { color: MUTED, precision: 0 },
                        grid: { color: GRID },
                    },
                    y: {
                        stacked: true,
                        ticks: { color: INK },
                        grid: { display: false },
                    },
                },
            },
        });
    }

    renderAttention(Chart) {
        const canvas = this.attentionRef.el;
        if (!canvas || !this.hasAttentionChart()) {
            return;
        }
        const items = this.state.data.attention;
        const overdue = items.filter((i) => i.overdue).length;
        const pending = items.length - overdue;
        this.charts.attention = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: ["Overdue", "Awaiting Action"],
                datasets: [{
                    data: [overdue, pending],
                    backgroundColor: ["#dc3545", "#c47b2b"],
                    borderWidth: 2,
                    borderColor: "#fff",
                    hoverOffset: 4,
                }],
            },
            options: {
                ...this.baseOptions(),
                cutout: "66%",
                plugins: {
                    ...this.baseOptions().plugins,
                    legend: {
                        position: "right",
                        labels: { color: MUTED, boxWidth: 10, boxHeight: 10, padding: 12 },
                    },
                },
            },
        });
    }

    renderExpiry(Chart) {
        const canvas = this.expiryRef.el;
        if (!canvas || !this.hasExpiryChart()) {
            return;
        }
        const m = this.state.data.maintenance;
        const warranty = m.warranty_expiring || [];
        const contract = m.contract_expiring || [];
        const labels = ["30 days", "60 days", "90 days"];
        this.charts.expiry = new Chart(canvas, {
            type: "bar",
            data: {
                labels,
                datasets: [
                    {
                        label: "Warranty ending",
                        data: [0, 1, 2].map((i) => warranty[i]?.count || 0),
                        backgroundColor: TEAL,
                        borderRadius: 6,
                        maxBarThickness: 28,
                    },
                    {
                        label: "Contract ending",
                        data: [0, 1, 2].map((i) => contract[i]?.count || 0),
                        backgroundColor: "#c47b2b",
                        borderRadius: 6,
                        maxBarThickness: 28,
                    },
                ],
            },
            options: {
                ...this.baseOptions((_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    const { datasetIndex, index } = elements[0];
                    const win = datasetIndex === 0 ? warranty[index] : contract[index];
                    if (win) {
                        this.openMaintenanceWindow(win);
                    }
                }),
                scales: {
                    x: { ticks: { color: INK }, grid: { display: false } },
                    y: {
                        beginAtZero: true,
                        ticks: { color: MUTED, precision: 0 },
                        grid: { color: GRID },
                    },
                },
            },
        });
    }

    renderServiceType(Chart) {
        const canvas = this.serviceTypeRef.el;
        if (!canvas || !this.hasServiceTypeChart()) {
            return;
        }
        const rows = this.state.data.service.by_type;
        const palette = ["#3d5a80", "#017e84", "#c47b2b", "#714B67", "#0c7a72", "#6f42c1"];
        this.charts.serviceType = new Chart(canvas, {
            type: "doughnut",
            data: {
                labels: rows.map((row) => row.label),
                datasets: [{
                    data: rows.map((row) => row.count),
                    backgroundColor: rows.map((_r, idx) => palette[idx % palette.length]),
                    borderWidth: 2,
                    borderColor: "#fff",
                    hoverOffset: 5,
                }],
            },
            options: {
                ...this.baseOptions((_event, elements) => {
                    if (!elements.length) {
                        return;
                    }
                    const row = rows[elements[0].index];
                    this.openList(row.model, row.domain, row.label);
                }),
                cutout: "64%",
            },
        });
    }

    renderFinance(Chart) {
        const canvas = this.financeRef.el;
        if (!canvas || !this.hasFinanceChart()) {
            return;
        }
        const f = this.state.data.finance;
        this.charts.finance = new Chart(canvas, {
            type: "bar",
            data: {
                labels: ["Contract", "Invoiced", "Total Cost", "Materials", "Labor", "Profit"],
                datasets: [{
                    label: f.currency || "Amount",
                    data: [
                        f.contract_raw || 0,
                        f.invoiced_raw || 0,
                        f.cost_raw || 0,
                        f.material_raw || 0,
                        f.labor_raw || 0,
                        f.profit_raw || 0,
                    ],
                    backgroundColor: [
                        "#3d5a80",
                        "#017e84",
                        "#c47b2b",
                        "#4e95da",
                        "#714B67",
                        (f.profit_raw || 0) >= 0 ? "#0c7a72" : "#b42318",
                    ],
                    borderRadius: 6,
                    maxBarThickness: 36,
                }],
            },
            options: {
                ...this.baseOptions(),
                plugins: {
                    ...this.baseOptions().plugins,
                    legend: { display: false },
                },
                scales: {
                    x: { ticks: { color: INK }, grid: { display: false } },
                    y: {
                        ticks: { color: MUTED },
                        grid: { color: GRID },
                    },
                },
            },
        });
    }

    renderManagers(Chart) {
        const canvas = this.managerRef.el;
        if (!canvas || !this.hasManagerChart()) {
            return;
        }
        const managers = this.state.data.finance.managers;
        this.charts.managers = new Chart(canvas, {
            type: "bar",
            data: {
                labels: managers.map((m) => m.name),
                datasets: [{
                    label: "On-time handover %",
                    data: managers.map((m) => m.on_time_rate || 0),
                    backgroundColor: BLUE,
                    borderRadius: 6,
                    maxBarThickness: 22,
                }],
            },
            options: {
                ...this.baseOptions(),
                indexAxis: "y",
                scales: {
                    x: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            color: MUTED,
                            callback: (val) => `${val}%`,
                        },
                        grid: { color: GRID },
                    },
                    y: { ticks: { color: INK }, grid: { display: false } },
                },
            },
        });
    }
}

registry.category("actions").add("teim_dashboard", TeimDashboard);
