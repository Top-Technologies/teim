/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { FormRenderer } from "@web/views/form/form_renderer";
import { onMounted, onPatched, onWillUnmount, useEffect } from "@odoo/owl";

const UNIT_TAB_MODELS = new Set(["teim.elevator.project", "project.project"]);

function many2oneLabel(value) {
    if (!value) {
        return "";
    }
    if (Array.isArray(value)) {
        return value[1] || "";
    }
    if (typeof value === "object") {
        return value.display_name || value.unit_ref || "";
    }
    return "";
}

function unitTabLabel(record) {
    if (!record) {
        return "";
    }
    if (record.resModel === "teim.elevator.project") {
        return many2oneLabel(record.data.current_unit_id) || record.data.unit_ref || "";
    }
    if (record.resModel === "project.project" && record.data.teim_elevator_project_id) {
        return many2oneLabel(record.data.teim_current_unit_id) || "";
    }
    return "";
}

function formRoot(component) {
    return component.el || document.querySelector(".o_action .o_form_view");
}

function renameUnitTaskTab(rootEl, label) {
    if (!label) {
        return;
    }
    const scope = rootEl || document;
    const tab = scope.querySelector(
        ".o_notebook .nav-link[name='tasks'], .o_notebook .nav-link[name='teim_tasks']"
    );
    if (tab && tab.textContent !== label) {
        tab.textContent = label;
    }
}

patch(FormRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        const apply = () => {
            const record = this.props.record;
            if (!record || !UNIT_TAB_MODELS.has(record.resModel)) {
                return;
            }
            renameUnitTaskTab(formRoot(this), unitTabLabel(record));
        };
        const startObserver = () => {
            apply();
            if (this._teimUnitTabObserver) {
                this._teimUnitTabObserver.disconnect();
            }
            const root = formRoot(this);
            const notebook = root && root.querySelector(".o_notebook");
            if (!notebook) {
                return;
            }
            this._teimUnitTabObserver = new MutationObserver(apply);
            this._teimUnitTabObserver.observe(notebook, {
                subtree: true,
                childList: true,
                characterData: true,
            });
        };
        onMounted(startObserver);
        onPatched(apply);
        onWillUnmount(() => {
            if (this._teimUnitTabObserver) {
                this._teimUnitTabObserver.disconnect();
                this._teimUnitTabObserver = null;
            }
        });
        useEffect(
            () => {
                apply();
            },
            () => [
                this.props.record.resModel,
                this.props.record.data.current_unit_id,
                this.props.record.data.unit_ref,
                this.props.record.data.teim_current_unit_id,
            ]
        );
    },
});
