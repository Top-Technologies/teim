from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class TeimContractExtension(models.Model):
    _name = "teim.contract.extension"
    _description = "Maintenance Contract Extension"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        string="Extension No.",
        required=True,
        copy=False,
        readonly=True,
        default="New",
    )
    agreement_id = fields.Many2one(
        comodel_name="teim.maintenance.agreement",
        string="Maintenance Agreement",
        required=True,
        ondelete="restrict",
        index=True,
        tracking=True,
    )
    elevator_project_id = fields.Many2one(
        related="agreement_id.elevator_project_id",
        store=True,
        readonly=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        required=True,
        tracking=True,
    )
    brand_id = fields.Many2one(
        comodel_name="teim.brand",
        string="Brand",
        required=True,
        tracking=True,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        related="agreement_id.company_id",
        store=True,
        readonly=True,
    )
    extra_months = fields.Integer(
        string="Extension (months)",
        default=12,
        required=True,
        tracking=True,
    )
    previous_end_date = fields.Date(string="Current End Date", readonly=True)
    new_end_date = fields.Date(string="New End Date", readonly=True, tracking=True)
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

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.contract.extension"
                ) or "New"
            agreement = self.env["teim.maintenance.agreement"].browse(vals.get("agreement_id"))
            if agreement:
                vals.setdefault("partner_id", agreement.partner_id.id)
                vals.setdefault("brand_id", agreement.brand_id.id)
                vals.setdefault("previous_end_date", agreement.end_date)
        return super().create(vals_list)

    @api.onchange("agreement_id")
    def _onchange_agreement_id(self):
        if self.agreement_id:
            self.partner_id = self.agreement_id.partner_id
            self.brand_id = self.agreement_id.brand_id
            self.previous_end_date = self.agreement_id.end_date

    @api.constrains("extra_months")
    def _check_extra_months(self):
        for extension in self:
            if extension.extra_months <= 0:
                raise ValidationError(_("The extension must be at least one month."))

    def action_confirm(self):
        for extension in self:
            if extension.state == "confirmed":
                continue
            agreement = extension.agreement_id
            if not agreement.partner_id:
                raise UserError(_("Set the customer on the maintenance agreement before extending it."))
            start = agreement.end_date or fields.Date.context_today(self)
            new_end = start + relativedelta(months=extension.extra_months)
            agreement.duration_months += extension.extra_months
            agreement.end_date = new_end
            if agreement.sale_order_id:
                agreement.sale_order_id.with_context(teim_skip_subscription_gate=True).write({
                    "end_date": new_end,
                })
            if agreement.elevator_project_id:
                agreement.elevator_project_id.maintenance_contract_end_date = new_end
                agreement.elevator_project_id._teim_create_monthly_service_tasks()
            extension.write({
                "previous_end_date": start,
                "new_end_date": new_end,
                "state": "confirmed",
            })
            agreement.message_post(
                body=_(
                    "Contract extended by %(months)s months until %(date)s (%(extension)s)."
                ) % {
                    "months": extension.extra_months,
                    "date": fields.Date.to_string(new_end),
                    "extension": extension.name,
                },
                subtype_xmlid="mail.mt_note",
            )
        return True
