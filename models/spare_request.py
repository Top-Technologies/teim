from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare


SPARE_RETURN_REASONS = [
    ("unused", "Unused / leftover"),
    ("wrong_fit", "Does not fit"),
    ("defective", "Defective / damaged"),
]
SPARE_RETURN_DISPOSITIONS = [
    ("restock", "Restock to inventory"),
    ("scrap", "Scrap (do not restock)"),
    ("vendor_return", "Return to vendor"),
]
ISSUED_STATES = ("issued", "return_flagged", "partially_returned")


class TeimSpareRequest(models.Model):
    _name = "teim.spare.request"
    _description = "Elevator Spare Part Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name desc"

    name = fields.Char(
        string="Request No.",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        index=True,
    )
    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        required=True,
        ondelete="cascade",
        index=True,
        tracking=True,
    )
    elevator_project_id = fields.Many2one(
        related="service_request_id.elevator_project_id",
        store=True,
        readonly=True,
    )
    partner_id = fields.Many2one(
        related="service_request_id.partner_id",
        store=True,
        readonly=True,
    )
    unit_id = fields.Many2one(
        related="service_request_id.unit_id",
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related="service_request_id.company_id",
        store=True,
        readonly=True,
    )
    sale_order_id = fields.Many2one(
        related="service_request_id.sale_order_id",
        readonly=True,
    )
    sale_order_state = fields.Selection(
        related="service_request_id.sale_order_id.state",
        readonly=True,
    )
    can_confirm_issue = fields.Boolean(
        compute="_compute_can_confirm_issue",
    )
    line_ids = fields.One2many(
        comodel_name="teim.spare.request.line",
        inverse_name="spare_request_id",
        string="Requested Items",
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("manager_approved", "Manager Approved"),
            ("waiting_purchase", "Waiting Purchase"),
            ("store_approved", "Store Approved"),
            ("issued", "Issued"),
            ("return_flagged", "Return Flagged"),
            ("partially_returned", "Partially Returned"),
            ("rejected", "Rejected"),
        ],
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )
    picking_id = fields.Many2one("stock.picking", string="Inventory Issue", readonly=True, copy=False)
    return_picking_id = fields.Many2one("stock.picking", string="Return Picking", readonly=True, copy=False)
    purchase_order_id = fields.Many2one("purchase.order", string="Purchase RFQ", readonly=True, copy=False)
    has_shortage = fields.Boolean(compute="_compute_has_shortage", store=True)
    requested_by = fields.Many2one(
        "res.users",
        string="Requested By",
        default=lambda self: self.env.user,
        required=True,
    )
    notes = fields.Text(string="Notes")
    origin_request_id = fields.Many2one(
        "teim.spare.request",
        string="Replaces Request",
        ondelete="set null",
        copy=False,
    )
    replacement_request_ids = fields.One2many(
        "teim.spare.request",
        inverse_name="origin_request_id",
        string="Replacement Requests",
    )
    return_ids = fields.One2many(
        "teim.spare.return",
        inverse_name="spare_request_id",
        string="Returns",
        copy=False,
    )

    @api.depends(
        "state",
        "service_request_id",
        "service_request_id.sale_order_id",
        "service_request_id.sale_order_id.state",
        "service_request_id.request_type",
        "service_request_id.is_chargeable",
        "service_request_id.is_under_warranty",
        "service_request_id.partner_id",
    )
    def _compute_can_confirm_issue(self):
        for rec in self:
            rec.can_confirm_issue = rec.state == "store_approved" and rec._teim_sale_order_ready_for_issue()

    def _teim_sale_order_ready_for_issue(self):
        self.ensure_one()
        request = self.service_request_id
        if not request:
            return False
        if not request._teim_requires_confirmed_sale_order():
            return True
        return bool(request.sale_order_id) and request.sale_order_id.state in ("sale", "done")

    def _teim_check_sale_order_before_issue(self):
        self.ensure_one()
        if self._teim_sale_order_ready_for_issue():
            return
        request = self.service_request_id
        if not request.sale_order_id:
            raise UserError(_(
                "Create and confirm the service request sales order before issuing spare parts."
            ))
        raise UserError(_(
            "Confirm sales order %s before issuing spare parts."
        ) % request.sale_order_id.name)

    @api.depends("line_ids.qty_available", "line_ids.qty_requested")
    def _compute_has_shortage(self):
        for rec in self:
            rec.has_shortage = any(
                float_compare(line.qty_available, line.qty_requested, precision_digits=2) < 0
                for line in rec.line_ids
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("teim.spare.request") or "New"
        return super().create(vals_list)

    def _short_lines(self):
        self.ensure_one()
        return self.line_ids.filtered(
            lambda line: float_compare(line.qty_available, line.qty_requested, precision_digits=2) < 0
        )

    def _requester_employee(self):
        self.ensure_one()
        return self.env["hr.employee"].search([("user_id", "=", self.requested_by.id)], limit=1)

    def _requester_manager_users(self):
        self.ensure_one()
        manager = self._requester_employee().parent_id
        return manager.user_id if manager and manager.user_id else self.env["res.users"]

    def _store_manager_users(self):
        department = self.env["hr.department"].search([("name", "ilike", "store")], limit=1)
        if not department:
            department = self.env["hr.department"].search([("name", "ilike", "inventory")], limit=1)
        manager = department.manager_id if department else self.env["hr.employee"]
        return manager.user_id if manager and manager.user_id else self.env["res.users"]

    def _check_manager_approval(self):
        self.ensure_one()
        if self.env.user.has_group("teim.teim_group_manager") or self.env.user.has_group("teim.teim_group_pm"):
            return
        manager = self._requester_employee().parent_id
        if not manager or not manager.user_id:
            raise UserError(_("Set a manager with a login before this spare request can be approved."))
        if manager.user_id != self.env.user:
            raise UserError(_("Only %s, the requester's manager, can give the first approval.") % manager.name)

    def _check_store_approval(self):
        self.ensure_one()
        if self.env.user.has_group("teim.teim_group_manager") or self.env.user.has_group("teim.teim_group_pm"):
            return
        users = self._store_manager_users()
        if not users or self.env.user not in users:
            raise UserError(_("Only the store manager can give the second approval."))

    def action_submit(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError(_("Please add at least one spare part line."))
            rec.state = "submitted"
            users = rec._requester_manager_users()[:20]
            if not users:
                users = rec.env["res.users"].search([
                    ("all_group_ids", "in", [
                        rec.env.ref("teim.teim_group_pm").id,
                        rec.env.ref("teim.teim_group_manager").id,
                    ]),
                    ("share", "=", False),
                    ("active", "=", True),
                ], limit=20)
            body = _(
                "Spare part request <b>%(req)s</b> for service request <b>%(service)s</b> is waiting for approval."
            ) % {"req": rec.name, "service": rec.service_request_id.display_name}
            for user in users:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=user.id,
                    summary=_("Approve spare request %s") % rec.name,
                    note=body,
                )
            rec.message_post(body=body)
            rec.service_request_id.message_post(
                body=_("Spare part request %s was submitted.") % rec.name,
                subtype_xmlid="mail.mt_note",
            )

    def action_manager_approve(self):
        for rec in self:
            if rec.state != "submitted":
                continue
            rec._check_manager_approval()
            rec.state = "manager_approved"
            rec.activity_ids.action_feedback(feedback=_("Approved by the requester's manager"))
            body = _("Spare part request %s was approved. Store must approve it before issue.") % rec.name
            for user in rec._store_manager_users()[:20]:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=user.id,
                    summary=_("Store approval for %s") % rec.name,
                    note=body,
                )
            rec.message_post(body=body)

    def action_store_approve(self):
        for rec in self:
            if rec.state != "manager_approved":
                raise UserError(_("The first approval is required before store approval."))
            rec._check_store_approval()
            rec.line_ids._refresh_availability()
            if rec._short_lines():
                po = rec._create_purchase_requisition()
                rec.write({
                    "state": "waiting_purchase",
                    "purchase_order_id": po.id if po else False,
                })
                rec.message_post(body=_("Stock shortage detected. Purchase RFQ %s created.") % (po.name if po else ""))
            else:
                rec.state = "store_approved"
                rec._create_stock_picking()
            rec.activity_ids.action_feedback(feedback=_("Processed by store"))

    def action_confirm_after_purchase(self):
        for rec in self:
            if rec.state != "waiting_purchase":
                continue
            rec.line_ids._refresh_availability()
            still_short = rec._short_lines()
            if still_short:
                raise UserError(_(
                    "Stock still insufficient for: %s"
                ) % ", ".join(still_short.mapped("product_id.display_name")))
            rec.state = "store_approved"
            rec._create_stock_picking()

    def action_issue(self):
        for rec in self:
            if rec.state != "store_approved":
                raise UserError(_("Approve the spare request before issuing parts."))
            rec._teim_check_sale_order_before_issue()
            picking = rec.picking_id
            if not picking:
                raise UserError(_("No stock picking linked to this request."))
            rec._validate_picking(picking)
            rec.line_ids.write({"qty_issued": 0.0})
            for line in rec.line_ids:
                line.qty_issued = line.qty_requested
            rec.state = "issued"
            rec.service_request_id._teim_sync_issued_part_lines()
            rec.service_request_id._teim_sync_spare_sale_order()

    def action_reject(self):
        self.write({"state": "rejected"})

    def action_open_flag_return_wizard(self):
        self.ensure_one()
        if self.state not in ISSUED_STATES:
            raise UserError(_("Parts must be issued before they can be flagged for return."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Flag Parts for Return"),
            "res_model": "teim.spare.return.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_spare_request_id": self.id},
        }

    def action_return_unused(self):
        self.ensure_one()
        if self.state not in ISSUED_STATES:
            raise UserError(_("Returns are only allowed after parts have been issued."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Return Unused Parts"),
            "res_model": "teim.spare.return.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_spare_request_id": self.id,
                "default_return_mode": "unused",
            },
        }

    def action_flag_returns(self, line_vals_list):
        self.ensure_one()
        created = self.env["teim.spare.return"]
        for vals in line_vals_list:
            qty = vals.get("qty") or 0.0
            spare_line = self.env["teim.spare.request.line"].browse(vals["spare_line_id"])
            remaining = spare_line._qty_remaining()
            if float_compare(qty, 0.0, precision_digits=2) <= 0:
                continue
            if float_compare(qty, remaining, precision_digits=2) > 0:
                raise UserError(_(
                    "Cannot flag %(qty)s of %(product)s: only %(remaining)s remain."
                ) % {
                    "qty": qty,
                    "product": spare_line.product_id.display_name,
                    "remaining": remaining,
                })
            reason = vals.get("reason") or "unused"
            created |= self.env["teim.spare.return"].create({
                "spare_request_id": self.id,
                "spare_line_id": spare_line.id,
                "qty": qty,
                "reason": reason,
                "disposition": vals.get("disposition") or ("scrap" if reason == "defective" else "restock"),
                "request_replacement": vals.get("request_replacement", reason in ("wrong_fit", "defective")),
                "notes": vals.get("notes") or False,
            })
        if not created:
            raise UserError(_("Enter a quantity to return on at least one line."))
        self.state = "return_flagged"
        return created

    def action_process_flagged_returns(self):
        for rec in self:
            pending = rec.return_ids.filtered(lambda item: item.state == "flagged")
            if not pending:
                raise UserError(_("No flagged returns waiting for store processing."))
            rec._process_returns(pending)

    def _process_returns(self, returns):
        self.ensure_one()
        for disposition in ("restock", "scrap", "vendor_return"):
            lines = returns.filtered(lambda item: item.disposition == disposition)
            if not lines:
                continue
            picking = self._create_return_picking(lines, disposition)
            if picking:
                self._validate_picking(picking)
                if disposition == "restock" and not self.return_picking_id:
                    self.return_picking_id = picking.id
            for ret in lines:
                ret.spare_line_id.qty_returned += ret.qty
                ret.write({
                    "state": "done",
                    "picking_id": picking.id if picking else False,
                })
        self._create_replacement_request(returns.filtered("request_replacement"))
        if any(float_compare(line.qty_returned, 0.0, precision_digits=2) > 0 for line in self.line_ids):
            self.state = "partially_returned"
        else:
            self.state = "issued"
        self.service_request_id._teim_sync_issued_part_lines()
        self.service_request_id._teim_sync_spare_sale_order()

    def _create_replacement_request(self, returns):
        self.ensure_one()
        returns = returns.filtered(lambda item: item.state == "done" and item.request_replacement)
        if not returns:
            return self.env["teim.spare.request"]
        products = {}
        for ret in returns:
            products.setdefault(ret.spare_line_id.product_id.id, 0.0)
            products[ret.spare_line_id.product_id.id] += ret.qty
        replacement = self.create({
            "service_request_id": self.service_request_id.id,
            "origin_request_id": self.id,
            "notes": _("Replacement for %s.") % self.name,
            "line_ids": [
                (0, 0, {"product_id": product_id, "qty_requested": qty})
                for product_id, qty in products.items()
            ],
        })
        returns.write({"replacement_request_id": replacement.id})
        replacement.action_submit()
        return replacement

    def _issue_picking_type(self):
        self.ensure_one()
        PickingType = self.env["stock.picking.type"].sudo()
        picking_type = PickingType.search([
            ("code", "=", "internal"),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not picking_type:
            picking_type = PickingType.search([
                ("code", "=", "outgoing"),
                ("company_id", "=", self.company_id.id),
            ], limit=1)
        return picking_type

    def _create_stock_picking(self):
        self.ensure_one()
        if self.picking_id:
            return self.picking_id
        picking_type = self._issue_picking_type()
        if not picking_type:
            raise UserError(_("No internal or outgoing picking type configured."))
        location_src = picking_type.default_location_src_id or self.env.ref(
            "stock.stock_location_stock", raise_if_not_found=False
        )
        location_dest = picking_type.default_location_dest_id or location_src
        picking = self.env["stock.picking"].sudo().create({
            "picking_type_id": picking_type.id,
            "location_id": location_src.id,
            "location_dest_id": location_dest.id,
            "origin": "%s (%s)" % (self.name, self.service_request_id.name),
            "partner_id": self.partner_id.id,
            "teim_service_request_id": self.service_request_id.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "teim_picking_purpose": "service",
            "company_id": self.company_id.id,
        })
        for line in self.line_ids:
            self.env["stock.move"].sudo().create({
                "product_id": line.product_id.id,
                "product_uom_qty": line.qty_requested,
                "product_uom": line.product_uom_id.id,
                "location_id": location_src.id,
                "location_dest_id": location_dest.id,
                "picking_id": picking.id,
                "teim_service_request_id": self.service_request_id.id,
                "company_id": self.company_id.id,
            })
        self.picking_id = picking.id
        return picking

    def _return_location(self, disposition):
        self.ensure_one()
        Location = self.env["stock.location"].sudo()
        company_domain = [("company_id", "in", [self.company_id.id, False])]
        if disposition == "restock" and self.picking_id:
            return self.picking_id.location_id
        if disposition == "scrap":
            return Location.search([("usage", "=", "inventory")] + company_domain, limit=1)
        if disposition == "vendor_return":
            return Location.search([("usage", "=", "supplier")] + company_domain, limit=1)
        return Location.search([("usage", "=", "internal")] + company_domain, limit=1)

    def _create_return_picking(self, returns, disposition):
        self.ensure_one()
        if not self.picking_id:
            return self.env["stock.picking"]
        dest = self._return_location(disposition)
        src = self.picking_id.location_dest_id
        picking_type = self._issue_picking_type()
        if not dest or not src or not picking_type:
            return self.env["stock.picking"]
        picking = self.env["stock.picking"].sudo().create({
            "picking_type_id": picking_type.id,
            "location_id": src.id,
            "location_dest_id": dest.id,
            "origin": _("Return %s") % self.name,
            "partner_id": self.partner_id.id,
            "teim_service_request_id": self.service_request_id.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "teim_picking_purpose": "service",
            "company_id": self.company_id.id,
        })
        for ret in returns:
            self.env["stock.move"].sudo().create({
                "product_id": ret.spare_line_id.product_id.id,
                "product_uom_qty": ret.qty,
                "product_uom": ret.spare_line_id.product_uom_id.id,
                "location_id": src.id,
                "location_dest_id": dest.id,
                "picking_id": picking.id,
                "teim_service_request_id": self.service_request_id.id,
                "company_id": self.company_id.id,
            })
        return picking

    def _validate_picking(self, picking):
        picking = picking.sudo()
        if picking.state == "draft":
            picking.action_confirm()
        if picking.state == "confirmed":
            picking.action_assign()
        if picking.state not in ("done", "cancel"):
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
            result = picking.button_validate()
            if isinstance(result, dict) and result.get("res_model"):
                wizard = self.env[result["res_model"]].with_context(**result.get("context", {})).create({})
                if hasattr(wizard, "process"):
                    wizard.process()
                elif hasattr(wizard, "button_validate"):
                    wizard.button_validate()
        if picking.state != "done":
            raise UserError(_("Could not validate picking %s.") % picking.name)
        return picking

    def _create_purchase_requisition(self):
        self.ensure_one()
        short_lines = self._short_lines()
        if not short_lines:
            return self.env["purchase.order"]
        partner = False
        for line in short_lines:
            seller = line.product_id.seller_ids[:1]
            if seller:
                partner = seller.partner_id
                break
        if not partner:
            partner = self.env["res.partner"].sudo().search([("supplier_rank", ">", 0)], limit=1)
        if not partner:
            partner = self.partner_id
        po = self.env["purchase.order"].sudo().create({
            "partner_id": partner.id,
            "origin": "%s / %s" % (self.name, self.service_request_id.name),
            "teim_service_request_id": self.service_request_id.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "company_id": self.company_id.id,
        })
        for line in short_lines:
            qty = line.qty_requested - max(line.qty_available, 0.0)
            if float_compare(qty, 0.0, precision_digits=2) <= 0:
                continue
            self.env["purchase.order.line"].sudo().create({
                "order_id": po.id,
                "product_id": line.product_id.id,
                "name": line.product_id.display_name,
                "product_qty": qty,
                "product_uom_id": line.product_uom_id.id,
                "price_unit": line.product_id.standard_price or line.unit_price,
                "date_planned": fields.Datetime.now(),
            })
        return po


class TeimSpareRequestLine(models.Model):
    _name = "teim.spare.request.line"
    _description = "Elevator Spare Part Request Line"

    spare_request_id = fields.Many2one(
        "teim.spare.request",
        required=True,
        ondelete="cascade",
    )
    product_id = fields.Many2one(
        "product.product",
        string="Spare Part",
        required=True,
        domain="[('is_storable', '=', True)]",
    )
    qty_requested = fields.Float(string="Requested Qty", default=1.0, required=True)
    qty_issued = fields.Float(string="Issued Qty", default=0.0)
    qty_returned = fields.Float(string="Returned Qty", default=0.0)
    qty_available = fields.Float(string="Available Qty", compute="_compute_qty_available", store=True)
    product_uom_id = fields.Many2one(related="product_id.uom_id", readonly=True)
    unit_price = fields.Float(related="product_id.lst_price", readonly=True)
    unit_cost = fields.Float(related="product_id.standard_price", readonly=True)
    return_ids = fields.One2many("teim.spare.return", inverse_name="spare_line_id")

    @api.depends("product_id", "spare_request_id.company_id")
    def _compute_qty_available(self):
        for line in self:
            if line.product_id:
                line.qty_available = line.product_id.sudo().with_company(
                    line.spare_request_id.company_id
                ).qty_available
            else:
                line.qty_available = 0.0

    def _refresh_availability(self):
        for line in self:
            if line.product_id:
                line.qty_available = line.product_id.sudo().with_company(
                    line.spare_request_id.company_id
                ).qty_available

    def _qty_remaining(self):
        self.ensure_one()
        flagged = sum(self.return_ids.filtered(lambda item: item.state == "flagged").mapped("qty"))
        return max(self.qty_issued - self.qty_returned - flagged, 0.0)

    @api.constrains("product_id")
    def _check_storable(self):
        for line in self:
            if line.product_id and not line.product_id.is_storable:
                raise UserError(_("%s does not track inventory.") % line.product_id.display_name)


class TeimSpareReturn(models.Model):
    _name = "teim.spare.return"
    _description = "Elevator Spare Part Return"
    _order = "id desc"

    spare_request_id = fields.Many2one("teim.spare.request", required=True, ondelete="cascade")
    spare_line_id = fields.Many2one("teim.spare.request.line", required=True, ondelete="cascade")
    product_id = fields.Many2one(related="spare_line_id.product_id", store=True, readonly=True)
    qty = fields.Float(required=True)
    reason = fields.Selection(SPARE_RETURN_REASONS, required=True, default="unused")
    disposition = fields.Selection(SPARE_RETURN_DISPOSITIONS, required=True, default="restock")
    request_replacement = fields.Boolean(string="Request Replacement")
    notes = fields.Text()
    state = fields.Selection(
        [("flagged", "Flagged"), ("done", "Processed"), ("cancelled", "Cancelled")],
        default="flagged",
        required=True,
    )
    picking_id = fields.Many2one("stock.picking", readonly=True)
    replacement_request_id = fields.Many2one("teim.spare.request", readonly=True)

    def action_cancel(self):
        self.filtered(lambda item: item.state == "flagged").write({"state": "cancelled"})
