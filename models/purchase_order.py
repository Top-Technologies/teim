from odoo import api, fields, models, _
from odoo.tools.mail import html2plaintext


class PurchaseOrder(models.Model):
    _inherit = ["purchase.order", "documents.mixin", "teim.order.documents.mixin"]

    def _get_document_folder(self):
        folder = self.env.ref("teim.document_purchase_folder", raise_if_not_found=False)
        return folder or self.env["documents.document"]

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        ondelete="set null",
        index=True,
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        ondelete="set null",
        index=True,
    )
    teim_lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Client Request",
        ondelete="set null",
        index=True,
    )
    teim_missing_purchase_documents = fields.Char(
        compute="_compute_teim_missing_purchase_documents",
        string="Missing Purchase Documents",
    )

    @api.depends("teim_lead_id", "teim_elevator_project_id")
    def _compute_teim_missing_purchase_documents(self):
        for order in self:
            missing = order._teim_missing_purchase_documents()
            order.teim_missing_purchase_documents = ", ".join(missing)

    def _teim_purchase_document_haystack(self):
        self.ensure_one()
        names = []
        documents = self.env["documents.document"].search([
            ("res_model", "=", "purchase.order"),
            ("res_id", "=", self.id),
            ("type", "!=", "folder"),
        ])
        for document in documents:
            names.append(document.name or "")
            names.extend(document.tag_ids.mapped("name"))
        attachments = self.env["ir.attachment"].search([
            ("res_model", "=", "purchase.order"),
            ("res_id", "=", self.id),
        ])
        names.extend(attachments.mapped("name"))
        cleaned = []
        for name in names:
            text = (name or "").strip().lower()
            if not text:
                continue
            if any(text.startswith(prefix) for prefix in (
                "request for quotation",
                "purchase order",
            )):
                continue
            cleaned.append(text)
        return " ".join(cleaned)

    def _teim_missing_purchase_documents(self):
        self.ensure_one()
        haystack = self._teim_purchase_document_haystack()
        missing = []
        required = (
            ("PDMA", ("pdma",)),
            ("Proforma Invoice", ("proforma", "pro-forma", "pro forma")),
            ("Commercial Invoice", ("commercial invoice", "commercial_invoice")),
            ("Packing List", ("packing list", "packing_list")),
        )
        for label, aliases in required:
            if not any(alias in haystack for alias in aliases):
                missing.append(label)
        return missing


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    teim_bom_line_id = fields.Many2one(
        comodel_name="teim.elevator.bom.line",
        string="BOM Line",
        ondelete="set null",
        index=True,
    )

    def _prepare_stock_move_vals(self, picking, price_unit, product_uom_qty, product_uom):
        vals = super()._prepare_stock_move_vals(
            picking, price_unit, product_uom_qty, product_uom
        )
        if self.teim_bom_line_id:
            vals["teim_bom_line_id"] = self.teim_bom_line_id.id
        return vals


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        ondelete="set null",
        index=True,
        tracking=True,
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        ondelete="set null",
        index=True,
        copy=False,
    )

    @api.model_create_multi
    def create(self, vals_list):
        tickets = super().create(vals_list)
        tickets._teim_ensure_service_request()
        return tickets

    def write(self, vals):
        result = super().write(vals)
        if "teim_elevator_project_id" in vals:
            self._teim_ensure_service_request()
        return result

    def _teim_ticket_problem(self):
        self.ensure_one()
        text = html2plaintext(self.description or "").strip()
        return text or self.name or _("Helpdesk ticket")

    def _teim_ensure_service_request(self):
        """Create a repair service request only when this ticket names an elevator."""
        Request = self.env["teim.service.request"].sudo()
        for ticket in self:
            project = ticket.teim_elevator_project_id
            if not project:
                continue
            request = ticket.teim_service_request_id
            if request:
                if request.elevator_project_id != project:
                    request.elevator_project_id = project.id
                if not request.helpdesk_ticket_id:
                    request.helpdesk_ticket_id = ticket.id
                continue
            request = Request.create({
                "elevator_project_id": project.id,
                "description": ticket._teim_ticket_problem(),
                "request_type": "repair",
                "assigned_user_id": ticket.user_id.id or False,
                "helpdesk_ticket_id": ticket.id,
            })
            ticket.sudo().write({"teim_service_request_id": request.id})
            request.message_post(
                body=_("Opened from Helpdesk ticket %s.") % ticket.name,
                subtype_xmlid="mail.mt_note",
            )

    def action_open_teim_service_request(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Service Request"),
            "res_model": "teim.service.request",
            "view_mode": "form",
            "res_id": self.teim_service_request_id.id,
        }
