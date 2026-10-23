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

const STAGE_COLORS = ["#dee2e6", "#adb5bd", "#714B67", "#017e84", "#0b5ed7", "#198754", "#6f42c1"];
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
            companyId: "",
            projectSearch: "",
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
        });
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
        await this.load(false);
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
        this.renderService(Chart);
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
                    backgroundColor: STAGE_COLORS,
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
            backgroundColor: "rgba(15, 118, 110, 0.12)",
            fill: true,
            tension: 0.35,
            pointRadius: 3,
            pointBackgroundColor: TEAL,
        }];
        if (trends.completion_available) {
            datasets.push({
                label: trends.completion_label,
                data: trends.completed,
                borderColor: BLUE,
                backgroundColor: "rgba(3, 105, 161, 0.08)",
                fill: false,
                tension: 0.35,
                pointRadius: 3,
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
}

registry.category("actions").add("teim_dashboard", TeimDashboard);
