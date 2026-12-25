from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class TeimWarrantyExtension(models.Model):
    _name = "teim.warranty.extension"
    _description = "Elevator Warranty Extension"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        string="Extension No.",
        required=True,
        copy=False,
        readonly=True,
        default="New",
    )
    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="restrict",
        index=True,
        tracking=True,
    )
    unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        required=True,
        ondelete="restrict",
        index=True,
        tracking=True,
        domain="[('project_id', '=', elevator_project_id)]",
    )
    partner_id = fields.Many2one(
        related="elevator_project_id.partner_id",
        store=True,
        readonly=True,
    )
    extra_months = fields.Integer(
        string="Extension (months)",
        default=12,
        required=True,
        tracking=True,
    )
    previous_end_date = fields.Date(string="Current Warranty End", readonly=True)
    new_end_date = fields.Date(string="New Warranty End", readonly=True, tracking=True)
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("confirmed", "Confirmed"),
        ],
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )
    company_id = fields.Many2one(
        related="elevator_project_id.company_id",
        store=True,
        readonly=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.warranty.extension"
                ) or "New"
            unit = self.env["teim.elevator.unit"].browse(vals.get("unit_id"))
            if unit:
                vals.setdefault("elevator_project_id", unit.project_id.id)
                vals.setdefault("previous_end_date", unit.warranty_end_date)
            elif vals.get("elevator_project_id") and not vals.get("unit_id"):
                project = self.env["teim.elevator.project"].browse(vals["elevator_project_id"])
                unit = project.current_unit_id or project.unit_ids[:1]
                if unit:
                    vals["unit_id"] = unit.id
                    vals.setdefault("previous_end_date", unit.warranty_end_date)
        return super().create(vals_list)

    @api.onchange("elevator_project_id")
    def _onchange_elevator_project_id(self):
        if self.elevator_project_id and (
            not self.unit_id or self.unit_id.project_id != self.elevator_project_id
        ):
            self.unit_id = self.elevator_project_id.current_unit_id or self.elevator_project_id.unit_ids[:1]
        if self.unit_id:
            self.previous_end_date = self.unit_id.warranty_end_date

    @api.onchange("unit_id")
    def _onchange_unit_id(self):
        if self.unit_id:
            self.elevator_project_id = self.unit_id.project_id
            self.previous_end_date = self.unit_id.warranty_end_date

    @api.constrains("extra_months")
    def _check_extra_months(self):
        for extension in self:
            if extension.extra_months <= 0:
                raise ValidationError(_("The warranty extension must be at least one month."))

    @api.constrains("unit_id", "elevator_project_id")
    def _check_unit_belongs_to_project(self):
        for extension in self:
            if extension.unit_id and extension.unit_id.project_id != extension.elevator_project_id:
                raise ValidationError(_("The lift unit must belong to the selected elevator project."))

    def action_confirm(self):
        for extension in self:
            if extension.state == "confirmed":
                continue
            unit = extension.unit_id
            if not unit.warranty_end_date:
                raise UserError(_("Set the unit warranty end date before extending the warranty."))
            start = unit.warranty_end_date
            new_end = start + relativedelta(months=extension.extra_months)
            unit.write({
                "warranty_end_date": new_end,
                "warranty_alert_date": False,
            })
            extension.write({
                "previous_end_date": start,
                "new_end_date": new_end,
                "state": "confirmed",
            })
            unit.project_id.message_post(
                body=_(
                    "Warranty on %(unit)s extended by %(months)s months until %(date)s (%(extension)s)."
                ) % {
                    "unit": unit.unit_ref or unit.display_name,
                    "months": extension.extra_months,
                    "date": fields.Date.to_string(new_end),
                    "extension": extension.name,
                },
                subtype_xmlid="mail.mt_note",
            )
        return True
