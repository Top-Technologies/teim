from odoo import api, fields, models, _
from odoo.exceptions import UserError

TEST_RESULT_SELECTION = [
    ("pass", "Pass"),
    ("pass_minor", "Pass with minor findings"),
    ("fail", "Fail"),
    ("na", "N/A"),
]


class TeimCommissioningCertificate(models.Model):
    _name = "teim.commissioning.certificate"
    _description = "Commissioning Certificate"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "test_date desc, id desc"

    name = fields.Char(
        string="Certificate No.",
        required=True,
        copy=False,
        readonly=True,
        default="New",
    )
    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="cascade",
        index=True,
    )
    unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit Record",
        ondelete="set null",
        index=True,
    )
    partner_id = fields.Many2one(
        related="elevator_project_id.partner_id",
        store=True,
        readonly=True,
    )
    site_name = fields.Char(related="elevator_project_id.site_name", readonly=True)
    model = fields.Many2one(related="elevator_project_id.model", readonly=True)
    capacity_kg = fields.Float(related="elevator_project_id.capacity_kg", readonly=True)
    capacity_persons = fields.Integer(
        related="elevator_project_id.capacity_persons", readonly=True
    )
    speed_ms = fields.Float(related="elevator_project_id.speed_ms", readonly=True)
    floors = fields.Integer(related="elevator_project_id.floors", readonly=True)
    test_date = fields.Date(string="Test Date", tracking=True)
    test_stage = fields.Selection(
        selection=[
            ("site_ready", "Site ready check"),
            ("mechanical", "Mechanical test"),
            ("electrical", "Electrical test"),
            ("acceptance", "Acceptance test (before handover)"),
            ("annual", "Annual inspection"),
            ("five_year", "5-year inspection"),
        ],
        string="Test Stage",
        tracking=True,
    )
    commission_no = fields.Char(
        related="elevator_project_id.commission_no",
        string="Commission No",
        readonly=True,
    )
    lift_unit = fields.Char(string="Lift Unit")
    installer_id = fields.Many2one(
        comodel_name="res.partner",
        string="Installer (Subcontractor)",
        tracking=True,
    )
    iteration = fields.Integer(string="Iteration", default=1, copy=False)
    return_stage = fields.Selection(
        selection=[
            ("mechanical", "Mechanical installation"),
            ("electrical", "Electrical installation"),
        ],
        string="Return to Stage",
        tracking=True,
    )
    signed_report_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="teim_commissioning_signed_report_rel",
        column1="certificate_id",
        column2="attachment_id",
        string="Signed Schindler Report",
    )
    approved_by_id = fields.Many2one(
        comodel_name="res.users",
        string="Approved By",
        readonly=True,
        copy=False,
    )
    approved_date = fields.Datetime(
        string="Approval Date",
        readonly=True,
        copy=False,
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("testing", "Testing"),
            ("failed", "Failed"),
            ("re_test", "Re-Test"),
            ("passed", "Passed"),
            ("approved", "Approved"),
        ],
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )
    test_results_summary = fields.Selection(
        selection=TEST_RESULT_SELECTION,
        string="Overall Result",
        tracking=True,
    )
    safety_test = fields.Selection(TEST_RESULT_SELECTION, string="Safety Tests")
    safety_test_note = fields.Text(string="Safety Test Notes")
    load_test = fields.Selection(TEST_RESULT_SELECTION, string="Load Test")
    load_test_note = fields.Text(string="Load Test Notes")
    emergency_test = fields.Selection(TEST_RESULT_SELECTION, string="Emergency Test")
    emergency_test_note = fields.Text(string="Emergency Test Notes")
    door_operation_test = fields.Selection(TEST_RESULT_SELECTION, string="Door Operation Test")
    door_operation_test_note = fields.Text(string="Door Operation Notes")
    power_failure_test = fields.Selection(TEST_RESULT_SELECTION, string="Power Failure Test")
    power_failure_test_note = fields.Text(string="Power Failure Notes")
    final_inspection = fields.Selection(TEST_RESULT_SELECTION, string="Final Inspection")
    final_inspection_note = fields.Text(string="Final Inspection Notes")
    engineer_id = fields.Many2one("hr.employee", string="Engineer")
    customer_representative_id = fields.Many2one(
        "res.partner", string="Customer Representative"
    )
    engineer_signature = fields.Binary(string="Engineer Signature")
    customer_signature = fields.Binary(string="Customer Signature")
    sign_request_id = fields.Many2one(
        comodel_name="sign.request",
        string="Sign Request",
        copy=False,
        ondelete="set null",
    )
    company_id = fields.Many2one(
        related="elevator_project_id.company_id",
        store=True,
        readonly=True,
    )
    round = fields.Selection(
        selection=[
            ("first", "Mechanical Revision"),
            ("second", "Testing & Commissioning"),
            ("audit", "SIAS / CPSI Safety Certificate"),
        ],
        string="Check",
        copy=False,
    )
    task_id = fields.Many2one(
        comodel_name="project.task",
        string="Work Order",
        copy=False,
        ondelete="set null",
    )
    mechanical_checklist_item_ids = fields.Many2many(
        comodel_name="teim.checklist.item",
        compute="_compute_filtered_checklists",
        inverse="_inverse_filtered_checklists",
        string="Mechanical Checklist",
        domain=[("category", "=", "mechanical")],
    )
    electrical_checklist_item_ids = fields.Many2many(
        comodel_name="teim.checklist.item",
        compute="_compute_filtered_checklists",
        inverse="_inverse_filtered_checklists",
        string="Electrical Checklist",
        domain=[("category", "=", "electrical")],
    )
    acceptance_checklist_item_ids = fields.Many2many(
        comodel_name="teim.checklist.item",
        compute="_compute_filtered_checklists",
        inverse="_inverse_filtered_checklists",
        string="Acceptance Checklist",
        domain=[("test_stage", "=", "acceptance_test")],
    )

    _ROUND_TEST_STAGE = {
        "first": "mechanical",
        "second": "electrical",
        "audit": "acceptance",
    }

    @api.depends(
        "elevator_project_id.checklist_item_ids.category",
        "elevator_project_id.checklist_item_ids.test_stage",
    )
    def _compute_filtered_checklists(self):
        for cert in self:
            items = cert.elevator_project_id.checklist_item_ids
            cert.mechanical_checklist_item_ids = items.filtered(
                lambda item: item.category == "mechanical"
                and item.test_stage in (False, "mechanical_test")
            )
            cert.electrical_checklist_item_ids = items.filtered(
                lambda item: item.category == "electrical"
                and item.test_stage in (False, "electrical_test")
            )
            cert.acceptance_checklist_item_ids = items.filtered(
                lambda item: item.test_stage == "acceptance_test"
            )

    def _inverse_filtered_checklists(self):
        # Result, comment, and photo are written on the checklist line.
        return

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.commissioning.certificate"
                ) or "New"
            if vals.get("round") and not vals.get("test_stage"):
                vals["test_stage"] = self._ROUND_TEST_STAGE.get(vals["round"])
            if not vals.get("unit_id") and vals.get("elevator_project_id"):
                project = self.env["teim.elevator.project"].browse(vals["elevator_project_id"])
                if project.current_unit_id:
                    vals["unit_id"] = project.current_unit_id.id
            if not vals.get("lift_unit") and vals.get("unit_id"):
                unit = self.env["teim.elevator.unit"].browse(vals["unit_id"])
                vals["lift_unit"] = unit.unit_ref
            elif not vals.get("lift_unit") and vals.get("elevator_project_id"):
                project = self.env["teim.elevator.project"].browse(vals["elevator_project_id"])
                vals["lift_unit"] = project.unit_ref
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("round") and "test_stage" not in vals:
            vals = dict(vals, test_stage=self._ROUND_TEST_STAGE.get(vals["round"]))
        return super().write(vals)

    def action_send_sign_request(self):
        self.ensure_one()
        if "sign.request" not in self.env:
            raise UserError(_("Odoo Sign is not available."))
        template = self.env["sign.template"].search([], limit=1)
        if not template:
            raise UserError(_("Please create a Sign template first."))
        sign_request = self.env["sign.request"].create({
            "template_id": template.id,
            "reference": self.name,
            "subject": _("Commissioning Certificate %s") % self.name,
        })
        self.sign_request_id = sign_request.id
        return {
            "type": "ir.actions.act_window",
            "res_model": "sign.request",
            "res_id": sign_request.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_start_testing(self):
        for cert in self:
            if cert.state != "draft":
                raise UserError(_("Only draft certificates can start testing."))
            cert.state = "testing"

    @api.onchange("elevator_project_id")
    def _onchange_elevator_project_id(self):
        if self.elevator_project_id and not self.installer_id:
            self.installer_id = self.elevator_project_id.subcontractor_id

    @api.onchange("round")
    def _onchange_round(self):
        self.test_stage = self._ROUND_TEST_STAGE.get(self.round)

    @api.onchange("task_id")
    def _onchange_task_id(self):
        task = self.task_id
        if not task:
            return
        if self.round:
            self.test_stage = self._ROUND_TEST_STAGE.get(self.round)
        elif task.teim_test_type and not self.test_stage:
            self.test_stage = task.teim_test_type
        if task.teim_return_stage and not self.return_stage:
            self.return_stage = task.teim_return_stage
        if not self.installer_id and task.teim_subcontractor_id:
            self.installer_id = task.teim_subcontractor_id
        if task.teim_preparation_result and not self.test_results_summary:
            self.test_results_summary = {
                "pass": "pass",
                "pass_minor": "pass_minor",
                "fail": "fail",
            }.get(task.teim_preparation_result)

    def action_mark_failed(self):
        self.ensure_one()
        if self.task_id and (self.task_id.teim_is_mechanical_test or self.task_id.teim_is_electrical_test):
            return self.task_id._teim_open_fail_rework_wizard()
        for cert in self:
            cert.write({
                "state": "failed",
                "test_results_summary": cert.test_results_summary or "fail",
            })

    def action_schedule_retest(self):
        for cert in self:
            if cert.elevator_project_id:
                group = "mechanical" if cert.round == "first" else "electrical"
                if cert.elevator_project_id._teim_rework_pending(group):
                    raise UserError(_(
                        "Complete the rework tasks before starting %s again."
                    ) % (cert.round == "first" and _("Mechanical Revision") or _("Testing & Commissioning")))
            cert.write({
                "state": "re_test",
                "iteration": (cert.iteration or 1) + 1,
            })
            if cert.task_id:
                cert.task_id.teim_elevator_project_id._teim_trigger_quality_checks()

    def action_mark_passed(self):
        for cert in self:
            cert._validate_all_tests_pass()
            cert.write({
                "state": "passed",
                "test_results_summary": cert.test_results_summary or "pass",
            })

    def action_approve(self):
        for cert in self:
            cert._validate_all_tests_pass()
            if not cert.engineer_signature:
                raise UserError(
                    _("The engineer signature is required for approval.")
                )
            cert.write({
                "state": "approved",
                "approved_by_id": self.env.user.id,
                "approved_date": fields.Datetime.now(),
            })

    def _validate_all_tests_pass(self):
        self.ensure_one()
        if self.round == "first":
            return
        test_fields = [
            "safety_test", "load_test", "emergency_test",
            "door_operation_test", "power_failure_test", "final_inspection",
        ]
        for field_name in test_fields:
            if getattr(self, field_name) not in ("pass", "pass_minor"):
                raise UserError(
                    _("All test result fields must be 'Pass' before approval. "
                      "Check: %s") % self._fields[field_name].string
                )
