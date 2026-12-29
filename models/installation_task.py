from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.workshop_management.models.workshop_work_order import TIMER_PAUSE_REASONS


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
    teim_unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        index=True,
        ondelete="set null",
    )
    teim_unit_ref = fields.Char(
        related="teim_unit_id.unit_ref",
        string="Lift Unit",
        store=True,
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        copy=False,
        ondelete="set null",
    )
    teim_is_monthly_service = fields.Boolean(
        string="Monthly Service",
        copy=False,
        index=True,
    )
    teim_monthly_service_date = fields.Date(
        string="Monthly Service Date",
        copy=False,
        index=True,
    )
    teim_visit_clock_in = fields.Datetime(string="Visit Clock In", copy=False)
    teim_visit_clock_out = fields.Datetime(string="Visit Clock Out", copy=False)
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
        string="Monthly Service Checklist",
    )
    teim_territory_id = fields.Many2one(
        comodel_name="teim.territory",
        compute="_compute_teim_visit_assignment",
    )
    teim_technician_id = fields.Many2one(
        comodel_name="hr.employee",
        compute="_compute_teim_visit_assignment",
    )
    teim_team_leader_id = fields.Many2one(
        comodel_name="hr.employee",
        compute="_compute_teim_visit_assignment",
    )
    teim_clock_in = fields.Datetime(
        compute="_compute_teim_visit_assignment",
    )
    teim_clock_out = fields.Datetime(
        compute="_compute_teim_visit_assignment",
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
    teim_rework_required = fields.Boolean(string="Rework Required", copy=False)
    teim_rework_qc_task_id = fields.Many2one(
        comodel_name="project.task",
        string="Rework Quality Check",
        copy=False,
        ondelete="set null",
    )
    teim_timer_pause_reason = fields.Selection(
        selection=TIMER_PAUSE_REASONS,
        string="Pause Reason",
        copy=False,
    )
    teim_timer_pause_notes = fields.Text(string="Pause Notes", copy=False)
    teim_timer_is_paused = fields.Boolean(compute="_compute_teim_timer_is_paused")
    teim_checklist_item_ids = fields.One2many(
        comodel_name="teim.checklist.item",
        inverse_name="task_id",
        string="Checklist Items",
    )

    @api.depends("timesheet_ids.unit_amount")
    def _compute_teim_labor_hours(self):
        for task in self:
            task.teim_labor_hours = sum(task.timesheet_ids.mapped("unit_amount"))

    def _teim_inherit_parent_unit_vals(self, vals):
        parent_id = vals.get("parent_id")
        if not parent_id:
            return
        parent = self.browse(parent_id)
        if parent.teim_unit_id and not vals.get("teim_unit_id"):
            vals["teim_unit_id"] = parent.teim_unit_id.id
        if parent.teim_elevator_project_id and not vals.get("teim_elevator_project_id"):
            vals["teim_elevator_project_id"] = parent.teim_elevator_project_id.id
        if parent.project_id and not vals.get("project_id"):
            vals["project_id"] = parent.project_id.id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._teim_inherit_parent_unit_vals(vals)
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
                "Mechanical Revision starts after Mechanical Installation is done."
            )
        if self.teim_is_electrical_test and not self.teim_qc_ready:
            return _(
                "Testing & Commissioning starts after Electrical Installation is done."
            )
        return False

    def _teim_quality_work_xmlids(self):
        self.ensure_one()
        if self.teim_is_mechanical_test:
            return (
                "teim.teim_install_task_guide_rail",
                "teim.teim_install_task_machine",
                "teim.teim_install_task_door",
                "teim.teim_install_task_cabin",
                "teim.teim_install_task_counterweight",
            )
        if self.teim_is_electrical_test:
            return (
                "teim.teim_install_task_controller",
                "teim.teim_install_task_electrical",
                "teim.teim_install_task_safety",
            )
        return ()

    def _teim_quality_work_tasks(self):
        self.ensure_one()
        elevator = self.teim_elevator_project_id
        if not elevator:
            return self.env["project.task"]
        templates = self.env["teim.installation.task.template"]
        for xmlid in self._teim_quality_work_xmlids():
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if template:
                templates |= template
        return elevator.installation_project_ids.task_ids.filtered(
            lambda task: task.teim_installation_template_id in templates
        )

    def _teim_failed_checklist_work_tasks(self):
        self.ensure_one()
        work_tasks = self._teim_quality_work_tasks()
        failed_items = self.teim_elevator_project_id.checklist_item_ids.filtered(
            lambda item: item.result == "fail"
        )
        failed_tasks = self.env["project.task"]
        for item in failed_items:
            task = item.task_id
            if not task and item.template_item_id.installation_template_id:
                task = work_tasks.filtered(
                    lambda work: work.teim_installation_template_id
                    == item.template_item_id.installation_template_id
                )[:1]
            if task and task in work_tasks:
                failed_tasks |= task
        return failed_tasks

    def _teim_quality_block_message(self):
        self.ensure_one()
        elevator = self.teim_elevator_project_id
        if not elevator:
            return False
        group = self.project_id.teim_installation_group
        if group == "electrical" and not elevator._teim_mechanical_revision_passed():
            if elevator._teim_quality_check_failed("mechanical") or elevator._teim_rework_pending("mechanical"):
                return _(
                    "Electrical Installation is blocked until Mechanical Revision rework is completed and passed."
                )
            if elevator._teim_mechanical_work_done():
                return _("Electrical Installation is blocked until Mechanical Revision is passed.")
        if (self._teim_is_handover_task() or group == "inspection") and (
            elevator._teim_quality_check_failed("electrical")
            or elevator._teim_rework_pending("electrical")
            or (
                elevator._teim_electrical_work_done()
                and not elevator._teim_testing_commissioning_passed()
            )
        ):
            return _(
                "Handover cannot proceed until Testing & Commissioning rework is completed and passed."
            )
        return False

    @api.depends("timer_pause", "teim_timer_pause_reason")
    def _compute_teim_timer_is_paused(self):
        for task in self:
            task.teim_timer_is_paused = bool(task.timer_pause or task.teim_timer_pause_reason)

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
        quality_tasks = self.filtered(
            lambda task: task.teim_is_mechanical_test or task.teim_is_electrical_test
        )
        if quality_tasks:
            return quality_tasks[:1]._teim_open_fail_rework_wizard()
        self._teim_record_preparation_result("fail")

    def _teim_open_fail_rework_wizard(self):
        self.ensure_one()
        message = self._teim_qc_block_message()
        if message:
            raise UserError(message)
        return {
            "type": "ir.actions.act_window",
            "name": _("Fail and Start Rework"),
            "res_model": "teim.quality.fail.rework.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_task_id": self.id,
                "default_elevator_project_id": self.teim_elevator_project_id.id,
            },
        }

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
                task.teim_qc_ready = True
                task._teim_set_installation_stage("Done", fold=True)
                task._teim_sync_commissioning_menu(result)
                task._teim_clear_rework_flags()
                if task.teim_elevator_project_id:
                    task.teim_elevator_project_id._teim_unlock_quality_blocked_tasks()
            else:
                task.teim_progress = 0.0
                task.teim_qc_ready = False
                task._teim_set_installation_stage("Blocked")
                task._teim_sync_commissioning_menu(result)

    def _teim_apply_quality_fail(self, work_tasks, notes=False):
        self.ensure_one()
        message = self._teim_qc_block_message()
        if message:
            raise UserError(message)
        allowed = self._teim_quality_work_tasks()
        work_tasks = work_tasks & allowed
        if not work_tasks:
            raise UserError(_("Select the failed task that needs rework."))
        self.teim_return_stage = "mechanical" if self.teim_is_mechanical_test else "electrical"
        self._teim_record_preparation_result("fail")
        for task in work_tasks:
            task._teim_start_rework(self)
        elevator = self.teim_elevator_project_id
        if elevator:
            elevator._teim_lock_failed_quality()
            body = _(
                "%(check)s failed. Rework started on: %(tasks)s.",
                check=self.name,
                tasks=", ".join(work_tasks.mapped("name")),
            )
            if notes:
                body = "%s<br/>%s" % (body, notes)
            elevator.message_post(body=body, subtype_xmlid="mail.mt_note")
            self.message_post(body=body, subtype_xmlid="mail.mt_note")

    def _teim_start_rework(self, quality_task):
        self.ensure_one()
        stage = False
        if self.teim_elevator_project_id and self.project_id:
            stage = self.teim_elevator_project_id._teim_installation_stage(
                self.project_id, "In Progress"
            )
        vals = {
            "state": "01_in_progress",
            "teim_progress": 0.0,
            "teim_actual_date_end": False,
            "teim_rework_required": True,
            "teim_rework_qc_task_id": quality_task.id,
        }
        if "fsm_done" in self._fields:
            vals["fsm_done"] = False
        if stage:
            vals["stage_id"] = stage.id
        self.with_context(
            teim_allow_payment_lock=True,
            teim_skip_qc_gate=True,
        ).write(vals)
        self.message_post(
            body=_("Rework started after %s failed.", quality_task.name),
            subtype_xmlid="mail.mt_note",
        )

    def _teim_clear_rework_flags(self):
        rework_tasks = self.env["project.task"].search([
            ("teim_rework_qc_task_id", "in", self.ids),
        ])
        if rework_tasks:
            rework_tasks.with_context(
                teim_allow_payment_lock=True,
                teim_skip_qc_gate=True,
            ).write({
                "teim_rework_required": False,
                "teim_rework_qc_task_id": False,
            })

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
        quality_message = self._teim_quality_block_message()
        if quality_message:
            return quality_message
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
        if "parent_id" in vals or "teim_unit_id" in vals:
            for task in self:
                parent = task.parent_id
                inherit_vals = {}
                if parent and parent.teim_unit_id and not task.teim_unit_id:
                    inherit_vals["teim_unit_id"] = parent.teim_unit_id.id
                if parent and parent.teim_elevator_project_id and not task.teim_elevator_project_id:
                    inherit_vals["teim_elevator_project_id"] = parent.teim_elevator_project_id.id
                if inherit_vals:
                    super(ProjectTask, task).write(inherit_vals)
        if not self.env.context.get("teim_skip_qc_gate"):
            done = self.filtered(lambda task: task._teim_task_is_done())
            rework_done = done.filtered("teim_rework_required")
            if rework_done:
                rework_done.with_context(
                    teim_allow_payment_lock=True,
                    teim_skip_qc_gate=True,
                ).write({"teim_rework_required": False})
            done.mapped("teim_elevator_project_id")._teim_trigger_quality_checks()
        return result

    def action_teim_cpsi_pass(self):
        self.mapped("teim_service_request_id").action_cpsi_pass()

    def action_teim_cpsi_fail(self):
        self.mapped("teim_service_request_id").action_cpsi_fail()

    @api.depends(
        "teim_service_request_id.territory_id",
        "teim_service_request_id.technician_id",
        "teim_service_request_id.team_leader_id",
        "teim_service_request_id.clock_in",
        "teim_service_request_id.clock_out",
        "teim_elevator_project_id.territory_id",
        "teim_elevator_project_id.territory_id.technician_id",
        "teim_elevator_project_id.territory_id.team_leader_id",
        "teim_is_monthly_service",
        "teim_visit_clock_in",
        "teim_visit_clock_out",
    )
    def _compute_teim_visit_assignment(self):
        for task in self:
            request = task.teim_service_request_id
            if request:
                task.teim_territory_id = request.territory_id
                task.teim_technician_id = request.technician_id
                task.teim_team_leader_id = request.team_leader_id
                task.teim_clock_in = request.clock_in
                task.teim_clock_out = request.clock_out
                continue
            territory = task.teim_elevator_project_id.territory_id
            task.teim_territory_id = territory
            task.teim_technician_id = territory.technician_id if territory else False
            task.teim_team_leader_id = territory.team_leader_id if territory else False
            task.teim_clock_in = task.teim_visit_clock_in
            task.teim_clock_out = task.teim_visit_clock_out

    def _teim_monthly_service_checklist_names(self):
        return [
            _("Machine room cleanliness and ventilation"),
            _("Traction machine, brake, and lubrication"),
            _("Controller, safety circuit, and indicators"),
            _("Car door operation and reversal"),
            _("Landing doors and interlocks"),
            _("Leveling and ride quality"),
            _("Emergency alarm, communication, and lighting"),
            _("Pit, car top, and guide condition"),
        ]

    def _teim_create_monthly_service_checklist(self):
        VisitLine = self.env["teim.maintenance.visit.line"]
        for task in self.filtered("teim_is_monthly_service"):
            if task.teim_visit_line_ids:
                continue
            VisitLine.create([
                {
                    "task_id": task.id,
                    "name": name,
                    "sequence": sequence,
                }
                for sequence, name in enumerate(task._teim_monthly_service_checklist_names(), start=1)
            ])

    def action_teim_clock_in(self):
        monthly = self.filtered("teim_is_monthly_service")
        monthly._teim_monthly_service_clock_in()
        (self - monthly).mapped("teim_service_request_id").action_clock_in()

    def action_teim_clock_out(self):
        monthly = self.filtered("teim_is_monthly_service")
        monthly._teim_monthly_service_clock_out()
        (self - monthly).mapped("teim_service_request_id").action_clock_out()

    def _teim_monthly_service_clock_in(self):
        for task in self:
            if task.teim_visit_clock_in:
                raise UserError(_("This monthly service visit is already clocked in."))
            task._teim_create_monthly_service_checklist()
            task.with_context(teim_skip_qc_gate=True, teim_allow_payment_lock=True).write({
                "teim_visit_clock_in": fields.Datetime.now(),
                "teim_actual_date_start": fields.Date.context_today(self),
                "state": "01_in_progress",
            })

    def _teim_monthly_service_clock_out(self):
        today = fields.Date.context_today(self)
        for task in self:
            if not task.teim_visit_clock_in:
                raise UserError(_("Clock in before clocking out."))
            if task.teim_visit_clock_out:
                raise UserError(_("This monthly service visit is already clocked out."))
            if not task.teim_visit_line_ids or task.teim_visit_line_ids.filtered(lambda line: not line.is_checked):
                raise UserError(_("Complete the monthly service checklist before clocking out."))
            task.with_context(teim_skip_qc_gate=True, teim_allow_payment_lock=True).write({
                "teim_visit_clock_out": fields.Datetime.now(),
                "fsm_done": True,
                "state": "1_done",
                "teim_progress": 100.0,
                "teim_actual_date_end": today,
            })

    def _teim_uses_pause_reason(self):
        self.ensure_one()
        return bool(
            self.teim_elevator_project_id
            or self.teim_service_request_id
            or self.teim_is_monthly_service
        )

    def action_open_teim_pause_timer_wizard(self):
        self.ensure_one()
        if not self.timer_start or self.timer_pause:
            raise UserError(_("Timer is not running on %s.") % self.name)
        return {
            "type": "ir.actions.act_window",
            "name": _("Pause Timer"),
            "res_model": "teim.task.timer.pause.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_task_id": self.id},
        }

    def action_teim_timer_pause(self, reason, notes=False):
        if not reason:
            raise UserError(_("Select a pause reason before pausing the timer."))
        valid_codes = {code for code, _label in TIMER_PAUSE_REASONS}
        if reason not in valid_codes:
            raise UserError(_("Invalid pause reason."))
        for task in self:
            if not task.timer_start or task.timer_pause:
                raise UserError(_("Timer is not running on %s.") % task.name)
            task.with_context(teim_pause_reason=reason).action_timer_pause()
            reason_label = dict(TIMER_PAUSE_REASONS).get(reason) or reason
            task.write({
                "teim_timer_pause_reason": reason,
                "teim_timer_pause_notes": notes or False,
            })
            message = _("Timesheet timer paused (%s).") % reason_label
            if notes:
                message = "%s<br/>%s" % (message, notes)
            task.message_post(body=message, subtype_xmlid="mail.mt_note")

    def action_timer_pause(self):
        teim_tasks = self.filtered(lambda task: task._teim_uses_pause_reason())
        if teim_tasks and not self.env.context.get("teim_pause_reason"):
            return teim_tasks[:1].action_open_teim_pause_timer_wizard()
        return super().action_timer_pause()

    def action_timer_start(self):
        maintenance = self.filtered(
            lambda task: task.teim_request_type == "maintenance" or task.teim_is_monthly_service
        )
        for task in maintenance:
            if task.teim_is_monthly_service and not task.teim_visit_clock_in:
                task.action_teim_clock_in()
            request = task.teim_service_request_id
            if request and not request.clock_in:
                request.action_clock_in()
        others = self - maintenance
        if others:
            others._teim_check_mechanical_advance()
            others._teim_check_quality_gate()
        paused = self.filtered("teim_timer_pause_reason")
        result = super().action_timer_start()
        for task in paused:
            previous = dict(TIMER_PAUSE_REASONS).get(task.teim_timer_pause_reason)
            task.write({
                "teim_timer_pause_reason": False,
                "teim_timer_pause_notes": False,
            })
            if previous:
                task.message_post(
                    body=_("Timesheet timer resumed (was paused: %s).") % previous,
                    subtype_xmlid="mail.mt_note",
                )
        return result

    def action_fsm_validate(self, stop_running_timers=False):
        maintenance = self.filtered(
            lambda task: task.teim_request_type == "maintenance" or task.teim_is_monthly_service
        )
        others = self - maintenance
        if others:
            others._teim_check_mechanical_advance()
            others._teim_check_quality_gate()
        for task in maintenance:
            if task.teim_is_monthly_service and not task.teim_visit_clock_out:
                task.action_teim_clock_out()
            request = task.teim_service_request_id
            if request and not request.clock_out:
                request.action_clock_out()
        return super().action_fsm_validate(
            stop_running_timers=stop_running_timers or bool(maintenance)
        )

    def action_teim_start(self):
        self._teim_check_mechanical_advance()
        self._teim_check_quality_gate()
        for task in self:
            task.teim_actual_date_start = fields.Date.context_today(self)
            task.state = "01_in_progress"
            task._teim_set_installation_stage("In Progress")

    def action_teim_complete(self):
        self._teim_check_mechanical_advance()
        self._teim_check_quality_gate()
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
