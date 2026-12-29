from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare

PARTS_SALE_ORDER_MIN_AMOUNT = 5000.0


class TeimServiceRequest(models.Model):
    _name = "teim.service.request"
    _description = "Service Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(
        string="Request No.",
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
    )
    unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        ondelete="restrict",
        index=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        compute="_compute_partner_id",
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
    state = fields.Selection(
        selection=[
            ("new", "New"),
            ("assigned", "Assigned"),
            ("visit_scheduled", "Visit Scheduled"),
            ("diagnosed", "Diagnosed"),
            ("repair", "Repair"),
            ("parts_used", "Parts Used"),
            ("completed", "Completed"),
            ("customer_approved", "Customer Approved"),
        ],
        default="new",
        required=True,
        tracking=True,
        copy=False,
    )
    request_type = fields.Selection(
        selection="_selection_request_type",
        string="Type",
        default="repair",
        required=True,
        tracking=True,
    )
    callback_day_type = fields.Selection(
        selection=[
            ("normal", "Normal Day"),
            ("holiday", "Holiday"),
            ("weekend", "Weekend"),
        ],
        string="Call Back Day",
        tracking=True,
    )
    callback_date = fields.Date(string="Call Back Date", tracking=True)
    callback_rate = fields.Monetary(
        string="Call Back Rate",
        currency_field="currency_id",
        compute="_compute_callback_rate",
        store=True,
    )
    is_chargeable = fields.Boolean(
        string="Chargeable",
        default=True,
        tracking=True,
        help="Chargeable callbacks can create a sales order. Non-chargeable callbacks skip sales order creation.",
    )
    cost_line_ids = fields.One2many(
        comodel_name="teim.service.cost.line",
        inverse_name="service_request_id",
        string="Costs",
    )
    other_cost = fields.Monetary(
        string="Other Cost",
        currency_field="currency_id",
        compute="_compute_repair_cost",
        store=True,
    )
    territory_id = fields.Many2one(
        comodel_name="teim.territory",
        string="Territory",
        tracking=True,
        copy=False,
    )
    technician_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Technician",
        tracking=True,
        copy=False,
    )
    team_leader_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Team Leader",
        related="territory_id.team_leader_id",
        store=True,
        readonly=True,
    )
    clock_in = fields.Datetime(string="Clock In", copy=False, tracking=True)
    clock_out = fields.Datetime(string="Clock Out", copy=False, tracking=True)
    visit_line_ids = fields.One2many(
        comodel_name="teim.maintenance.visit.line",
        inverse_name="service_request_id",
        string="Maintenance Checklist",
    )
    cpsi_result = fields.Selection(
        selection=[
            ("pass", "Pass"),
            ("fail", "Fail"),
        ],
        string="Audit Result",
        copy=False,
        tracking=True,
    )
    senior_inspector_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Senior Inspector",
        tracking=True,
    )
    audit_line_ids = fields.One2many(
        comodel_name="teim.service.audit.line",
        inverse_name="service_request_id",
        string="Safety Audit",
    )
    forced_repair_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Forced Repair",
        copy=False,
        ondelete="set null",
    )
    source_inspection_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Safety Audit",
        copy=False,
        ondelete="set null",
    )
    customer_signature = fields.Binary(
        string="Customer Signature",
        copy=False,
    )
    certificate_id = fields.Many2one(
        comodel_name="teim.commissioning.certificate",
        string="Safety Certificate",
        copy=False,
        ondelete="set null",
    )
    description = fields.Text(string="Problem Description", required=True)
    assigned_user_id = fields.Many2one("res.users", string="Assigned To", tracking=True)
    helpdesk_ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Helpdesk Ticket",
        copy=False,
        ondelete="set null",
    )
    fsm_task_id = fields.Many2one(
        "project.task",
        string="Field Service Task",
        copy=False,
        ondelete="set null",
    )
    line_ids = fields.One2many(
        comodel_name="teim.service.request.line",
        inverse_name="service_request_id",
        string="Parts Used",
    )
    spare_request_ids = fields.One2many(
        comodel_name="teim.spare.request",
        inverse_name="service_request_id",
        string="Spare Part Requests",
    )
    spare_request_count = fields.Integer(
        compute="_compute_spare_request_count",
    )
    purchase_order_ids = fields.One2many(
        "purchase.order",
        "teim_service_request_id",
        string="Purchase Orders",
    )
    stock_move_ids = fields.One2many(
        "stock.move",
        "teim_service_request_id",
        string="Stock Moves",
    )
    picking_ids = fields.One2many(
        "stock.picking",
        "teim_service_request_id",
        string="Stock Transfers",
    )
    is_under_warranty = fields.Boolean(
        string="Under Warranty",
        compute="_compute_is_under_warranty",
        store=True,
    )
    labor_hours = fields.Float(string="Labor Hours")
    labor_cost = fields.Monetary(
        string="Labor Cost",
        currency_field="currency_id",
        compute="_compute_repair_cost",
        store=True,
    )
    parts_cost = fields.Monetary(
        string="Parts Cost",
        currency_field="currency_id",
        compute="_compute_repair_cost",
        store=True,
    )
    repair_cost = fields.Monetary(
        string="Total Repair Cost",
        currency_field="currency_id",
        compute="_compute_repair_cost",
        store=True,
    )
    invoice_id = fields.Many2one("account.move", string="Invoice", copy=False)
    sale_order_id = fields.Many2one(
        "sale.order",
        string="Sales Order",
        copy=False,
        ondelete="set null",
    )
    timesheet_id = fields.Many2one(
        "account.analytic.line",
        string="Timesheet Reference",
        copy=False,
        domain="[('project_id', '!=', False), '|', ('task_id', '=', fsm_task_id), ('teim_elevator_project_id', '=', elevator_project_id)]",
    )
    parts_from_stock = fields.Boolean(
        string="Parts From Stock",
        compute="_compute_parts_sale_flags",
    )
    parts_sale_amount = fields.Monetary(
        string="Stock Parts Sale Amount",
        currency_field="currency_id",
        compute="_compute_parts_sale_flags",
    )
    billable_amount = fields.Monetary(
        string="Amount",
        currency_field="currency_id",
        compute="_compute_below_5000_flags",
        store=True,
    )
    is_below_5000 = fields.Boolean(
        string="Below 5,000",
        compute="_compute_below_5000_flags",
        store=True,
    )
    below_5000_converted = fields.Boolean(
        string="Converted",
        copy=False,
        readonly=True,
    )
    below_5000_invoiced = fields.Boolean(
        string="Invoiced",
        copy=False,
        readonly=True,
    )
    can_create_parts_sale_order = fields.Boolean(
        compute="_compute_parts_sale_flags",
    )
    has_used_parts = fields.Boolean(
        compute="_compute_has_used_parts",
    )
    has_parts_shortage = fields.Boolean(
        compute="_compute_parts_sale_flags",
    )
    analytic_line_id = fields.Many2one(
        "account.analytic.line",
        string="Analytic Cost Line",
        copy=False,
    )
    sign_request_id = fields.Many2one("sign.request", string="Sign Request", copy=False)

    @api.model
    def _selection_request_type(self):
        selection = [
            ("repair", "Repair"),
            ("callback", "Call Back"),
            ("inspection", "Inspection"),
        ]
        if not self.env.context.get("teim_hide_maintenance_type"):
            selection.append(("maintenance", "Monthly Service"))
        return selection

    @api.depends(
        "elevator_project_id.partner_id",
        "elevator_project_id.owner_id",
        "elevator_project_id.state",
    )
    def _compute_partner_id(self):
        for req in self:
            project = req.elevator_project_id
            if project.state in ("warranty", "no_agreement") and project.owner_id:
                req.partner_id = project.owner_id
            else:
                req.partner_id = project.partner_id

    @api.onchange("timesheet_id")
    def _onchange_timesheet_id(self):
        if self.timesheet_id:
            self.labor_hours = self.timesheet_id.unit_amount

    @api.onchange("callback_date")
    def _onchange_callback_date(self):
        if not self.callback_date or self.callback_day_type == "holiday":
            return
        self.callback_day_type = "weekend" if self.callback_date.weekday() >= 5 else "normal"

    @api.onchange("elevator_project_id")
    def _onchange_elevator_project_id(self):
        project = self.elevator_project_id
        if not project:
            return
        if not self.unit_id or self.unit_id.project_id != project:
            self.unit_id = project.current_unit_id or project.unit_ids[:1]
        self.territory_id = project.territory_id
        if project.territory_id and not self.technician_id:
            self.technician_id = project.territory_id.technician_id

    @api.depends("callback_day_type", "company_id", "request_type")
    def _compute_callback_rate(self):
        Settings = self.env["teim.settings"].sudo()
        for req in self:
            if req.request_type != "callback" or not req.callback_day_type:
                req.callback_rate = 0.0
                continue
            settings = Settings.search([("company_id", "=", req.company_id.id)], limit=1)
            rates = {
                "normal": settings.callback_rate_normal if settings else 0.0,
                "holiday": settings.callback_rate_holiday if settings else 0.0,
                "weekend": settings.callback_rate_weekend if settings else 0.0,
            }
            req.callback_rate = rates.get(req.callback_day_type, 0.0)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.service.request"
                ) or "New"
        requests = super().create(vals_list)
        for req in requests:
            req._teim_apply_project_defaults()
            if not req.helpdesk_ticket_id:
                req._create_helpdesk_ticket()
        return requests

    def _teim_apply_project_defaults(self):
        for req in self:
            project = req.elevator_project_id
            vals = {}
            if project and not req.unit_id:
                unit = project.current_unit_id or project.unit_ids[:1]
                if unit:
                    vals["unit_id"] = unit.id
            if project and not req.territory_id and project.territory_id:
                vals["territory_id"] = project.territory_id.id
            if vals:
                req.write(vals)
            if req.territory_id and not req.technician_id and req.territory_id.technician_id:
                req.technician_id = req.territory_id.technician_id

    @api.depends(
        "line_ids.quantity",
        "line_ids.product_id",
        "line_ids.stock_move_id",
        "currency_id",
        "company_id",
        "is_under_warranty",
        "sale_order_id",
        "parts_cost",
        "elevator_project_id",
        "request_type",
        "is_chargeable",
        "partner_id",
    )
    def _compute_parts_sale_flags(self):
        for req in self:
            stock_lines = req._teim_stock_part_lines()
            amount = req._teim_parts_sale_amount(req.line_ids)
            shortage = req._teim_parts_shortage_lines()
            req.parts_from_stock = bool(stock_lines)
            req.parts_sale_amount = amount
            req.has_parts_shortage = bool(shortage)
            req.can_create_parts_sale_order = req._teim_allows_sale_order() and not req.sale_order_id

    @api.depends("line_ids")
    def _compute_has_used_parts(self):
        for req in self:
            req.has_used_parts = bool(req.line_ids)

    @api.depends(
        "repair_cost",
        "parts_sale_amount",
        "parts_cost",
        "other_cost",
        "labor_cost",
        "line_ids.quantity",
        "line_ids.product_id",
        "cost_line_ids.amount",
    )
    def _compute_below_5000_flags(self):
        for req in self:
            amount = req.repair_cost or (
                (req.parts_cost or 0.0) + (req.labor_cost or 0.0) + (req.other_cost or 0.0)
            ) or req.parts_sale_amount or 0.0
            req.billable_amount = amount
            req.is_below_5000 = (
                float_compare(amount, 0.0, precision_digits=2) > 0
                and float_compare(amount, PARTS_SALE_ORDER_MIN_AMOUNT, precision_digits=2) < 0
            )

    def write(self, vals):
        locked = self.filtered("below_5000_converted")
        protected = {
            "line_ids",
            "cost_line_ids",
            "elevator_project_id",
            "partner_id",
            "request_type",
            "is_chargeable",
            "callback_rate",
        }
        if locked and protected & set(vals):
            raise UserError(_(
                "This below-5,000 service request is already converted to a maintenance agreement quotation."
            ))
        return super().write(vals)

    def _teim_allows_sale_order(self):
        self.ensure_one()
        if self.request_type not in ("repair", "callback", "inspection"):
            return False
        if not self.partner_id:
            return False
        if self.request_type == "callback":
            return bool(self.is_chargeable)
        return not self.is_under_warranty

    def _teim_requires_confirmed_sale_order(self):
        self.ensure_one()
        if self.sale_order_id:
            return True
        return self._teim_allows_sale_order()

    def _teim_stock_part_lines(self):
        self.ensure_one()
        return self.line_ids.filtered("stock_move_id")

    def _teim_parts_source_location(self):
        self.ensure_one()
        picking_type = self.env["stock.picking.type"].search([
            ("code", "=", "outgoing"),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        return picking_type.default_location_src_id or self.env.ref(
            "stock.stock_location_stock", raise_if_not_found=False
        )

    def _teim_parts_shortage_lines(self):
        self.ensure_one()
        location = self._teim_parts_source_location()
        shortage = self.env["teim.service.request.line"]
        for line in self.line_ids.filtered(lambda item: item.product_id and not item.stock_move_id):
            available = line.product_id.with_context(
                location=location.id if location else False
            ).qty_available
            if float_compare(available, line.quantity, precision_rounding=line.product_uom_id.rounding or 0.01) < 0:
                shortage |= line
        return shortage

    def _teim_parts_sale_amount(self, lines=None):
        self.ensure_one()
        lines = self.line_ids if lines is None else lines
        company = self.company_id or self.env.company
        company_currency = company.currency_id
        currency = self.currency_id or company_currency
        today = fields.Date.context_today(self)
        amount = 0.0
        for line in lines:
            price = line.product_id.lst_price if line.product_id else 0.0
            amount += price * line.quantity
        if company_currency and currency and company_currency != currency:
            amount = company_currency._convert(amount, currency, company, today)
        return amount

    @api.depends(
        "line_ids.subtotal",
        "cost_line_ids.amount",
        "request_type",
        "callback_rate",
        "timesheet_id.unit_amount",
        "labor_hours",
    )
    def _compute_repair_cost(self):
        for req in self:
            parts = sum(req.line_ids.mapped("subtotal"))
            other = sum(req.cost_line_ids.mapped("amount"))
            hours = req.timesheet_id.unit_amount if req.timesheet_id else (req.labor_hours or 0.0)
            labor = 0.0
            if req.request_type == "callback":
                labor = (req.callback_rate or 0.0) * hours
            req.parts_cost = parts
            req.labor_cost = labor
            req.other_cost = other
            req.repair_cost = parts + labor + other

    @api.depends(
        "unit_id.warranty_start_date",
        "unit_id.warranty_end_date",
        "elevator_project_id.warranty_start_date",
        "elevator_project_id.warranty_end_date",
    )
    def _compute_is_under_warranty(self):
        today = fields.Date.context_today(self)
        for req in self:
            unit = req.unit_id
            start = unit.warranty_start_date if unit else req.elevator_project_id.warranty_start_date
            end = unit.warranty_end_date if unit else req.elevator_project_id.warranty_end_date
            req.is_under_warranty = bool(start and end and start <= today <= end)

    def _teim_agreement_sale_order(self):
        self.ensure_one()
        agreement = self.elevator_project_id.maintenance_agreement_id
        return agreement.sale_order_id if agreement else self.env["sale.order"]

    def _create_helpdesk_ticket(self):
        if "helpdesk.ticket" not in self.env:
            return
        for req in self:
            if req.helpdesk_ticket_id:
                continue
            team = self.env["helpdesk.team"].search([], limit=1)
            ticket = self.env["helpdesk.ticket"].create({
                "name": f"{req.name}: {req.description[:80] if req.description else ''}",
                "partner_id": req.partner_id.id,
                "team_id": team.id if team else False,
                "description": req.description,
                "teim_elevator_project_id": req.elevator_project_id.id,
                "teim_service_request_id": req.id,
            })
            req.helpdesk_ticket_id = ticket.id

    def action_assign(self):
        for req in self:
            if not req.assigned_user_id:
                raise UserError(_("Please assign a user before proceeding."))
            req.state = "assigned"

    def action_schedule_visit(self):
        for req in self:
            req.state = "visit_scheduled"
            if req.request_type == "inspection":
                req._create_inspection_work_order()
            elif req.request_type == "maintenance":
                req._create_maintenance_work_order()
            else:
                req._create_fsm_task()

    def _teim_require_cpsi_pass(self):
        for req in self.filtered(lambda item: item.request_type == "inspection"):
            if req.cpsi_result != "pass":
                raise UserError(_(
                    "SIAS / CPSI inspection cannot be skipped. Record Pass before closing this maintenance."
                ))

    def action_cpsi_pass(self):
        for req in self.filtered(lambda item: item.request_type == "inspection"):
            req._teim_create_audit_checklist()
            if not req.senior_inspector_id:
                raise UserError(_("Name the senior inspector before recording the safety audit."))
            if not req.audit_line_ids or req.audit_line_ids.filtered(lambda line: not line.is_checked):
                raise UserError(_("Complete the safety audit checklist before recording Pass."))
            if req.forced_repair_id and req.forced_repair_id.state != "customer_approved":
                raise UserError(_("Complete the forced repair before this safety audit can pass."))
            req.cpsi_result = "pass"
            req._teim_set_equipment_service_status("in_service")
            req._teim_issue_safety_certificate()
            if req.fsm_task_id:
                req.fsm_task_id.sudo().with_context(teim_skip_qc_gate=True, teim_allow_payment_lock=True).write({
                    "teim_preparation_result": "pass",
                    "state": "1_done",
                    "teim_progress": 100.0,
                })
            req.message_post(body=_("Safety audit passed. Certificate %s issued.") % req.certificate_id.name)

    def action_cpsi_fail(self):
        for req in self.filtered(lambda item: item.request_type == "inspection"):
            if not req.senior_inspector_id:
                raise UserError(_("Name the senior inspector before recording the safety audit."))
            req.cpsi_result = "fail"
            req._teim_set_equipment_service_status("out_of_service")
            repair = req._teim_force_repair()
            req._teim_request_priority_spare_parts(repair)
            if req.fsm_task_id:
                req.fsm_task_id.sudo().with_context(teim_skip_qc_gate=True, teim_allow_payment_lock=True).write({
                    "teim_preparation_result": "fail",
                })
            req.message_post(body=_(
                "Safety audit failed. Equipment is out of service. Forced repair %s was opened."
            ) % repair.name)

    def _teim_issue_safety_certificate(self):
        self.ensure_one()
        if self.certificate_id:
            return self.certificate_id
        certificate = self.env["teim.commissioning.certificate"].sudo().create({
            "elevator_project_id": self.elevator_project_id.id,
            "round": "audit",
            "task_id": self.fsm_task_id.id,
            "state": "passed",
            "test_results_summary": "pass",
            "test_date": fields.Date.context_today(self),
            "engineer_id": self.senior_inspector_id.id,
        })
        self.certificate_id = certificate.id
        project = self.elevator_project_id
        project._teim_file_on_equipment(
            _("SIAS CPSI Certificate %s.txt") % certificate.name,
            "\n".join([
                _("SIAS / CPSI Safety Certificate"),
                _("Certificate: %s") % certificate.name,
                _("Elevator: %s") % project.name,
                _("Date: %s") % (certificate.test_date or ""),
                _("Senior Inspector: %s") % (self.senior_inspector_id.name or ""),
                _("Result: Pass"),
            ]),
            "teim.elevator.project",
            project.id,
        )
        unit = self.unit_id or project.current_unit_id or project.unit_ids[:1]
        project._teim_schedule_after_certificate(unit=unit)
        project.message_post(
            body=_("Safety certificate %s is filed on this elevator. Next CPSI date is %s.") % (
                certificate.name,
                (unit.next_maintenance_date if unit else project.next_maintenance_date) or "",
            ),
            subtype_xmlid="mail.mt_note",
        )
        return certificate

    def _teim_set_equipment_service_status(self, status):
        labels = dict(
            self.env["maintenance.equipment"]._fields["teim_service_status"]._description_selection(self.env)
        )
        for req in self:
            equipment = req.elevator_project_id.sudo()._teim_ensure_maintenance_equipment()
            if not equipment or equipment.teim_service_status == status:
                continue
            equipment.write({"teim_service_status": status})
            equipment.message_post(
                body=_("Equipment status is %(status)s after SIAS / CPSI inspection %(request)s.") % {
                    "status": labels.get(status, status),
                    "request": req.name,
                },
                subtype_xmlid="mail.mt_note",
            )

    def _teim_product_tracks_stock(self, product):
        if product.type == "service":
            return False
        if "is_storable" in product._fields:
            return bool(product.is_storable)
        return product.type == "product"

    def _teim_cpsi_spare_demand(self):
        """Parts on the inspection, or BOM quantities not yet issued to site."""
        self.ensure_one()
        demand = []
        if self.line_ids:
            for line in self.line_ids:
                rounding = line.product_uom_id.rounding or 0.01
                if line.product_id and float_compare(line.quantity, 0.0, precision_rounding=rounding) > 0:
                    demand.append({
                        "product": line.product_id,
                        "qty": line.quantity,
                        "uom": line.product_uom_id,
                    })
            return demand
        for bom in self.elevator_project_id.bom_line_ids:
            product = bom.product_id
            if not product:
                continue
            rounding = product.uom_id.rounding or 0.01
            qty = max((bom.qty_required or 0.0) - (bom.qty_issued or 0.0), 0.0)
            if float_compare(qty, 0.0, precision_rounding=rounding) > 0:
                demand.append({
                    "product": product,
                    "qty": qty,
                    "uom": product.uom_id,
                })
        return demand

    def _teim_spare_locations(self):
        self.ensure_one()
        project = self.elevator_project_id
        warehouse = self.env.ref("stock.stock_location_stock", raise_if_not_found=False)
        if not warehouse or (warehouse.company_id and warehouse.company_id != project.company_id):
            warehouse = self.env["stock.location"].search([
                ("usage", "=", "internal"),
                ("company_id", "in", [project.company_id.id, False]),
            ], limit=1)
        if project.site_location_id:
            site = project.site_location_id
        else:
            site = self.env["stock.location"].browse(project._teim_get_or_create_site_location())
            project.site_location_id = site.id
        return warehouse, site

    def _teim_request_priority_spare_parts(self, repair):
        """Urgent internal transfer for stock on hand, and an urgent purchase for the shortage."""
        self.ensure_one()
        if repair.picking_ids or repair.purchase_order_ids or repair.spare_request_ids:
            return
        demand = self._teim_cpsi_spare_demand()
        if not demand:
            repair.message_post(
                body=_("No spare parts were listed on the inspection or the bill of materials."),
                subtype_xmlid="mail.mt_note",
            )
            return
        spare = self.env["teim.spare.request"].create({
            "service_request_id": repair.id,
            "notes": _("Urgent spare parts after failed SIAS / CPSI inspection %s.") % self.name,
            "line_ids": [
                (0, 0, {
                    "product_id": item["product"].id,
                    "qty_requested": item["qty"],
                })
                for item in demand
                if item["product"].is_storable
            ],
        })
        if spare.line_ids:
            spare.action_submit()
            repair.message_post(
                body=_("Spare part request %s was submitted for the failed inspection.") % spare.name,
                subtype_xmlid="mail.mt_note",
            )
        else:
            spare.unlink()
            repair.message_post(
                body=_("No stocked spare parts were listed on the inspection or the bill of materials."),
                subtype_xmlid="mail.mt_note",
            )

    def _teim_create_priority_transfer(self, repair, warehouse, site, lines):
        self.ensure_one()
        if not warehouse or not site:
            raise UserError(_("No warehouse or site location is configured for spare parts."))
        picking_type = self.env["stock.picking.type"].search([
            ("code", "=", "internal"),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not picking_type:
            raise UserError(_("No internal picking type configured."))
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id,
            "location_id": warehouse.id,
            "location_dest_id": site.id,
            "origin": repair.name,
            "partner_id": self.partner_id.id,
            "priority": "1",
            "teim_service_request_id": repair.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "teim_picking_purpose": "service",
            "company_id": self.company_id.id,
        })
        for product, qty, uom in lines:
            self.env["stock.move"].create({
                "description_picking": product.display_name,
                "product_id": product.id,
                "product_uom_qty": qty,
                "product_uom": uom.id,
                "location_id": warehouse.id,
                "location_dest_id": site.id,
                "picking_id": picking.id,
                "priority": "1",
                "teim_service_request_id": repair.id,
                "company_id": self.company_id.id,
            })
        picking.action_confirm()
        return picking

    def _teim_create_priority_purchase(self, repair, lines):
        self.ensure_one()
        partner = self.partner_id
        po_lines = []
        for product, qty, uom in lines:
            seller = product._select_seller(quantity=qty)
            vendor = product.seller_ids[:1].partner_id
            if vendor and partner == self.partner_id:
                partner = vendor
            po_lines.append((0, 0, {
                "product_id": product.id,
                "name": product.display_name,
                "product_qty": qty,
                "product_uom_id": uom.id,
                "price_unit": seller.price if seller else product.standard_price,
            }))
        return self.env["purchase.order"].create({
            "partner_id": partner.id,
            "priority": "1",
            "origin": repair.name,
            "teim_service_request_id": repair.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "order_line": po_lines,
        })

    def _teim_force_repair(self):
        self.ensure_one()
        if self.forced_repair_id:
            return self.forced_repair_id
        repair = self.create({
            "elevator_project_id": self.elevator_project_id.id,
            "unit_id": self.unit_id.id,
            "request_type": "repair",
            "source_inspection_id": self.id,
            "assigned_user_id": self.assigned_user_id.id,
            "description": _("Forced repair after failed SIAS / CPSI inspection %s") % self.name,
        })
        repair._create_fsm_task()
        repair.state = "visit_scheduled"
        self.forced_repair_id = repair.id
        return repair

    def _teim_create_audit_checklist(self):
        lines = [
            _("Car door safety edge"),
            _("Landing door interlock"),
            _("Emergency alarm and communication"),
            _("Overspeed governor"),
            _("Safety gear"),
            _("Buffers"),
            _("Emergency lighting"),
            _("Pit and car-top safety"),
        ]
        for req in self.filtered(lambda item: item.request_type == "inspection" and not item.audit_line_ids):
            self.env["teim.service.audit.line"].create([
                {
                    "service_request_id": req.id,
                    "task_id": req.fsm_task_id.id,
                    "name": name,
                    "sequence": sequence,
                }
                for sequence, name in enumerate(lines, start=1)
            ])

    def _create_inspection_work_order(self):
        for req in self:
            if req.fsm_task_id:
                continue
            project = req._teim_maintenance_project()
            task = self.env["project.task"].with_context(teim_skip_qc_gate=True).create({
                "name": _("SIAS / CPSI Inspection: %s") % req.elevator_project_id.name,
                "project_id": project.id,
                "partner_id": req.partner_id.id,
                "user_ids": [(6, 0, [req.assigned_user_id.id])] if req.assigned_user_id else False,
                "description": req.description,
                "teim_elevator_project_id": req.elevator_project_id.id,
                "teim_service_request_id": req.id,
            })
            req.fsm_task_id = task.id
            req._teim_create_audit_checklist()
            if req.state == "new":
                req.state = "visit_scheduled"

    def _teim_maintenance_project(self):
        self.ensure_one()
        Project = self.env["project.project"]
        project = Project.search([
            ("is_fsm", "=", True),
            ("teim_installation_group", "=", False),
            ("teim_elevator_project_id", "=", False),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if project:
            return project
        return Project.create({
            "name": _("Maintenance"),
            "is_fsm": True,
            "company_id": self.company_id.id,
        })

    def _create_fsm_task(self):
        if "project.task" not in self.env:
            return
        FsmProject = self.env["project.project"]
        fsm_project = FsmProject.search([
            ("is_fsm", "=", True),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not fsm_project:
            fsm_project = FsmProject.search([("is_fsm", "=", True)], limit=1)
        for req in self:
            if req.fsm_task_id:
                continue
            task = self.env["project.task"].create({
                "name": f"Service: {req.name}",
                "project_id": fsm_project.id if fsm_project else False,
                "partner_id": req.partner_id.id,
                "user_ids": [(6, 0, [req.assigned_user_id.id])] if req.assigned_user_id else False,
                "description": req.description,
                "teim_elevator_project_id": req.elevator_project_id.id,
            })
            req.fsm_task_id = task.id

    def _teim_apply_territory_technician(self):
        for req in self.filtered(lambda item: item.request_type == "maintenance"):
            territory = req.territory_id or req.elevator_project_id.territory_id
            if not territory:
                raise UserError(_("Set a territory on the elevator before scheduling this visit."))
            technician = territory.technician_id
            req.territory_id = territory
            if not req.technician_id:
                req.technician_id = technician
            if not req.assigned_user_id and technician.user_id:
                req.assigned_user_id = technician.user_id

    def _teim_create_visit_checklist(self):
        lines = [
            _("Machine room cleanliness and ventilation"),
            _("Traction machine, brake, and lubrication"),
            _("Controller, safety circuit, and indicators"),
            _("Car door operation and reversal"),
            _("Landing doors and interlocks"),
            _("Leveling and ride quality"),
            _("Emergency alarm, communication, and lighting"),
            _("Pit, car top, and guide condition"),
        ]
        for req in self.filtered(lambda item: item.request_type == "maintenance" and not item.visit_line_ids):
            self.env["teim.maintenance.visit.line"].create([
                {
                    "service_request_id": req.id,
                    "task_id": req.fsm_task_id.id,
                    "name": name,
                    "sequence": sequence,
                }
                for sequence, name in enumerate(lines, start=1)
            ])

    def _create_maintenance_work_order(self):
        for req in self.filtered(lambda item: item.request_type == "maintenance"):
            req._teim_apply_territory_technician()
            if req.fsm_task_id:
                continue
            project = req._teim_maintenance_project()
            user = req.assigned_user_id
            task_vals = {
                "name": _("Monthly Service: %s") % req.elevator_project_id.name,
                "teim_is_monthly_service": True,
                "teim_monthly_service_date": req.elevator_project_id.next_visit_date,
                "project_id": project.id,
                "partner_id": req.partner_id.id,
                "description": req.description,
                "date_deadline": fields.Datetime.to_datetime(req.elevator_project_id.next_visit_date),
                "teim_elevator_project_id": req.elevator_project_id.id,
                "teim_service_request_id": req.id,
                "teim_responsible_employee_id": req.technician_id.id,
                "teim_planned_date_start": req.elevator_project_id.next_visit_date,
            }
            if user:
                task_vals["user_ids"] = [(6, 0, [user.id])]
            task = self.env["project.task"].with_context(
                teim_skip_qc_gate=True,
                teim_allow_payment_lock=True,
                teim_territory_assignment=True,
            ).create(task_vals)
            req.fsm_task_id = task.id
            req._teim_create_visit_checklist()
            if user and req.state in ("new", "assigned"):
                req.state = "visit_scheduled"
            elif not user:
                req.message_post(body=_(
                    "Territory %(territory)s technician %(technician)s has no user. "
                    "Assign a user before this visit can be clocked."
                ) % {
                    "territory": req.territory_id.name,
                    "technician": req.technician_id.name,
                })

    def _teim_check_visit_actor(self):
        self.ensure_one()
        if self.env.su or self.env.user._is_superuser() or self.env.user.has_group("teim.teim_group_pm"):
            return
        allowed = set()
        if self.assigned_user_id:
            allowed.add(self.assigned_user_id.id)
        if self.technician_id.user_id:
            allowed.add(self.technician_id.user_id.id)
        if self.env.user.id not in allowed:
            raise UserError(_("Only the territory technician can clock in and clock out of this visit."))

    def action_clock_in(self):
        for req in self.filtered(lambda item: item.request_type == "maintenance"):
            req._teim_check_visit_actor()
            if req.clock_in:
                raise UserError(_("This visit is already clocked in."))
            if not req.assigned_user_id:
                raise UserError(_("Assign the territory technician before clocking in."))
            req.clock_in = fields.Datetime.now()
            if req.fsm_task_id:
                req.fsm_task_id.sudo().with_context(
                    teim_skip_qc_gate=True,
                    teim_allow_payment_lock=True,
                ).write({
                    "teim_actual_date_start": fields.Date.context_today(self),
                    "state": "01_in_progress",
                })

    def action_clock_out(self):
        today = fields.Date.context_today(self)
        for req in self.filtered(lambda item: item.request_type == "maintenance"):
            req._teim_check_visit_actor()
            if not req.clock_in:
                raise UserError(_("Clock in before clocking out."))
            if req.clock_out:
                raise UserError(_("This visit is already clocked out."))
            if not req.visit_line_ids or req.visit_line_ids.filtered(lambda line: not line.is_checked):
                raise UserError(_("Complete the maintenance checklist before clocking out."))
            clock_out = fields.Datetime.now()
            clock_in = fields.Datetime.to_datetime(req.clock_in)
            req.clock_out = clock_out
            req.labor_hours = (fields.Datetime.to_datetime(clock_out) - clock_in).total_seconds() / 3600.0
            req.state = "completed"
            if req.fsm_task_id:
                req.fsm_task_id.sudo().with_context(
                    teim_skip_qc_gate=True,
                    teim_allow_payment_lock=True,
                ).write({
                    "fsm_done": True,
                    "state": "1_done",
                    "teim_progress": 100.0,
                    "teim_actual_date_end": today,
                })
            project = req.elevator_project_id
            if project.next_visit_date and project.next_visit_date <= today:
                project._teim_roll_visit_date()

    def action_diagnose(self):
        for req in self:
            req.state = "diagnosed"

    def action_start_repair(self):
        for req in self:
            req.state = "repair"

    @api.depends("spare_request_ids")
    def _compute_spare_request_count(self):
        for req in self:
            req.spare_request_count = len(req.spare_request_ids)

    def action_create_spare_request(self):
        self.ensure_one()
        spare = self.env["teim.spare.request"].create({
            "service_request_id": self.id,
        })
        return {
            "type": "ir.actions.act_window",
            "name": _("Spare Part Request"),
            "res_model": "teim.spare.request",
            "res_id": spare.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_view_spare_requests(self):
        self.ensure_one()
        action = {
            "type": "ir.actions.act_window",
            "name": _("Spare Part Requests"),
            "res_model": "teim.spare.request",
            "view_mode": "list,form",
            "domain": [("service_request_id", "=", self.id)],
            "context": {
                "default_service_request_id": self.id,
            },
        }
        if len(self.spare_request_ids) == 1:
            action.update({
                "view_mode": "form",
                "res_id": self.spare_request_ids.id,
            })
        return action

    def _teim_sync_issued_part_lines(self):
        issued_states = ("issued", "return_flagged", "partially_returned")
        for req in self:
            totals = {}
            for spare in req.spare_request_ids.filtered(lambda item: item.state in issued_states):
                for line in spare.line_ids:
                    net = max((line.qty_issued or 0.0) - (line.qty_returned or 0.0), 0.0)
                    if not line.product_id or float_compare(net, 0.0, precision_digits=2) <= 0:
                        continue
                    totals[line.product_id.id] = totals.get(line.product_id.id, 0.0) + net
            existing = {line.product_id.id: line for line in req.line_ids}
            for product_id, quantity in totals.items():
                line = existing.get(product_id)
                if line:
                    line.quantity = quantity
                else:
                    self.env["teim.service.request.line"].create({
                        "service_request_id": req.id,
                        "product_id": product_id,
                        "quantity": quantity,
                    })

    def _teim_ensure_parts_sale_order(self):
        self.ensure_one()
        if self.sale_order_id:
            return self.sale_order_id
        if not self._teim_allows_sale_order():
            return self.env["sale.order"]
        order = self.env["sale.order"].sudo().create({
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            "origin": self.name,
            "teim_service_request_id": self.id,
        })
        self.sale_order_id = order.id
        self.message_post(
            body=_("Sales order %s was created for the issued spare parts.") % order.name,
            subtype_xmlid="mail.mt_note",
        )
        return order

    def _teim_sync_spare_sale_order(self):
        issued_states = ("issued", "return_flagged", "partially_returned")
        for req in self:
            totals = {}
            prices = {}
            for spare in req.spare_request_ids.filtered(lambda item: item.state in issued_states):
                for line in spare.line_ids:
                    net = max((line.qty_issued or 0.0) - (line.qty_returned or 0.0), 0.0)
                    if not line.product_id:
                        continue
                    totals[line.product_id.id] = totals.get(line.product_id.id, 0.0) + net
                    prices[line.product_id.id] = line.unit_price or line.product_id.lst_price
            if not totals and not req.sale_order_id:
                continue
            amount = req._teim_parts_sale_amount(req.line_ids)
            if (
                req._teim_agreement_sale_order()
                and float_compare(amount, PARTS_SALE_ORDER_MIN_AMOUNT, precision_digits=2) < 0
            ):
                continue
            if not req._teim_allows_sale_order() and not req.sale_order_id:
                continue
            order = req._teim_ensure_parts_sale_order()
            if not order:
                continue
            if order.state not in ("draft", "sent", "sale"):
                req.message_post(
                    body=_(
                        "Issued spare parts were not updated on sales order %s because it is locked or cancelled."
                    ) % order.name,
                    subtype_xmlid="mail.mt_note",
                )
                continue
            order = order.sudo()
            for product_id, quantity in totals.items():
                sale_line = order.order_line.filtered(
                    lambda item: item.product_id.id == product_id and not item.display_type
                )[:1]
                if float_compare(quantity, 0.0, precision_digits=2) <= 0:
                    if sale_line and float_compare(sale_line.qty_invoiced or 0.0, 0.0, precision_digits=2) <= 0:
                        sale_line.unlink()
                    continue
                vals = {
                    "product_uom_qty": quantity,
                    "price_unit": prices.get(product_id) or 0.0,
                }
                if sale_line:
                    sale_line.write(vals)
                else:
                    product = self.env["product.product"].browse(product_id)
                    self.env["sale.order.line"].sudo().create({
                        "order_id": order.id,
                        "product_id": product.id,
                        "name": product.display_name,
                        "product_uom_qty": quantity,
                        "product_uom_id": product.uom_id.id,
                        "price_unit": vals["price_unit"],
                    })

    def action_parts_used(self):
        issued_states = ("issued", "return_flagged", "partially_returned")
        for req in self:
            if req.spare_request_ids:
                open_requests = req.spare_request_ids.filtered(
                    lambda item: item.state not in issued_states + ("rejected",)
                )
                if open_requests:
                    raise UserError(_(
                        "Issue or reject the open spare part requests before continuing."
                    ))
                req._teim_sync_issued_part_lines()
            if req.line_ids and not req.spare_request_ids:
                req._create_parts_picking()
            req.state = "parts_used"
            if req.line_ids:
                req._teim_bill_parts_used()

    def _create_parts_picking(self):
        self.ensure_one()
        picking_type = self.env["stock.picking.type"].search([
            ("code", "=", "outgoing"),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not picking_type:
            raise UserError(_("No outgoing picking type configured."))
        src = picking_type.default_location_src_id or self.env.ref(
            "stock.stock_location_stock", raise_if_not_found=False
        )
        dest = picking_type.default_location_dest_id or self.env["stock.location"].search([
            ("usage", "=", "customer"),
            ("company_id", "in", [self.company_id.id, False]),
        ], limit=1)
        shortage_lines = self._teim_parts_shortage_lines()
        if shortage_lines:
            return self.action_create_purchase_order(shortage_lines=shortage_lines)
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id,
            "location_id": src.id,
            "location_dest_id": dest.id,
            "origin": self.name,
            "partner_id": self.partner_id.id,
            "teim_service_request_id": self.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "teim_picking_purpose": "service",
            "company_id": self.company_id.id,
        })
        for line in self.line_ids:
            move = self.env["stock.move"].create({
                "description_picking": line.product_id.display_name,
                "product_id": line.product_id.id,
                "product_uom_qty": line.quantity,
                "product_uom": line.product_uom_id.id,
                "location_id": src.id,
                "location_dest_id": dest.id,
                "picking_id": picking.id,
                "teim_service_request_id": self.id,
                "company_id": self.company_id.id,
            })
            line.stock_move_id = move.id
        picking.action_confirm()
        return picking

    def _teim_open_spare_requests(self):
        self.ensure_one()
        issued_states = ("issued", "return_flagged", "partially_returned", "rejected")
        return self.spare_request_ids.filtered(lambda item: item.state not in issued_states)

    def action_complete(self):
        self._teim_require_cpsi_pass()
        for req in self:
            if req.request_type == "maintenance" and not req.clock_out:
                raise UserError(_("Clock out of the maintenance visit before completing it."))
            if req._teim_open_spare_requests():
                raise UserError(_(
                    "Issue or reject the open spare part requests before continuing."
                ))
            req.state = "completed"
            if req.request_type != "maintenance":
                req._post_repair_costs()

    def action_customer_approve(self):
        self._teim_require_cpsi_pass()
        for req in self:
            if not req.customer_signature:
                raise UserError(_(
                    "The customer must sign before this service request can be approved."
                ))
            req.state = "customer_approved"

    def _post_repair_costs(self):
        for req in self:
            if not req.repair_cost:
                continue
            project = req.elevator_project_id
            if req.is_under_warranty:
                self.env["teim.project.cost"].create({
                    "elevator_project_id": project.id,
                    "name": _("Warranty service: %s") % req.name,
                    "category": "other",
                    "amount": req.repair_cost,
                    "date": fields.Date.context_today(self),
                    "service_request_id": req.id,
                })
            elif req.sale_order_id:
                continue
            elif not req.invoice_id:
                req.invoice_id = self.env["account.move"].create({
                    "move_type": "out_invoice",
                    "partner_id": req.partner_id.id,
                    "teim_elevator_project_id": project.id,
                    "invoice_line_ids": [(0, 0, {
                        "name": _("Service repair: %s") % req.name,
                        "quantity": 1,
                        "price_unit": req.repair_cost,
                    })],
                }).id

    def action_create_purchase_order(self, shortage_lines=None):
        self.ensure_one()
        lines = shortage_lines if shortage_lines is not None else self._teim_parts_shortage_lines()
        if not lines:
            raise UserError(_("Create a purchase order only when parts are out of stock."))
        location = self._teim_parts_source_location()
        po_lines = []
        for line in lines:
            available = line.product_id.with_context(
                location=location.id if location else False
            ).qty_available
            missing = line.quantity - max(available, 0.0)
            if float_compare(missing, 0.0, precision_rounding=line.product_uom_id.rounding or 0.01) <= 0:
                continue
            seller = line.product_id._select_seller(quantity=missing)
            po_lines.append((0, 0, {
                "product_id": line.product_id.id,
                "name": line.product_id.display_name,
                "product_qty": missing,
                "product_uom_id": line.product_uom_id.id,
                "price_unit": seller.price if seller else line.product_id.standard_price,
            }))
        if not po_lines:
            raise UserError(_("Create a purchase order only when parts are out of stock."))
        po = self.env["purchase.order"].create({
            "partner_id": (lines[0].product_id.seller_ids[:1].partner_id.id
                           if lines and lines[0].product_id.seller_ids
                           else self.partner_id.id),
            "teim_service_request_id": self.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "order_line": po_lines,
        })
        return {
            "type": "ir.actions.act_window",
            "name": _("Purchase Order"),
            "res_model": "purchase.order",
            "res_id": po.id,
            "view_mode": "form",
            "target": "current",
        }

    def _teim_bill_parts_used(self):
        for req in self:
            if not req.line_ids or req._teim_parts_shortage_lines():
                continue
            amount = max(req._teim_parts_sale_amount(req.line_ids), req.parts_cost or 0.0)
            if (
                req._teim_agreement_sale_order()
                and float_compare(amount, PARTS_SALE_ORDER_MIN_AMOUNT, precision_digits=2) < 0
            ):
                continue

    def _teim_add_parts_to_agreement_order(self):
        self.ensure_one()
        order = self._teim_agreement_sale_order()
        if not order:
            return self.env["sale.order"]
        if order.state == "cancel":
            raise UserError(_("The maintenance agreement quotation is cancelled."))
        order = order.sudo()
        for line in self.line_ids:
            sale_line = order.order_line.filtered(
                lambda item: item.product_id == line.product_id
                and not item.display_type
                and item.teim_service_request_id == self
            )[:1]
            vals = {
                "product_uom_qty": line.quantity,
                "price_unit": line.product_id.lst_price,
            }
            if sale_line:
                sale_line.write(vals)
            else:
                self.env["sale.order.line"].sudo().create({
                    "order_id": order.id,
                    "product_id": line.product_id.id,
                    "name": _("%(part)s (%(request)s)") % {
                        "part": line.product_id.display_name,
                        "request": self.name,
                    },
                    "product_uom_qty": line.quantity,
                    "product_uom_id": line.product_uom_id.id,
                    "price_unit": line.product_id.lst_price,
                    "teim_service_request_id": self.id,
                })
        self.sale_order_id = order.id
        self.message_post(
            body=_("Parts used below %(amount)s were added to maintenance agreement quotation %(order)s.") % {
                "amount": PARTS_SALE_ORDER_MIN_AMOUNT,
                "order": order.name,
            },
            subtype_xmlid="mail.mt_note",
        )
        return order

    def _teim_service_sale_product(self):
        self.ensure_one()
        return self.env["product.product"].search([
            ("type", "=", "service"),
            ("sale_ok", "=", True),
            "|",
            ("company_id", "=", False),
            ("company_id", "=", self.company_id.id),
        ], limit=1)

    def _teim_prepare_service_sale_order_lines(self):
        self.ensure_one()
        order_lines = []
        products_on_order = set()
        for line in self.line_ids:
            if not line.product_id:
                continue
            products_on_order.add(line.product_id.id)
            order_lines.append((0, 0, {
                "product_id": line.product_id.id,
                "name": line.product_id.display_name,
                "product_uom_qty": line.quantity,
                "product_uom_id": line.product_uom_id.id,
                "price_unit": line.product_id.lst_price,
            }))
        open_spares = self.spare_request_ids.filtered(lambda item: item.state != "rejected")
        for spare in open_spares:
            for line in spare.line_ids:
                if not line.product_id or line.product_id.id in products_on_order:
                    continue
                products_on_order.add(line.product_id.id)
                order_lines.append((0, 0, {
                    "product_id": line.product_id.id,
                    "name": line.product_id.display_name,
                    "product_uom_qty": line.qty_requested,
                    "product_uom_id": line.product_uom_id.id,
                    "price_unit": line.unit_price or line.product_id.lst_price,
                }))
        service_product = self._teim_service_sale_product()
        if self.request_type == "callback" and service_product:
            hours = self.labor_hours or (self.timesheet_id.unit_amount if self.timesheet_id else 0.0) or 1.0
            order_lines.append((0, 0, {
                "product_id": service_product.id,
                "name": _("Call Back: %s") % self.name,
                "product_uom_qty": hours,
                "product_uom_id": service_product.uom_id.id,
                "price_unit": self.callback_rate or 0.0,
            }))
        elif self.request_type in ("repair", "inspection") and service_product and not order_lines:
            amount = self.repair_cost or 0.0
            order_lines.append((0, 0, {
                "product_id": service_product.id,
                "name": _("%(type)s: %(name)s") % {
                    "type": dict(self._selection_request_type()).get(self.request_type, self.request_type),
                    "name": self.name,
                },
                "product_uom_qty": 1.0,
                "product_uom_id": service_product.uom_id.id,
                "price_unit": amount,
            }))
        return order_lines

    def action_create_sale_order(self):
        self.ensure_one()
        if self.sale_order_id:
            return self.action_view_sale_order()
        if self.request_type == "callback" and not self.is_chargeable:
            raise UserError(_("Non-chargeable callbacks do not create a sales order."))
        if not self._teim_allows_sale_order():
            if self.is_under_warranty:
                raise UserError(_("Warranty service does not create a sales order."))
            raise UserError(_("This service request cannot create a sales order."))
        if self.line_ids and self._teim_parts_shortage_lines():
            raise UserError(_("Create a purchase order first for parts that are out of stock."))
        amount = self.billable_amount or max(self._teim_parts_sale_amount(self.line_ids), self.parts_cost or 0.0)
        if (
            float_compare(amount, PARTS_SALE_ORDER_MIN_AMOUNT, precision_digits=2) < 0
            and float_compare(amount, 0.0, precision_digits=2) > 0
            and self._teim_agreement_sale_order()
        ):
            raise UserError(_(
                "This request is below 5,000. Convert it from the elevator project Below 5,000 tab."
            ))
        if self.below_5000_converted:
            raise UserError(_("This service request is already converted to a maintenance agreement quotation."))
        order = self.env["sale.order"].sudo().create({
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            "origin": self.name,
            "teim_service_request_id": self.id,
            "order_line": self._teim_prepare_service_sale_order_lines(),
        })
        self.sale_order_id = order.id
        self.message_post(
            body=_("Sales order %s was created for this service request.") % order.name,
            subtype_xmlid="mail.mt_note",
        )
        return self.action_view_sale_order()

    def _teim_convert_below_5000_to_agreement_order(self, order):
        self.ensure_one()
        if self.below_5000_converted or self.below_5000_invoiced:
            raise UserError(_("%s is already converted to a maintenance agreement quotation.") % self.name)
        if not self.is_below_5000:
            raise UserError(_("%s is not a below-5,000 service request.") % self.name)
        if order.state == "cancel":
            raise UserError(_("The maintenance agreement quotation is cancelled."))
        order = order.sudo()
        amount = self.billable_amount or 0.0
        product = self._teim_service_sale_product()
        if self.line_ids:
            for line in self.line_ids:
                sale_line = order.order_line.filtered(
                    lambda item: item.product_id == line.product_id
                    and not item.display_type
                    and item.teim_service_request_id == self
                )[:1]
                vals = {
                    "product_uom_qty": line.quantity,
                    "price_unit": line.product_id.lst_price,
                }
                if sale_line:
                    sale_line.write(vals)
                else:
                    self.env["sale.order.line"].sudo().create({
                        "order_id": order.id,
                        "product_id": line.product_id.id,
                        "name": _("%(part)s (%(request)s)") % {
                            "part": line.product_id.display_name,
                            "request": self.name,
                        },
                        "product_uom_qty": line.quantity,
                        "product_uom_id": line.product_uom_id.id,
                        "price_unit": line.product_id.lst_price,
                        "teim_service_request_id": self.id,
                    })
        elif product:
            self.env["sale.order.line"].sudo().create({
                "order_id": order.id,
                "product_id": product.id,
                "name": _("Service request %s") % self.name,
                "product_uom_qty": 1.0,
                "product_uom_id": product.uom_id.id,
                "price_unit": amount,
                "teim_service_request_id": self.id,
            })
        else:
            raise UserError(_("Set a sales service product before converting below-5,000 requests."))
        self.write({
            "sale_order_id": order.id,
            "below_5000_converted": True,
        })
        self.message_post(
            body=_("Converted to maintenance agreement quotation %s.") % order.name,
            subtype_xmlid="mail.mt_note",
        )
        return order

    def action_view_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_("No sales order is linked to this service request."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Sales Order"),
            "res_model": "sale.order",
            "res_id": self.sale_order_id.id,
            "view_mode": "form",
            "target": "current",
        }


class TeimServiceAuditLine(models.Model):
    _name = "teim.service.audit.line"
    _description = "Safety Audit Checklist Line"
    _order = "sequence, id"

    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    task_id = fields.Many2one(
        comodel_name="project.task",
        string="Work Order",
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    is_checked = fields.Boolean(string="Checked")


class TeimMaintenanceVisitLine(models.Model):
    _name = "teim.maintenance.visit.line"
    _description = "Monthly Service Checklist Line"
    _order = "sequence, id"

    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        ondelete="cascade",
        index=True,
    )
    task_id = fields.Many2one(
        comodel_name="project.task",
        string="Work Order",
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    is_checked = fields.Boolean(string="Checked")

    @api.constrains("service_request_id", "task_id")
    def _check_visit_line_owner(self):
        for line in self:
            if not line.service_request_id and not line.task_id:
                raise UserError(_("A monthly service checklist line must belong to a task."))


class TeimServiceCostLine(models.Model):
    _name = "teim.service.cost.line"
    _description = "Service Request Cost Line"
    _order = "id"

    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(string="Description", required=True)
    category = fields.Selection(
        selection=[
            ("labor", "Labor"),
            ("travel", "Travel"),
            ("parts", "Parts"),
            ("other", "Other"),
        ],
        string="Type",
        default="other",
        required=True,
    )
    amount = fields.Monetary(string="Amount", currency_field="currency_id", required=True)
    currency_id = fields.Many2one(
        related="service_request_id.currency_id",
        readonly=True,
    )
    company_id = fields.Many2one(
        related="service_request_id.company_id",
        store=True,
    )
