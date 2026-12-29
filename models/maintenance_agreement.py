from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command

TERM_DISCOUNTS = {
    3: 0.0,
    6: 1.0,
    12: 3.0,
}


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
        required=False,
        ondelete="restrict",
        index=True,
        tracking=True,
    )
    lead_id = fields.Many2one(
        related="elevator_project_id.lead_id",
        store=True,
        readonly=True,
    )
    unit_project_ids = fields.Many2many(
        comodel_name="teim.elevator.project",
        relation="teim_maintenance_agreement_unit_rel",
        column1="agreement_id",
        column2="project_id",
        string="Covered Units",
        copy=False,
    )
    unit_count = fields.Integer(
        string="Unit Count",
        compute="_compute_unit_count",
        store=True,
        readonly=False,
        default=1,
        tracking=True,
        help="Number of lift units priced on this project agreement.",
    )
    outside_project = fields.Boolean(
        string="Outside Project",
        compute="_compute_outside_project",
        store=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        compute="_compute_partner_id",
        store=True,
        readonly=False,
        tracking=True,
    )
    brand_id = fields.Many2one(
        comodel_name="teim.brand",
        string="Brand",
        compute="_compute_brand_id",
        store=True,
        readonly=False,
        tracking=True,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        compute="_compute_company_id",
        store=True,
        readonly=False,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id",
        store=True,
        readonly=True,
    )
    territory_id = fields.Many2one(
        comodel_name="teim.territory",
        string="Territory",
        compute="_compute_territory_id",
        store=True,
        readonly=False,
    )
    team_leader_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Team Leader",
        related="territory_id.team_leader_id",
        store=True,
        readonly=True,
    )
    reference_number = fields.Char(
        related="elevator_project_id.reference_number",
        string="VTS Reference number",
        readonly=True,
    )
    commission_no = fields.Char(
        related="elevator_project_id.commission_no",
        string="Commission No",
        readonly=True,
    )
    fee = fields.Monetary(
        string="Monthly Fee per Unit",
        currency_field="currency_id",
        default=0.0,
        tracking=True,
        required=True,
    )
    monthly_amount = fields.Monetary(
        string="Monthly Total",
        currency_field="currency_id",
        compute="_compute_payment_amounts",
        store=True,
    )
    duration_months = fields.Integer(
        string="Contract Term (months)",
        default=12,
        required=True,
        tracking=True,
    )
    discount_percent = fields.Float(
        string="Discount (%)",
        compute="_compute_payment_amounts",
        store=True,
    )
    amount_untaxed = fields.Monetary(
        string="Term Amount",
        currency_field="currency_id",
        compute="_compute_payment_amounts",
        store=True,
    )
    amount_total = fields.Monetary(
        string="Total Payment",
        currency_field="currency_id",
        compute="_compute_payment_amounts",
        store=True,
    )
    sale_order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Quotation",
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
        string="Maintenance Start",
        compute="_compute_maintenance_start_date",
        inverse="_inverse_maintenance_start_date",
        store=True,
        readonly=False,
    )
    start_date = fields.Date(string="Start Date", readonly=True, tracking=True)
    end_date = fields.Date(string="End Date", readonly=True, tracking=True)
    extension_ids = fields.One2many(
        comodel_name="teim.contract.extension",
        inverse_name="agreement_id",
        string="Contract Extensions",
    )
    extension_count = fields.Integer(compute="_compute_extension_count")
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
    sale_order_status = fields.Selection(
        selection=[
            ("draft", "Quotation"),
            ("sent", "Quotation Sent"),
            ("sale", "Sales Order"),
            ("cancel", "Cancelled"),
        ],
        string="Quotation Status",
        compute="_compute_sale_order_status",
    )
    invoice_count = fields.Integer(compute="_compute_invoice_count")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.maintenance.agreement"
                ) or "New"
        agreements = super().create(vals_list)
        agreements._teim_sync_unit_projects()
        agreements._check_one_open_agreement()
        agreements._teim_ensure_quotation()
        return agreements

    def write(self, vals):
        result = super().write(vals)
        if "elevator_project_id" in vals:
            self._teim_sync_unit_projects()
        if {"partner_id", "elevator_project_id"} & set(vals):
            self._teim_ensure_quotation()
        if {"fee", "unit_count", "duration_months"} & set(vals):
            self._teim_sync_draft_sale_line()
        return result

    def _teim_building_projects(self):
        self.ensure_one()
        project = self.elevator_project_id
        if not project:
            return self.env["teim.elevator.project"]
        return project

    def _teim_sync_unit_projects(self):
        for agreement in self:
            projects = agreement._teim_building_projects()
            if set(agreement.unit_project_ids.ids) != set(projects.ids):
                agreement.unit_project_ids = projects
            agreement._teim_sync_draft_sale_line()
            if agreement.state == "active" and agreement.start_date and agreement.end_date:
                for project in projects:
                    project_vals = {}
                    if project.maintenance_contract_start_date != agreement.start_date:
                        project_vals["maintenance_contract_start_date"] = agreement.start_date
                    if project.maintenance_contract_end_date != agreement.end_date:
                        project_vals["maintenance_contract_end_date"] = agreement.end_date
                    if not project.maintenance_start_date:
                        project_vals["maintenance_start_date"] = agreement.start_date
                    if project_vals:
                        project.write(project_vals)

    def _teim_month_line_commands(self, start=None):
        self.ensure_one()
        product = self.env.ref("teim.product_elevator_maintenance").product_variant_id
        start = start or self.start_date or fields.Date.context_today(self)
        discount = TERM_DISCOUNTS.get(self.duration_months, 0.0)
        units = self.unit_count or 1
        commands = [Command.create({
            "display_type": "line_section",
            "name": _("Monthly Maintenance"),
        })]
        for index in range(self.duration_months or 0):
            month_date = start + relativedelta(months=index)
            commands.append(Command.create({
                "product_id": product.id,
                "product_uom_qty": units,
                "price_unit": self.fee,
                "discount": discount,
                "name": month_date.strftime("%B %Y"),
                "teim_maintenance_month": month_date.replace(day=1),
            }))
        commands.append(Command.create({
            "display_type": "line_note",
            "name": _("Total: %(months)s months") % {"months": self.duration_months or 0},
        }))
        return commands

    def _teim_rebuild_month_lines(self, order):
        self.ensure_one()
        product = self.env.ref("teim.product_elevator_maintenance").product_variant_id
        maintenance_lines = order.order_line.filtered(
            lambda line: (
                line.teim_maintenance_month
                or (line.display_type == "line_section" and line.name == _("Monthly Maintenance"))
                or (line.display_type == "line_note" and (line.name or "").startswith(_("Total:")))
                or (
                    not line.display_type
                    and not line.teim_service_request_id
                    and line.product_id == product
                )
            )
        )
        if maintenance_lines:
            maintenance_lines.with_context(teim_skip_subscription_gate=True).unlink()
        order.with_context(teim_skip_subscription_gate=True).write({
            "order_line": self._teim_month_line_commands(self.start_date),
        })

    def _teim_sync_draft_sale_line(self):
        for agreement in self:
            order = agreement.sale_order_id
            if not order or order.state not in ("draft", "sent"):
                continue
            agreement._teim_rebuild_month_lines(order)

    @api.depends("unit_project_ids", "elevator_project_id", "state")
    def _compute_unit_count(self):
        for agreement in self:
            if agreement.elevator_project_id and (
                agreement.state == "received" or not agreement.unit_count
            ):
                agreement.unit_count = len(agreement.elevator_project_id.unit_ids) or len(agreement.unit_project_ids) or 1
            elif not agreement.unit_count:
                agreement.unit_count = 1

    @api.depends("elevator_project_id")
    def _compute_outside_project(self):
        for agreement in self:
            agreement.outside_project = not agreement.elevator_project_id

    @api.depends("elevator_project_id", "elevator_project_id.partner_id")
    def _compute_partner_id(self):
        for agreement in self:
            if agreement.elevator_project_id:
                agreement.partner_id = agreement.elevator_project_id.partner_id
            else:
                agreement.partner_id = agreement.partner_id

    @api.depends("elevator_project_id", "elevator_project_id.brand")
    def _compute_brand_id(self):
        for agreement in self:
            if agreement.elevator_project_id:
                agreement.brand_id = agreement.elevator_project_id.brand
            else:
                agreement.brand_id = agreement.brand_id

    @api.depends("elevator_project_id", "elevator_project_id.company_id")
    def _compute_company_id(self):
        for agreement in self:
            if agreement.elevator_project_id:
                agreement.company_id = agreement.elevator_project_id.company_id
            else:
                agreement.company_id = agreement.company_id or self.env.company

    @api.depends("elevator_project_id", "elevator_project_id.territory_id")
    def _compute_territory_id(self):
        for agreement in self:
            if agreement.elevator_project_id:
                agreement.territory_id = agreement.elevator_project_id.territory_id
            else:
                agreement.territory_id = agreement.territory_id

    @api.depends("elevator_project_id", "elevator_project_id.maintenance_start_date")
    def _compute_maintenance_start_date(self):
        for agreement in self:
            if agreement.elevator_project_id:
                agreement.maintenance_start_date = agreement.elevator_project_id.maintenance_start_date
            else:
                agreement.maintenance_start_date = agreement.maintenance_start_date

    def _inverse_maintenance_start_date(self):
        for agreement in self:
            if agreement.elevator_project_id:
                agreement.elevator_project_id.maintenance_start_date = agreement.maintenance_start_date

    @api.depends("extension_ids")
    def _compute_extension_count(self):
        for agreement in self:
            agreement.extension_count = len(agreement.extension_ids)

    @api.constrains("elevator_project_id", "partner_id", "brand_id")
    def _check_outside_project_fields(self):
        for agreement in self:
            if agreement.elevator_project_id:
                continue
            if not agreement.partner_id:
                raise ValidationError(_("Set the customer on a maintenance agreement created outside a project."))
            if not agreement.brand_id:
                raise ValidationError(_("Set the brand on a maintenance agreement created outside a project."))

    @api.constrains("unit_count")
    def _check_unit_count(self):
        for agreement in self:
            if agreement.unit_count <= 0:
                raise ValidationError(_("The agreement must cover at least one unit."))

    @api.constrains("elevator_project_id", "unit_project_ids", "state")
    def _check_one_open_agreement(self):
        open_states = ("received", "suspended", "active")
        for agreement in self.filtered(lambda item: item.state in open_states and item.elevator_project_id):
            covered = agreement.unit_project_ids or agreement.elevator_project_id
            duplicate = self.search([
                ("state", "in", open_states),
                ("id", "!=", agreement.id),
                "|",
                ("elevator_project_id", "in", covered.ids),
                ("unit_project_ids", "in", covered.ids),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    _("This project already has an open maintenance agreement.")
                )

    @api.constrains("duration_months")
    def _check_duration(self):
        for agreement in self:
            if agreement.duration_months <= 0:
                raise ValidationError(_("The contract term must be at least one month."))

    @api.depends("fee", "unit_count", "duration_months", "currency_id")
    def _compute_payment_amounts(self):
        for agreement in self:
            discount = TERM_DISCOUNTS.get(agreement.duration_months, 0.0)
            units = agreement.unit_count or 1
            monthly = (agreement.fee or 0.0) * units
            untaxed = monthly * (agreement.duration_months or 0)
            agreement.monthly_amount = monthly
            agreement.discount_percent = discount
            agreement.amount_untaxed = untaxed
            agreement.amount_total = untaxed * (1.0 - discount / 100.0)

    @api.depends("sale_order_id.state")
    def _compute_sale_order_status(self):
        for agreement in self:
            agreement.sale_order_status = agreement.sudo().sale_order_id.state or False

    @api.depends("sale_order_id.invoice_ids")
    def _compute_invoice_count(self):
        for agreement in self:
            agreement.invoice_count = len(agreement.sudo().sale_order_id.invoice_ids)

    def action_confirm_subscription(self):
        return self.action_confirm_sale_order()

    def action_confirm_sale_order(self):
        """Keep the maintenance document as a quotation. Do not confirm or invoice it."""
        return self.action_create_quotation()

    def action_create_quotation(self):
        self.ensure_one()
        if not self.partner_id:
            raise UserError(_("Set the customer before creating the maintenance quotation."))
        self._teim_ensure_quotation()
        if self.sale_order_id:
            self._teim_sync_draft_sale_line()
        return self.action_view_sale_order()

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
        return self.action_view_sale_order()

    def action_view_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_("No quotation is linked to this maintenance agreement."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Quotation"),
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
            "name": _("Invoices"),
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
        return self._teim_create_sale_order(start=start)

    def _teim_ensure_quotation(self):
        for agreement in self:
            if agreement.sale_order_id or not agreement.partner_id:
                continue
            agreement._teim_create_sale_order()

    def _teim_create_sale_order(self, start=None):
        self.ensure_one()
        product = self.env.ref("teim.product_elevator_maintenance").product_variant_id
        start = start or fields.Date.context_today(self)
        end = start + relativedelta(months=self.duration_months) - relativedelta(days=1)
        site_label = (
            self.elevator_project_id.site_name
            or self.elevator_project_id.name
            if self.elevator_project_id
            else self.partner_id.name
        )
        order = self.env["sale.order"].sudo().create({
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            "origin": self.name,
            "teim_maintenance_agreement_id": self.id,
            "note": _("%(product)s — %(site)s (%(units)s units, %(months)s months)") % {
                "product": product.display_name,
                "site": site_label,
                "units": self.unit_count or 1,
                "months": self.duration_months,
            },
            "order_line": self._teim_month_line_commands(start),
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
        start = self.start_date or fields.Date.context_today(self)
        end = self.end_date or (
            start + relativedelta(months=self.duration_months) - relativedelta(days=1)
        )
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
            if self.elevator_project_id:
                missing = posted.filtered(lambda move: not move.teim_elevator_project_id)
                if missing:
                    missing.write({"teim_elevator_project_id": self.elevator_project_id.id})
            return posted
        if order.is_subscription:
            order.order_line._reset_subscription_qty_to_invoice()
        invoices = order.sudo()._create_invoices()
        if not invoices:
            raise UserError(
                _("The sales order could not create the maintenance invoice.")
            )
        if self.elevator_project_id:
            invoices.write({"teim_elevator_project_id": self.elevator_project_id.id})
        invoices.sudo().action_post()
        return invoices

    def _teim_apply_gate(self):
        if self.env.context.get("teim_in_maintenance_gate"):
            return
        agreements = self.with_context(teim_in_maintenance_gate=True)
        for agreement in agreements:
            order = agreement.sale_order_id
            if not order or order.state != "sale":
                continue
            if order.is_subscription and order.subscription_state in ("5_renewed", "6_churn"):
                continue
            agreement._teim_ensure_term()
            if agreement._teim_ready_for_maintenance():
                agreement._teim_mark_active()
            else:
                agreement._teim_mark_suspended()

    def _teim_mark_suspended(self):
        self.ensure_one()
        order = self.sale_order_id
        was_active = self.state == "active"
        already_suspended = self.state == "suspended"
        if order.is_subscription and order.subscription_state == "3_progress":
            order.with_context(teim_skip_subscription_gate=True).pause_subscription()
        if self.state != "suspended":
            self.state = "suspended"
        projects = self.unit_project_ids or self.elevator_project_id
        for project in projects:
            if was_active or project.maintenance_contract_start_date or project.maintenance_contract_end_date:
                project.write({
                    "maintenance_contract_start_date": False,
                    "maintenance_contract_end_date": False,
                })
        if already_suspended:
            return
        self.message_post(
            body=_(
                "Quotation %(order)s is waiting. Maintenance starts "
                "after the quotation is confirmed, the agreement is signed, and the invoice is paid."
            ) % {"order": order.display_name},
            subtype_xmlid="mail.mt_note",
        )

    def _teim_mark_active(self):
        self.ensure_one()
        order = self.sale_order_id
        already_active = self.state == "active"
        if order.is_subscription and order.subscription_state == "4_paused":
            order.with_context(teim_skip_subscription_gate=True).resume_subscription()
        start = self.start_date or fields.Date.context_today(self)
        end = self.end_date or (
            start + relativedelta(months=self.duration_months) - relativedelta(days=1)
        )
        vals = {}
        if self.state != "active":
            vals["state"] = "active"
        if self.start_date != start:
            vals["start_date"] = start
        if self.end_date != end:
            vals["end_date"] = end
        if vals:
            self.write(vals)
        projects = self.unit_project_ids or self.elevator_project_id
        for project in projects:
            project_vals = {}
            if project.maintenance_contract_start_date != start:
                project_vals["maintenance_contract_start_date"] = start
            if project.maintenance_contract_end_date != end:
                project_vals["maintenance_contract_end_date"] = end
            if not project.maintenance_start_date:
                project_vals["maintenance_start_date"] = start
            if project.state == "no_agreement":
                project_vals["state"] = "warranty"
            if project_vals:
                project.with_context(teim_skip_state_guard=True).write(project_vals)
            elif not already_active:
                project._teim_schedule_next_visit()
            project._teim_create_monthly_service_tasks()
            if project.state == "warranty":
                project.unit_ids.filtered(lambda unit: unit.state == "no_agreement").write({
                    "state": "warranty",
                })
            if project.maintenance_equipment_id:
                project.maintenance_equipment_id._teim_ensure_preventive_schedule()
        if already_active:
            return
        self.message_post(
            body=_(
                "Maintenance is active. Sales order %(order)s is paid, "
                "and preventive work is scheduled."
            ) % {"order": order.display_name},
            subtype_xmlid="mail.mt_note",
        )

    def action_create_contract_extension(self):
        self.ensure_one()
        extension = self.env["teim.contract.extension"].create({
            "agreement_id": self.id,
            "partner_id": self.partner_id.id,
            "brand_id": self.brand_id.id,
        })
        return {
            "type": "ir.actions.act_window",
            "name": _("Contract Extension"),
            "res_model": "teim.contract.extension",
            "res_id": extension.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_view_contract_extensions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Contract Extensions"),
            "res_model": "teim.contract.extension",
            "view_mode": "list,form",
            "domain": [("agreement_id", "=", self.id)],
            "context": {"default_agreement_id": self.id},
        }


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
