from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class TeimSettings(models.Model):
    _name = "teim.settings"
    _description = "TEIM Configuration"
    _rec_name = "company_id"

    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    mechanical_advance_percent = fields.Float(
        string="Mechanical Advance (%)",
        help="Share of the sales order invoiced before mechanical installation.",
    )
    electrical_advance_percent = fields.Float(
        string="Electrical Advance (%)",
        help="Share of the sales order invoiced before electrical installation. The final invoice is the remainder.",
    )

    _sql_constraints = [
        (
            "company_uniq",
            "unique(company_id)",
            "Advance payment percentages are already configured for this company.",
        ),
    ]

    @api.constrains("mechanical_advance_percent", "electrical_advance_percent")
    def _check_advance_percents(self):
        if self.env.context.get("teim_settings_open"):
            return
        for settings in self:
            settings._teim_check_advance_percents()

    def _teim_check_advance_percents(self):
        self.ensure_one()
        mechanical = self.mechanical_advance_percent
        electrical = self.electrical_advance_percent
        if (
            float_compare(mechanical, 0.0, precision_digits=2) <= 0
            or float_compare(electrical, 0.0, precision_digits=2) <= 0
        ):
            raise ValidationError(_("Each advance percentage must be greater than 0."))
        if float_compare(mechanical + electrical, 100.0, precision_digits=2) > 0:
            raise ValidationError(_(
                "The mechanical and electrical advances cannot add up to more than 100%."
            ))

    @api.model
    def action_open(self):
        settings = self.search([("company_id", "=", self.env.company.id)], limit=1)
        if not settings:
            settings = self.with_context(teim_settings_open=True).create({
                "company_id": self.env.company.id,
            })
        return {
            "type": "ir.actions.act_window",
            "name": _("Advance Payments"),
            "res_model": "teim.settings",
            "view_mode": "form",
            "res_id": settings.id,
            "target": "current",
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company_id = vals.get("company_id") or self.env.company.id
            existing = self.search([("company_id", "=", company_id)], limit=1)
            if existing:
                raise UserError(_("Advance payment percentages are already configured for this company."))
        return super().create(vals_list)
