from odoo import fields, models, _
from odoo.exceptions import UserError


class TeimBelow5000ConvertWizard(models.TransientModel):
    _name = "teim.below5000.convert.wizard"
    _description = "Convert Below 5,000 Service Requests"

    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        required=True,
        readonly=True,
        ondelete="cascade",
    )
    line_ids = fields.One2many(
        comodel_name="teim.below5000.convert.wizard.line",
        inverse_name="wizard_id",
        string="Service Requests",
    )

    def action_convert(self):
        self.ensure_one()
        selected = self.line_ids.filtered("include").mapped("service_request_id")
        if not selected:
            raise UserError(_("Select at least one below-5,000 service request."))
        project = self.elevator_project_id
        agreement = project.maintenance_agreement_id
        if not agreement:
            raise UserError(_("Receive a maintenance agreement before converting below-5,000 service requests."))
        if not agreement.partner_id and not project.partner_id:
            raise UserError(_("Set the customer on the maintenance agreement before converting."))
        order = agreement.sale_order_id or agreement._teim_create_sale_order()
        if order.state == "cancel":
            raise UserError(_("The maintenance agreement quotation is cancelled."))
        if order.state not in ("draft", "sent", "sale"):
            raise UserError(_("The maintenance agreement quotation is locked."))
        for request in selected:
            request._teim_convert_below_5000_to_agreement_order(order)
        return {
            "type": "ir.actions.act_window",
            "name": _("Maintenance Agreement Quotation"),
            "res_model": "sale.order",
            "res_id": order.id,
            "view_mode": "form",
            "target": "current",
        }


class TeimBelow5000ConvertWizardLine(models.TransientModel):
    _name = "teim.below5000.convert.wizard.line"
    _description = "Below 5,000 Convert Wizard Line"

    wizard_id = fields.Many2one(
        comodel_name="teim.below5000.convert.wizard",
        required=True,
        ondelete="cascade",
    )
    include = fields.Boolean(string="Include", default=True)
    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        required=True,
        ondelete="cascade",
    )
    unit_id = fields.Many2one(related="service_request_id.unit_id")
    request_type = fields.Selection(related="service_request_id.request_type")
    billable_amount = fields.Monetary(related="service_request_id.billable_amount")
    currency_id = fields.Many2one(related="service_request_id.currency_id")
    state = fields.Selection(related="service_request_id.state")
