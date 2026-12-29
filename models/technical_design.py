from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TeimTechnicalDesign(models.Model):
    _name = "teim.technical.design"
    _description = "Technical Design"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        string="Design Reference",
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
        string="Lift Unit",
        ondelete="cascade",
        index=True,
        required=True,
    )
    partner_id = fields.Many2one(related="elevator_project_id.partner_id", store=True)
    company_id = fields.Many2one(related="elevator_project_id.company_id", store=True)
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )
    design_summary = fields.Text(string="Design Summary")
    modification_summary = fields.Text(string="Required Modifications")
    structural_notes = fields.Text(string="Structural Notes")
    electrical_notes = fields.Text(string="Electrical Notes")
    attachment_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="teim_technical_design_attachment_rel",
        column1="design_id",
        column2="attachment_id",
        string="Design Documents",
    )
    engineer_id = fields.Many2one("hr.employee", string="Lead Engineer")
    approver_id = fields.Many2one("res.users", string="Approved By", readonly=True)
    rejection_reason = fields.Text(string="Rejection Reason")

    _sql_constraints = [
        (
            "elevator_unit_uniq",
            "unique(unit_id)",
            "Only one technical design record is allowed per lift unit.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.technical.design"
                ) or "New"
        for vals in vals_list:
            if not vals.get("unit_id") and vals.get("elevator_project_id"):
                project = self.env["teim.elevator.project"].browse(vals["elevator_project_id"])
                unit = project.current_unit_id or project.unit_ids[:1]
                if unit:
                    vals["unit_id"] = unit.id
        records = super().create(vals_list)
        for design in records:
            if design.unit_id:
                design.unit_id.technical_design_id = design.id
            if (
                not design.elevator_project_id.current_unit_id
                or design.elevator_project_id.current_unit_id == design.unit_id
            ):
                design.elevator_project_id.technical_design_id = design.id
        return records

    def action_submit(self):
        for design in self:
            if design.state != "draft":
                raise UserError(_("Only draft designs can be submitted."))
            project = design.elevator_project_id
            project._teim_require_survey_approved()
            design.state = "submitted"

    def action_approve(self):
        for design in self:
            if design.state != "submitted":
                raise UserError(_("Design must be submitted before approval."))
            design.write({
                "state": "approved",
                "approver_id": self.env.user.id,
            })

    def action_reject(self):
        for design in self:
            if design.state != "submitted":
                raise UserError(_("Only submitted designs can be rejected."))
            design.state = "rejected"

    def action_reset_draft(self):
        for design in self:
            design.state = "draft"
