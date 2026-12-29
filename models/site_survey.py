from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TeimSiteSurvey(models.Model):
    _name = "teim.site.survey"
    _description = "Site Survey"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        string="Survey Reference",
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
    partner_id = fields.Many2one(
        related="elevator_project_id.partner_id",
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related="elevator_project_id.company_id",
        store=True,
        readonly=True,
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("pm_approved", "PM Approved"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )
    shaft_width = fields.Float(string="Shaft Width (mm)")
    shaft_depth = fields.Float(string="Shaft Depth (mm)")
    pit_depth = fields.Float(string="Pit Depth (mm)")
    overhead_height = fields.Float(string="Overhead Height (mm)")
    machine_room_available = fields.Boolean(string="Machine Room Available")
    power_supply = fields.Char(string="Power Supply")
    door_opening_width = fields.Float(string="Door Opening Width (mm)")
    door_opening_height = fields.Float(string="Door Opening Height (mm)")
    floor_levels = fields.Text(string="Floor Levels")
    structural_requirements = fields.Text(string="Structural Requirements")
    customer_requirements = fields.Text(string="Customer Requirements")
    problems_constraints = fields.Text(string="Problems / Constraints")
    required_modifications = fields.Text(string="Required Modifications")
    attachment_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="teim_site_survey_attachment_rel",
        column1="survey_id",
        column2="attachment_id",
        string="Site Photographs",
    )
    photo_ids = fields.One2many(
        comodel_name="teim.site.survey.photo",
        inverse_name="survey_id",
        string="Geo-Tagged Photos",
    )
    tech_approver_id = fields.Many2one("res.users", string="Technical Approver", readonly=True)
    pm_approver_id = fields.Many2one("res.users", string="PM Approver", readonly=True)
    rejection_reason = fields.Text(string="Rejection Reason")

    _sql_constraints = [
        (
            "elevator_unit_uniq",
            "unique(unit_id)",
            "Only one site survey is allowed per lift unit.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("teim.site.survey") or "New"
        for vals in vals_list:
            if not vals.get("unit_id") and vals.get("elevator_project_id"):
                project = self.env["teim.elevator.project"].browse(vals["elevator_project_id"])
                unit = project.current_unit_id or project.unit_ids[:1]
                if unit:
                    vals["unit_id"] = unit.id
        surveys = super().create(vals_list)
        for survey in surveys:
            if survey.unit_id:
                survey.unit_id.survey_id = survey.id
            if (
                not survey.elevator_project_id.current_unit_id
                or survey.elevator_project_id.current_unit_id == survey.unit_id
            ):
                survey.elevator_project_id.survey_id = survey.id
        return surveys

    def action_submit(self):
        for survey in self:
            if survey.state != "draft":
                raise UserError(_("Only draft surveys can be submitted."))
            survey.state = "submitted"

    def action_pm_approve(self):
        for survey in self:
            if survey.state != "submitted":
                raise UserError(_("Survey must be submitted before PM approval."))
            survey.write({
                "state": "pm_approved",
                "pm_approver_id": self.env.user.id,
            })
            project = survey.elevator_project_id
            unit = survey.unit_id or project.current_unit_id
            if unit and project.current_unit_id != unit:
                project.current_unit_id = unit
            if not (unit.technical_design_id if unit else project.technical_design_id):
                self.env["teim.technical.design"].create({
                    "elevator_project_id": project.id,
                    "unit_id": unit.id if unit else False,
                })

    def action_reject(self):
        for survey in self:
            if survey.state != "submitted":
                raise UserError(_("Cannot reject survey in current state."))
            survey.state = "rejected"

    def action_reset_draft(self):
        for survey in self:
            survey.state = "draft"
