from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TeimInstallationTaskTemplate(models.Model):
    _name = "teim.installation.task.template"
    _description = "Installation Task Template"
    _order = "sequence, id"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)


class ProjectTask(models.Model):
    _inherit = "project.task"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        index=True,
        ondelete="set null",
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Maintenance Request",
        copy=False,
        ondelete="set null",
    )
    teim_request_type = fields.Selection(
        related="teim_service_request_id.request_type",
    )
    teim_senior_inspector_id = fields.Many2one(
        related="teim_service_request_id.senior_inspector_id",
        readonly=False,
    )
    teim_audit_line_ids = fields.One2many(
        comodel_name="teim.service.audit.line",
        inverse_name="task_id",
        string="Safety Audit",
    )
    teim_visit_line_ids = fields.One2many(
        comodel_name="teim.maintenance.visit.line",
        inverse_name="task_id",
        string="Maintenance Checklist",
    )
    teim_territory_id = fields.Many2one(
        related="teim_service_request_id.territory_id",
    )
    teim_technician_id = fields.Many2one(
        related="teim_service_request_id.technician_id",
    )
    teim_clock_in = fields.Datetime(
        related="teim_service_request_id.clock_in",
        readonly=False,
    )
    teim_clock_out = fields.Datetime(
        related="teim_service_request_id.clock_out",
        readonly=False,
    )
    teim_installation_template_id = fields.Many2one(
        comodel_name="teim.installation.task.template",
        string="Installation Template",
        ondelete="set null",
    )
    teim_planned_date_start = fields.Date(string="Planned Start")
    teim_planned_date_end = fields.Date(string="Planned End")
    teim_actual_date_start = fields.Date(string="Actual Start")
    teim_actual_date_end = fields.Date(string="Actual End")
    teim_progress = fields.Float(string="Progress %", default=0.0)
    teim_labor_hours = fields.Float(
        string="Labor Hours",
        compute="_compute_teim_labor_hours",
        store=True,
    )
    teim_bom_line_ids = fields.Many2many(
        comodel_name="teim.elevator.bom.line",
        relation="teim_task_bom_line_rel",
        column1="task_id",
        column2="bom_line_id",
        string="Materials Used",
    )
    teim_photo_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="teim_task_attachment_rel",
        column1="task_id",
        column2="attachment_id",
        string="Photos",
    )
    teim_delay_reason = fields.Text(string="Delay Reason")
    teim_supervisor_approved = fields.Boolean(string="Supervisor Approved")
    teim_responsible_employee_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Responsible Employee",
    )
    teim_subcontractor_id = fields.Many2one(
        related="teim_elevator_project_id.subcontractor_id",
        string="Subcontractor",
        store=True,
        readonly=False,
    )
    teim_preparation_result = fields.Selection(
        selection=[
            ("pass", "Pass"),
            ("pass_minor", "Pass with minor findings"),
            ("fail", "Fail"),
        ],
        string="Result",
        copy=False,
        tracking=True,
    )
    teim_test_type = fields.Selection(
        selection=[
            ("site_ready", "Site ready check"),
            ("mechanical", "Mechanical test"),
            ("electrical", "Electrical test"),
            ("acceptance", "Acceptance test (before handover)"),
            ("annual", "Annual inspection"),
            ("five_year", "5-year inspection"),
        ],
        string="Test Type",
    )
    teim_installer_readiness = fields.Selection(
        selection=[
            ("yes", "Yes"),
            ("no", "No"),
            ("na", "Not applicable"),
        ],
        string="Installer Readiness",
    )
    teim_return_stage = fields.Selection(
        selection=[
            ("mechanical", "Mechanical installation"),
            ("electrical", "Electrical installation"),
        ],
        string="Return to Stage",
    )
    teim_is_preparation_task = fields.Boolean(
        compute="_compute_teim_is_preparation_task",
    )
    teim_is_quality_check = fields.Boolean(
        compute="_compute_teim_is_preparation_task",
    )
    teim_is_mechanical_test = fields.Boolean(
        compute="_compute_teim_is_preparation_task",
    )
    teim_is_electrical_test = fields.Boolean(
        compute="_compute_teim_is_preparation_task",
    )
    teim_qc_ready = fields.Boolean(string="Quality Check Ready", copy=False)
    teim_checklist_item_ids = fields.One2many(
        comodel_name="teim.checklist.item",
        inverse_name="task_id",
        string="Checklist Items",
    )

    @api.depends("timesheet_ids.unit_amount")
    def _compute_teim_labor_hours(self):
        for task in self:
            task.teim_labor_hours = sum(task.timesheet_ids.mapped("unit_amount"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if self.env.context.get("teim_territory_assignment"):
                continue
            if not vals.get("user_ids") and vals.get("teim_elevator_project_id"):
                project = self.env["teim.elevator.project"].browse(
                    vals["teim_elevator_project_id"]
                )
                if project.user_id:
                    vals["user_ids"] = [(6, 0, [project.user_id.id])]
            if vals.get("teim_responsible_employee_id") and not vals.get("user_ids"):
                employee = self.env["hr.employee"].browse(vals["teim_responsible_employee_id"])
                if employee.user_id:
                    vals["user_ids"] = [(6, 0, [employee.user_id.id])]
        return super().create(vals_list)

    def action_teim_supervisor_approve(self):
        for task in self:
            task.teim_supervisor_approved = True
            if not task.teim_actual_date_end:
                task.teim_actual_date_end = fields.Date.context_today(self)

    @api.depends("teim_installation_template_id")
    def _compute_teim_is_preparation_task(self):
        xmlids = (
            "teim.teim_install_task_site_prep",
            "teim.teim_install_task_testing",
            "teim.teim_install_task_commissioning",
        )
        templates = self.env["teim.installation.task.template"]
        for xmlid in xmlids:
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if template:
                templates |= template
        site = self.env.ref("teim.teim_install_task_site_prep", raise_if_not_found=False)
        testing = self.env.ref("teim.teim_install_task_testing", raise_if_not_found=False)
        commissioning = self.env.ref("teim.teim_install_task_commissioning", raise_if_not_found=False)
        for task in self:
            task.teim_is_quality_check = task.teim_installation_template_id in templates
            task.teim_is_preparation_task = bool(
                site and task.teim_installation_template_id == site
            )
            task.teim_is_mechanical_test = bool(
                testing and task.teim_installation_template_id == testing
            )
            task.teim_is_electrical_test = bool(
                commissioning and task.teim_installation_template_id == commissioning
            )

    def _teim_task_is_done(self):
        self.ensure_one()
        if self.state == "1_done" or self.fsm_done:
            return True
        return bool(self.stage_id and self.stage_id.name == "Done")

    def _teim_qc_block_message(self):
        self.ensure_one()
        if self.teim_is_mechanical_test and not self.teim_qc_ready:
            return _(
                "1st Testing & Commissioning starts after Mechanical Installation is done."
            )
        if self.teim_is_electrical_test and not self.teim_qc_ready:
            return _(
                "2nd Testing & Commissioning starts after Electrical Installation is done."
            )
        return False

    def _teim_is_preparation_task(self):
        self.ensure_one()
        return self.teim_is_preparation_task

    def _teim_set_installation_stage(self, name, fold=False):
        self.ensure_one()
        project = self.project_id
        if not project:
            return
        stage = self.env["project.task.type"].search([
            ("name", "=", name),
            ("project_ids", "in", project.id),
        ], limit=1)
        if not stage:
            stage = self.env["project.task.type"].create({
                "name": name,
                "fold": fold,
                "project_ids": [(4, project.id)],
            })
        self.stage_id = stage

    def action_teim_preparation_pass(self):
        self._teim_record_preparation_result("pass")

    def action_teim_preparation_pass_minor(self):
        self._teim_record_preparation_result("pass_minor")

    def action_teim_preparation_fail(self):
        self._teim_record_preparation_result("fail")

    def _teim_record_preparation_result(self, result):
        for task in self:
            message = task._teim_qc_block_message()
            if message:
                raise UserError(message)
        for task in self.filtered("teim_is_quality_check"):
            task.teim_preparation_result = result
            if result in ("pass", "pass_minor"):
                task.state = "1_done"
                task.teim_progress = 100.0
                task.teim_actual_date_end = fields.Date.context_today(self)
                task._teim_set_installation_stage("Done", fold=True)
                task._teim_sync_commissioning_menu(result)
            else:
                task.teim_progress = 0.0
                task._teim_set_installation_stage("Blocked")
                task._teim_sync_commissioning_menu(result)

    def _teim_sync_commissioning_menu(self, result):
        certificates = self.env["teim.commissioning.certificate"].sudo().search([
            ("task_id", "in", self.ids),
        ])
        for certificate in certificates:
            task = certificate.task_id
            vals = {
                "state": "passed" if result in ("pass", "pass_minor") else "failed",
                "test_results_summary": result,
                "test_date": fields.Date.context_today(self),
            }
            if task.teim_test_type and not certificate.test_stage:
                vals["test_stage"] = task.teim_test_type
            if task.teim_return_stage:
                vals["return_stage"] = task.teim_return_stage
            if task.teim_subcontractor_id and not certificate.installer_id:
                vals["installer_id"] = task.teim_subcontractor_id.id
            certificate.write(vals)

    def _teim_is_handover_task(self):
        self.ensure_one()
        template = self.env.ref("teim.teim_install_task_handover", raise_if_not_found=False)
        return bool(template and self.teim_installation_template_id == template)

    def _teim_payment_block_message(self):
        self.ensure_one()
        elevator = self.teim_elevator_project_id
        if not elevator:
            return False
        if self._teim_is_handover_task() and not elevator._teim_final_is_paid():
            return _(
                "Handover cannot proceed until the final invoice is posted and paid."
            )
        group = self.project_id.teim_installation_group
        if elevator._teim_phase_is_open(group):
            return False
        if group == "mechanical":
            return _(
                "Mechanical Installation cannot proceed until the first advance invoice is posted and paid."
            )
        if group == "electrical":
            return _(
                "Electrical Installation cannot proceed until the second advance invoice is posted and paid."
            )
        return False

    def _teim_check_mechanical_advance(self):
        for task in self:
            elevator = task.teim_elevator_project_id
            if elevator and task.teim_installation_template_id:
                message = elevator._teim_installation_start_block_message()
                if message:
                    raise UserError(message)
            message = task._teim_payment_block_message()
            if message:
                raise UserError(message)

    def _teim_write_starts_locked_phase(self, vals):
        if vals.get("fsm_done") or vals.get("state") == "1_done":
            return True
        if vals.get("teim_progress"):
            return True
        if vals.get("teim_actual_date_start") or vals.get("teim_actual_date_end"):
            return True
        if "stage_id" in vals:
            stage = self.env["project.task.type"].browse(vals["stage_id"])
            return not stage or stage.name != "Blocked"
        if vals.get("state") in ("01_in_progress", "03_approved"):
            return any(task.stage_id.name != "Blocked" for task in self)
        return False

    def _teim_check_quality_gate(self):
        for task in self:
            message = task._teim_qc_block_message()
            if message:
                raise UserError(message)

    def write(self, vals):
        if not self.env.context.get("teim_allow_payment_lock") and self._teim_write_starts_locked_phase(vals):
            self._teim_check_mechanical_advance()
        if not self.env.context.get("teim_skip_qc_gate") and self._teim_write_starts_locked_phase(vals):
            self._teim_check_quality_gate()
        result = super().write(vals)
        if not self.env.context.get("teim_skip_qc_gate"):
            done = self.filtered(lambda task: task._teim_task_is_done())
            done.mapped("teim_elevator_project_id")._teim_trigger_quality_checks()
        return result

    def action_teim_cpsi_pass(self):
        self.mapped("teim_service_request_id").action_cpsi_pass()

    def action_teim_cpsi_fail(self):
        self.mapped("teim_service_request_id").action_cpsi_fail()

    def action_teim_clock_in(self):
        self.mapped("teim_service_request_id").action_clock_in()

    def action_teim_clock_out(self):
        self.mapped("teim_service_request_id").action_clock_out()

    def action_timer_start(self):
        maintenance = self.filtered(lambda task: task.teim_request_type == "maintenance")
        for task in maintenance:
            request = task.teim_service_request_id
            if request and not request.clock_in:
                request.action_clock_in()
        others = self - maintenance
        if others:
            others._teim_check_mechanical_advance()
            others._teim_check_quality_gate()
        return super().action_timer_start()

    def action_fsm_validate(self, stop_running_timers=False):
        maintenance = self.filtered(lambda task: task.teim_request_type == "maintenance")
        others = self - maintenance
        if others:
            others._teim_check_mechanical_advance()
            others._teim_check_quality_gate()
        for task in maintenance:
            request = task.teim_service_request_id
            if request and not request.clock_out:
                request.action_clock_out()
        return super().action_fsm_validate(
            stop_running_timers=stop_running_timers or bool(maintenance)
        )

    def action_teim_start(self):
        self._teim_check_mechanical_advance()
        for task in self:
            task.teim_actual_date_start = fields.Date.context_today(self)
            task.state = "01_in_progress"
            task._teim_set_installation_stage("In Progress")

    def action_teim_complete(self):
        self._teim_check_mechanical_advance()
        for task in self:
            task.teim_progress = 100.0
            task.teim_actual_date_end = fields.Date.context_today(self)
            task.state = "1_done"
            task._teim_set_installation_stage("Done", fold=True)
            task._teim_update_checklist_progress()

    def _teim_update_checklist_progress(self):
        for task in self:
            if not task.teim_elevator_project_id:
                continue
            items = task.teim_checklist_item_ids or task.teim_elevator_project_id.checklist_item_ids
            if items:
                checked = len(items.filtered("is_checked"))
                task.teim_progress = 100.0 * checked / len(items)
