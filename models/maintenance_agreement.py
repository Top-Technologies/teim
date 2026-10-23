from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command


class TeimMaintenanceAgreement(models.Model):
    _name = "teim.maintenance.agreement"
    _description = "Maintenance Agreement"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        string="Agreement No.",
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
    currency_id = fields.Many2one(
        related="elevator_project_id.currency_id",
        store=True,
        readonly=True,
    )
    territory_id = fields.Many2one(
        related="elevator_project_id.territory_id",
        readonly=True,
    )
    fee = fields.Monetary(
        string="Monthly Fee",
        currency_field="currency_id",
        default=0.0,
        tracking=True,
        required=True,
    )
    duration_months = fields.Integer(
        string="Contract Term (months)",
        default=12,
        required=True,
        tracking=True,
    )
    sale_order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Subscription",
        copy=False,
        readonly=True,
        index=True,
    )
    sign_request_id = fields.Many2one(
        comodel_name="sign.request",
        string="Sign Request",
        copy=False,
        readonly=True,
    )
    contract_signed = fields.Boolean(
        string="Contract Signed",
        copy=False,
        tracking=True,
    )
    maintenance_start_date = fields.Date(
        related="elevator_project_id.maintenance_start_date",
        string="Maintenance Start",
        readonly=False,
    )
    start_date = fields.Date(string="Start Date", readonly=True, tracking=True)
    end_date = fields.Date(string="End Date", readonly=True, tracking=True)
    state = fields.Selection(
        selection=[
            ("received", "Received"),
            ("suspended", "Suspended"),
            ("active", "Active"),
        ],
        default="received",
        required=True,
        tracking=True,
        copy=False,
    )
    subscription_status = fields.Selection(
        selection=[
            ("draft", "Quotation"),
            ("active", "Active"),
            ("suspended", "Suspended"),
            ("closed", "Closed"),
        ],
        string="Subscription Status",
        compute="_compute_subscription_status",
    )
    invoice_count = fields.Integer(compute="_compute_invoice_count")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.maintenance.agreement"
                ) or "New"
        return super().create(vals_list)

    @api.constrains("elevator_project_id", "state")
    def _check_one_open_agreement(self):
        open_states = ("received", "suspended", "active")
        for agreement in self.filtered(lambda item: item.state in open_states):
            duplicate = self.search_count([
                ("elevator_project_id", "=", agreement.elevator_project_id.id),
                ("state", "in", open_states),
                ("id", "!=", agreement.id),
            ])
            if duplicate:
                raise ValidationError(
                    _("This elevator already has an open maintenance agreement.")
                )

    @api.constrains("duration_months")
    def _check_duration(self):
        for agreement in self:
            if agreement.duration_months <= 0:
                raise ValidationError(_("The contract term must be at least one month."))

    @api.depends("sale_order_id.subscription_state")
    def _compute_subscription_status(self):
        mapping = {
            "1_draft": "draft",
            "2_renewal": "draft",
            "3_progress": "active",
            "4_paused": "suspended",
            "5_renewed": "closed",
            "6_churn": "closed",
            "7_upsell": "draft",
        }
        for agreement in self:
            order = agreement.sudo().sale_order_id
            agreement.subscription_status = mapping.get(order.subscription_state, False)

    @api.depends("sale_order_id.invoice_ids")
    def _compute_invoice_count(self):
        for agreement in self:
            agreement.invoice_count = len(agreement.sudo().sale_order_id.invoice_ids)

    def action_confirm_subscription(self):
        """Confirm the subscription, then leave it suspended until signed and paid."""
        for agreement in self:
            if agreement.state == "active":
                continue
            if agreement.currency_id.is_zero(agreement.fee):
                raise UserError(_("Set the monthly maintenance fee before confirming."))
            order = agreement.sale_order_id or agreement._teim_create_subscription()
            if order.state in ("draft", "sent"):
                order.with_context(teim_defer_subscription_gate=True).action_confirm()
            order._teim_apply_maintenance_gate()
        return True

    def action_contract_signed(self):
        self.ensure_one()
        self.contract_signed = True
        sign_request = self._teim_send_sign_request()
        if self.sale_order_id.state == "sale":
            self.sale_order_id._teim_apply_maintenance_gate()
        if not sign_request:
            return True
        return {
            "type": "ir.actions.act_window",
            "name": _("Sign Agreement"),
            "res_model": "sign.request",
            "res_id": sign_request.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_contract_not_signed(self):
        for agreement in self:
            agreement.contract_signed = False
            if agreement.sale_order_id.state == "sale":
                agreement.sale_order_id._teim_apply_maintenance_gate()
        return True

    def action_view_subscription(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Subscription"),
            "res_model": "sale.order",
            "res_id": self.sale_order_id.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_view_invoices(self):
        self.ensure_one()
        invoices = self.sale_order_id.invoice_ids
        action = {
            "type": "ir.actions.act_window",
            "name": _("Recurring Invoices"),
            "res_model": "account.move",
            "target": "current",
        }
        if len(invoices) == 1:
            action.update({"view_mode": "form", "res_id": invoices.id})
        else:
            action.update({
                "view_mode": "list,form",
                "domain": [("id", "in", invoices.ids)],
            })
        return action

    def _teim_create_subscription(self, start=None):
        self.ensure_one()
        product = self.env.ref("teim.product_elevator_maintenance").product_variant_id
        plan = self.env.ref("teim.plan_maintenance_monthly")
        start = start or fields.Date.context_today(self)
        end = start + relativedelta(months=self.duration_months) - relativedelta(days=1)
        order = self.env["sale.order"].sudo().with_context(
            teim_defer_subscription_gate=True,
        ).create({
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            "plan_id": plan.id,
            "start_date": start,
            "end_date": end,
            "origin": self.name,
            "teim_maintenance_agreement_id": self.id,
            "order_line": [Command.create({
                "product_id": product.id,
                "product_uom_qty": 1,
                "price_unit": self.fee,
                "name": _("%s — %s") % (
                    product.display_name,
                    self.elevator_project_id.site_name or self.elevator_project_id.name,
                ),
            })],
        })
        line = order.order_line.filtered(lambda item: not item.display_type)[:1]
        if line and line.currency_id.compare_amounts(line.price_unit, self.fee) != 0:
            line.price_unit = self.fee
        if order.start_date != start or order.end_date != end:
            order.with_context(teim_skip_subscription_gate=True).write({
                "start_date": start,
                "end_date": end,
            })
        self.sale_order_id = order.id
        self.start_date = start
        self.end_date = end
        return order

    def _teim_send_sign_request(self):
        self.ensure_one()
        if self.sign_request_id:
            return self.sign_request_id
        template = self.env["sign.template"].search([], limit=1)
        if not template:
            self.message_post(
                body=_(
                    "No Sign template is configured. The agreement was marked signed "
                    "without a signature request."
                ),
                subtype_xmlid="mail.mt_note",
            )
            return self.env["sign.request"]
        roles = template.sign_item_ids.responsible_id
        default_role = self.env.ref("sign.sign_item_role_default", raise_if_not_found=False)
        if not roles and default_role:
            roles = default_role
        if not roles:
            self.message_post(
                body=_("The Sign template has no signer role, so no signature request was sent."),
                subtype_xmlid="mail.mt_note",
            )
            return self.env["sign.request"]
        try:
            sign_request = self.env["sign.request"].with_context(no_sign_mail=True).create({
                "template_id": template.id,
                "reference": self.name,
                "subject": _("Maintenance agreement %s") % self.name,
                "request_item_ids": [
                    Command.create({
                        "partner_id": self.partner_id.id,
                        "role_id": role.id,
                        "mail_sent_order": sequence,
                    })
                    for sequence, role in enumerate(roles, start=1)
                ],
            })
        except (UserError, ValidationError) as error:
            self.message_post(
                body=_("The signature request was not created: %s") % error,
                subtype_xmlid="mail.mt_note",
            )
            return self.env["sign.request"]
        self.sign_request_id = sign_request.id
        return sign_request

    def _teim_opening_invoice(self):
        self.ensure_one()
        invoices = self.sale_order_id.invoice_ids.filtered(
            lambda move: move.state == "posted" and move.move_type == "out_invoice"
        )
        return invoices.sorted(lambda move: (move.invoice_date or move.date, move.id))[:1]

    def _teim_ready_for_maintenance(self):
        self.ensure_one()
        invoice = self._teim_opening_invoice()
        return bool(
            self.contract_signed
            and invoice
            and invoice.payment_state in ("paid", "in_payment")
        )

    def _teim_ensure_term(self):
        self.ensure_one()
        order = self.sale_order_id
        if not order:
            return
        start = order.start_date or fields.Date.context_today(self)
        end = order.end_date or (
            start + relativedelta(months=self.duration_months) - relativedelta(days=1)
        )
        vals = {}
        if order.start_date != start:
            vals["start_date"] = start
        if order.end_date != end:
            vals["end_date"] = end
        if vals:
            order.with_context(teim_skip_subscription_gate=True).write(vals)
        if self.start_date != start or self.end_date != end:
            self.write({"start_date": start, "end_date": end})

    def _teim_ensure_first_invoice(self):
        self.ensure_one()
        order = self.sale_order_id
        if not order or order.state != "sale":
            return self.env["account.move"]
        posted = order.invoice_ids.filtered(
            lambda move: move.state == "posted" and move.move_type == "out_invoice"
        )
        if posted:
            missing = posted.filtered(lambda move: not move.teim_elevator_project_id)
            if missing:
                missing.write({"teim_elevator_project_id": self.elevator_project_id.id})
            return posted
        order.order_line._reset_subscription_qty_to_invoice()
        invoices = order.sudo()._create_invoices()
        if not invoices:
            raise UserError(
                _("The subscription could not create the first maintenance invoice.")
            )
        invoices.write({"teim_elevator_project_id": self.elevator_project_id.id})
        invoices.sudo().action_post()
        return invoices

    def _teim_apply_gate(self):
        if self.env.context.get("teim_in_maintenance_gate"):
            return
        agreements = self.with_context(teim_in_maintenance_gate=True)
        for agreement in agreements:
            order = agreement.sale_order_id
            if not order or order.state != "sale" or not order.is_subscription:
                continue
            if order.subscription_state in ("5_renewed", "6_churn"):
                continue
            agreement._teim_ensure_term()
            agreement._teim_ensure_first_invoice()
            if agreement._teim_ready_for_maintenance():
                agreement._teim_mark_active()
            else:
                agreement._teim_mark_suspended()

    def _teim_mark_suspended(self):
        self.ensure_one()
        order = self.sale_order_id
        was_active = self.state == "active"
        already_suspended = self.state == "suspended" and order.subscription_state == "4_paused"
        if order.subscription_state == "3_progress":
            order.with_context(teim_skip_subscription_gate=True).pause_subscription()
        if self.state != "suspended":
            self.state = "suspended"
        project = self.elevator_project_id
        if was_active or project.maintenance_contract_start_date or project.maintenance_contract_end_date:
            project.write({
                "maintenance_contract_start_date": False,
                "maintenance_contract_end_date": False,
            })
        if already_suspended:
            return
        self.message_post(
            body=_(
                "Subscription %(subscription)s is suspended. Maintenance starts "
                "after the agreement is signed and the opening invoice is paid."
            ) % {"subscription": order.display_name},
            subtype_xmlid="mail.mt_note",
        )

    def _teim_mark_active(self):
        self.ensure_one()
        order = self.sale_order_id
        already_active = self.state == "active" and order.subscription_state == "3_progress"
        if order.subscription_state == "4_paused":
            order.with_context(teim_skip_subscription_gate=True).resume_subscription()
        start = order.start_date
        end = order.end_date
        vals = {}
        if self.state != "active":
            vals["state"] = "active"
        if self.start_date != start:
            vals["start_date"] = start
        if self.end_date != end:
            vals["end_date"] = end
        if vals:
            self.write(vals)
        project = self.elevator_project_id
        project_vals = {}
        if project.maintenance_contract_start_date != start:
            project_vals["maintenance_contract_start_date"] = start
        if project.maintenance_contract_end_date != end:
            project_vals["maintenance_contract_end_date"] = end
        if not project.maintenance_start_date:
            project_vals["maintenance_start_date"] = start
        if project_vals:
            project.write(project_vals)
        elif not already_active:
            project._teim_schedule_next_visit()
        if project.maintenance_equipment_id:
            project.maintenance_equipment_id._teim_ensure_preventive_schedule()
        if already_active:
            return
        self.message_post(
            body=_(
                "Maintenance is active. Subscription %(subscription)s will keep "
                "creating recurring invoices, and preventive work is scheduled."
            ) % {"subscription": order.display_name},
            subtype_xmlid="mail.mt_note",
        )


class SignRequest(models.Model):
    _inherit = "sign.request"

    def write(self, vals):
        result = super().write(vals)
        if vals.get("state") == "signed":
            agreements = self.env["teim.maintenance.agreement"].search([
                ("sign_request_id", "in", self.ids),
                ("contract_signed", "=", False),
            ])
            if agreements:
                agreements.write({"contract_signed": True})
                agreements.sale_order_id._teim_apply_maintenance_gate()
        return result
