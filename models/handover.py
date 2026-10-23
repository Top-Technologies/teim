from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TeimHandover(models.Model):
    _name = "teim.handover"
    _description = "Elevator Handover"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "handover_date desc, id desc"

    name = fields.Char(
        string="Handover Reference",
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
    partner_id = fields.Many2one(
        related="elevator_project_id.partner_id",
        store=True,
        readonly=True,
    )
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
    handover_date = fields.Date(string="Handover Date", tracking=True)
    handover_certificate = fields.Binary(string="Handover Certificate")
    as_built_docs = fields.Binary(string="As-Built Documents")
    manuals = fields.Binary(string="Manuals")
    warranty_certificate = fields.Binary(string="Warranty Certificate")
    maintenance_instructions = fields.Binary(string="Maintenance Instructions")
    spare_parts_list = fields.Text(string="Spare Parts List")
    training_record = fields.Binary(string="Training Record")
    customer_acceptance_signature = fields.Binary(string="Customer Acceptance Signature")
    sign_request_id = fields.Many2one("sign.request", string="Sign Request", copy=False)
    notes = fields.Text(string="Notes")
    company_id = fields.Many2one(
        related="elevator_project_id.company_id",
        store=True,
        readonly=True,
    )

    _sql_constraints = [
        (
            "elevator_project_uniq",
            "unique(elevator_project_id)",
            "Only one handover record is allowed per elevator project.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("teim.handover") or "New"
        records = super().create(vals_list)
        for rec in records:
            rec.elevator_project_id.handover_id = rec.id
        return records

    def action_confirm(self):
        for handover in self:
            handover.elevator_project_id._teim_require_final_paid()
            handover.elevator_project_id._teim_require_commissioning_approved()
            missing = handover._teim_missing_handover_requirements()
            if missing:
                raise UserError(_(
                    "The handover cannot be confirmed until these are set: %s"
                ) % ", ".join(missing))
            handover._teim_create_document_package()
            handover._teim_create_delivery_order()
            handover.state = "confirmed"
            if not handover.handover_date:
                handover.handover_date = fields.Date.context_today(self)
            project = handover.elevator_project_id
            if project.state == "testing":
                project.with_context(teim_skip_state_guard=True).write({
                    "state": "handover",
                })
            if project.state == "handover":
                project.with_context(teim_skip_state_guard=True).write({
                    "state": "warranty",
                })
            project._teim_schedule_next_maintenance()
            reference = handover.sign_request_id.reference if handover.sign_request_id else handover.name
            handover.message_post(
                body=_("Client signed the handover document %s.") % reference,
                subtype_xmlid="mail.mt_note",
            )

    def _teim_missing_handover_requirements(self):
        self.ensure_one()
        documents = (
            "handover_certificate",
            "as_built_docs",
            "manuals",
            "warranty_certificate",
            "maintenance_instructions",
            "spare_parts_list",
            "training_record",
        )
        missing = []
        for field_name in documents:
            value = self[field_name]
            if isinstance(value, str):
                filled = bool(value.strip())
            else:
                filled = bool(value)
            if not filled:
                missing.append(self._fields[field_name].string)
        if not self._teim_customer_has_signed():
            missing.append(self._fields["customer_acceptance_signature"].string)
        return missing

    def _teim_customer_has_signed(self):
        self.ensure_one()
        if self.customer_acceptance_signature:
            return True
        return bool(self.sign_request_id and self.sign_request_id.state == "signed")

    def _teim_create_document_package(self):
        self.ensure_one()
        project = self.elevator_project_id
        lines = [
            _("Handover document package"),
            _("Handover: %s") % self.name,
            _("Elevator: %s") % project.name,
            _("Customer: %s") % (self.partner_id.name or ""),
        ]
        if self.spare_parts_list:
            lines.extend(["", _("Spare parts"), self.spare_parts_list])
        project._teim_file_on_equipment(
            _("Handover package %s.txt") % self.name,
            "\n".join(lines),
            "teim.handover",
            self.id,
        )
        binaries = [
            ("handover_certificate", _("Handover certificate")),
            ("as_built_docs", _("As-built documents")),
            ("manuals", _("Manuals")),
            ("warranty_certificate", _("Warranty certificate")),
            ("maintenance_instructions", _("Maintenance instructions")),
            ("training_record", _("Training record")),
        ]
        folder = self.env.ref("teim.document_project_folder", raise_if_not_found=False)
        for field_name, label in binaries:
            data = self[field_name]
            if not data:
                continue
            name = "%s - %s" % (self.name, label)
            if self.env["documents.document"].search_count([
                ("res_model", "=", "teim.handover"),
                ("res_id", "=", self.id),
                ("name", "=", name),
            ]):
                continue
            attachment = self.env["ir.attachment"].with_context(no_document=True).create({
                "name": name,
                "datas": data,
                "res_model": "teim.handover",
                "res_id": self.id,
            })
            self.env["documents.document"].create({
                "name": name,
                "type": "binary",
                "attachment_id": attachment.id,
                "folder_id": folder.id if folder else False,
                "partner_id": self.partner_id.id,
                "owner_id": self.env.user.id,
                "res_model": "teim.handover",
                "res_id": self.id,
                "access_internal": "view",
                "access_via_link": "none",
            })

    def _teim_create_delivery_order(self):
        self.ensure_one()
        existing = self.env["stock.picking"].search([
            ("teim_handover_id", "=", self.id),
        ], limit=1)
        if existing:
            return existing
        project = self.elevator_project_id
        picking_type = self.env["stock.picking.type"].search([
            ("code", "=", "outgoing"),
            ("company_id", "=", project.company_id.id),
        ], limit=1)
        if not picking_type:
            raise UserError(_("No outgoing delivery type is configured."))
        src = picking_type.default_location_src_id
        dest = picking_type.default_location_dest_id or self.env["stock.location"].search([
            ("usage", "=", "customer"),
            ("company_id", "in", [project.company_id.id, False]),
        ], limit=1)
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id,
            "location_id": src.id,
            "location_dest_id": dest.id,
            "origin": self.name,
            "partner_id": self.partner_id.id,
            "teim_elevator_project_id": project.id,
            "teim_handover_id": self.id,
            "teim_picking_purpose": "handover",
            "company_id": project.company_id.id,
        })
        order = project.sale_order_id
        if order:
            for line in order.order_line.filtered(
                lambda item: not item.display_type and item.product_id.type != "service" and item.product_uom_qty > item.qty_delivered
            ):
                move_vals = {
                    "description_picking": line.name or line.product_id.display_name,
                    "product_id": line.product_id.id,
                    "product_uom_qty": line.product_uom_qty - line.qty_delivered,
                    "product_uom": line.product_uom_id.id,
                    "location_id": src.id,
                    "location_dest_id": dest.id,
                    "picking_id": picking.id,
                    "company_id": project.company_id.id,
                }
                if "sale_line_id" in self.env["stock.move"]._fields:
                    move_vals["sale_line_id"] = line.id
                self.env["stock.move"].create(move_vals)
        if picking.move_ids:
            picking.action_confirm()
        self.message_post(
            body=_("Handover delivery order %s was created.") % picking.name,
            subtype_xmlid="mail.mt_note",
        )
        return picking

    def action_send_sign_request(self):
        self.ensure_one()
        if "sign.request" not in self.env:
            raise UserError(_("Odoo Sign is not available."))
        template = self.env["sign.template"].search([], limit=1)
        if not template:
            raise UserError(_("Please create a Sign template first."))
        sign_request = self.env["sign.request"].create({
            "template_id": template.id,
            "reference": self.name,
            "subject": _("Handover %s") % self.name,
        })
        self.sign_request_id = sign_request.id
        return {
            "type": "ir.actions.act_window",
            "res_model": "sign.request",
            "res_id": sign_request.id,
            "view_mode": "form",
            "target": "current",
        }
