import re

from odoo import api, fields, models, _
from odoo.tools.misc import formatLang


class SaleOrder(models.Model):
    _inherit = ["sale.order", "documents.mixin", "teim.order.documents.mixin"]

    def _get_document_folder(self):
        folder = self.env.ref("teim.document_sale_folder", raise_if_not_found=False)
        return folder or self.env["documents.document"]

    teim_elevator_project_ids = fields.One2many(
        comodel_name="teim.elevator.project",
        inverse_name="sale_order_id",
        string="Elevator Projects",
    )
    teim_elevator_project_count = fields.Integer(
        compute="_compute_teim_elevator_project_count",
    )
    teim_maintenance_agreement_id = fields.Many2one(
        comodel_name="teim.maintenance.agreement",
        string="Maintenance Agreement",
        copy=False,
        index=True,
        ondelete="set null",
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        copy=False,
        index=True,
        ondelete="set null",
    )
    teim_sale_channel_locked = fields.Boolean(
        compute="_compute_teim_sale_channel_locked",
    )
    ex_work_date = fields.Date(string="Ex-Work Date", tracking=True)
    teim_missing_sale_documents = fields.Char(
        compute="_compute_teim_missing_sale_documents",
        string="Missing Order Documents",
    )
    teim_has_maintenance_months = fields.Boolean(
        compute="_compute_teim_maintenance_breakdown",
    )
    teim_maintenance_breakdown = fields.Html(
        string="Monthly Breakdown",
        compute="_compute_teim_maintenance_breakdown",
        sanitize=False,
    )

    @api.depends("teim_elevator_project_ids")
    def _compute_teim_elevator_project_count(self):
        for order in self:
            order.teim_elevator_project_count = len(order.teim_elevator_project_ids)

    @api.depends("opportunity_id.is_elevator_crm")
    def _compute_teim_sale_channel_locked(self):
        for order in self:
            order.teim_sale_channel_locked = bool(order.opportunity_id.is_elevator_crm)

    @api.depends(
        "opportunity_id.is_elevator_crm",
        "teim_elevator_project_ids",
        "teim_service_request_id",
        "teim_maintenance_agreement_id",
        "order_line.product_id",
        "teim_document_count",
        "message_attachment_count",
        "state",
    )
    def _compute_teim_missing_sale_documents(self):
        for order in self:
            if not order._teim_needs_sale_documents():
                order.teim_missing_sale_documents = False
                continue
            missing = order._teim_missing_sale_documents()
            order.teim_missing_sale_documents = ", ".join(missing)

    @api.depends(
        "order_line.teim_maintenance_month",
        "order_line.price_subtotal",
        "order_line.display_type",
        "currency_id",
    )
    def _compute_teim_maintenance_breakdown(self):
        for order in self:
            lines = order.order_line.filtered(lambda line: line.teim_maintenance_month and not line.display_type)
            order.teim_has_maintenance_months = bool(lines)
            if not lines:
                order.teim_maintenance_breakdown = False
                continue
            rows = []
            for line in lines.sorted(lambda item: item.teim_maintenance_month or fields.Date.today()):
                month_label = line.teim_maintenance_month.strftime("%B %Y") if line.teim_maintenance_month else (line.name or "")
                rows.append(
                    "<tr><td>%s</td><td class='text-end'>%s</td></tr>"
                    % (month_label, formatLang(order.env, line.price_subtotal, currency_obj=order.currency_id))
                )
            total = sum(lines.mapped("price_subtotal"))
            rows.append(
                "<tr><th>Total</th><th class='text-end'>%s</th></tr>"
                % formatLang(order.env, total, currency_obj=order.currency_id)
            )
            order.teim_maintenance_breakdown = (
                "<table class='table table-sm o_teim_month_breakdown'><thead><tr><th>Month</th><th class='text-end'>Amount</th></tr></thead><tbody>%s</tbody></table>"
                % "".join(rows)
            )

    def _teim_maintenance_month_lines(self):
        self.ensure_one()
        return self.order_line.filtered(lambda line: line.teim_maintenance_month and not line.display_type).sorted(
            lambda line: line.teim_maintenance_month
        )

    def _teim_elevator_channel_vals(self, vals):
        opportunity = self.env["crm.lead"].browse(vals.get("opportunity_id")) if vals.get("opportunity_id") else self.env["crm.lead"]
        if opportunity.is_elevator_crm and "workshop_sale_channel" in self._fields:
            vals = dict(vals)
            vals["workshop_sale_channel"] = "elevator"
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._teim_elevator_channel_vals(vals) for vals in vals_list]
        orders = super().create(vals_list)
        orders._teim_apply_elevator_sale_channel()
        orders._teim_sync_ex_work_date()
        return orders

    def action_confirm(self):
        warnings = self._teim_purchase_document_warnings() + self._teim_sale_document_warnings()
        res = super().action_confirm()
        self._teim_create_elevator_projects()
        if warnings:
            message = "\n".join(warnings)
            for order in self:
                order.message_post(
                    body=_("Document warning on confirmation:<br/>%s") % message.replace("\n", "<br/>"),
                    subtype_xmlid="mail.mt_note",
                )
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Documents missing"),
                    "message": message,
                    "type": "warning",
                    "sticky": True,
                    "next": {"type": "ir.actions.client", "tag": "reload"},
                },
            }
        return res

    def _teim_linked_purchase_orders(self):
        self.ensure_one()
        orders = self.env["purchase.order"]
        if self.opportunity_id:
            orders |= self.opportunity_id.teim_purchase_order_ids
        orders |= self.env["purchase.order"].search([
            ("teim_elevator_project_id", "in", self.teim_elevator_project_ids.ids),
            ("state", "!=", "cancel"),
        ]) if self.teim_elevator_project_ids else self.env["purchase.order"]
        return orders.filtered(lambda order: order.state != "cancel")

    def _teim_purchase_document_warnings(self):
        warnings = []
        for order in self.filtered(
            lambda sale: not sale.teim_service_request_id
            and not sale.teim_maintenance_agreement_id
            and (sale.opportunity_id.is_elevator_crm or sale.teim_elevator_project_ids)
        ):
            purchases = order._teim_linked_purchase_orders()
            if not purchases:
                warnings.append(_(
                    "%s: no purchase order is linked, so PDMA and the other purchase documents cannot be checked."
                ) % order.name)
                continue
            for purchase in purchases:
                missing = purchase._teim_missing_purchase_documents()
                if missing:
                    warnings.append(_(
                        "%(sale)s / %(purchase)s is missing: %(docs)s.",
                        sale=order.name,
                        purchase=purchase.name,
                        docs=", ".join(missing),
                    ))
        return warnings

    def _teim_needs_sale_documents(self):
        self.ensure_one()
        if self.state == "cancel":
            return False
        if self.teim_service_request_id or self.teim_maintenance_agreement_id:
            return False
        if self.opportunity_id.is_elevator_crm or self.teim_elevator_project_ids:
            return True
        return bool(self.order_line.filtered(
            lambda line: line.product_id.is_elevator and not line.display_type
        ))

    def _teim_sale_document_haystack(self):
        self.ensure_one()
        names = []
        if not isinstance(self.id, int):
            return ""
        documents = self.env["documents.document"].search([
            ("res_model", "=", "sale.order"),
            ("res_id", "=", self.id),
            ("type", "!=", "folder"),
        ])
        for document in documents:
            names.append(document.name or "")
            names.extend(document.tag_ids.mapped("name"))
        attachments = self.env["ir.attachment"].search([
            ("res_model", "=", "sale.order"),
            ("res_id", "=", self.id),
        ])
        names.extend(attachments.mapped("name"))
        cleaned = []
        for name in names:
            text = (name or "").strip().lower()
            if not text:
                continue
            if any(text.startswith(prefix) for prefix in (
                "quotation",
                "sales order",
                "pro-forma invoice",
                "proforma invoice",
            )):
                continue
            cleaned.append(text)
        return " ".join(cleaned)

    def _teim_missing_sale_documents(self):
        self.ensure_one()
        haystack = self._teim_sale_document_haystack()
        missing = []
        required = (
            ("PDM", (r"\bpdm\b",)),
            ("LMS", (r"\blms\b",)),
        )
        for label, patterns in required:
            if not any(re.search(pattern, haystack) for pattern in patterns):
                missing.append(label)
        return missing

    def _teim_sale_document_warnings(self):
        warnings = []
        for order in self.filtered(lambda sale: sale._teim_needs_sale_documents()):
            missing = order._teim_missing_sale_documents()
            if missing:
                warnings.append(_(
                    "%(sale)s is missing: %(docs)s.",
                    sale=order.name,
                    docs=", ".join(missing),
                ))
        return warnings

    def _teim_create_elevator_projects(self):
        Project = self.env["teim.elevator.project"]
        for order in self.filtered(
            lambda sale: not sale.teim_service_request_id and not sale.teim_maintenance_agreement_id
        ):
            if order.opportunity_id and order.opportunity_id.is_elevator_crm:
                order.opportunity_id._teim_ensure_elevator_projects(
                    order, require_purchase=False
                )
                purchase = order.opportunity_id._teim_main_purchase_order()
                first_project = order.opportunity_id.teim_elevator_project_ids[:1]
                if purchase and first_project and not purchase.teim_elevator_project_id:
                    purchase.teim_elevator_project_id = first_project.id
                continue
            lines = order.order_line.filtered(
                lambda line: line.product_id.is_elevator and not line.display_type
            )
            specs = []
            unit_number = 0
            contract_value = 0.0
            first_line = lines[:1]
            for line in lines:
                qty = max(int(line.product_uom_qty or 1), 1)
                contract_value += line.price_subtotal or 0.0
                for _offset in range(qty):
                    unit_number += 1
                    specs.append({
                        "unit_index": unit_number,
                        "unit_ref": "L%s" % unit_number,
                        "site_lift_id": False,
                        "floors": False,
                    })
            if not specs:
                continue
            existing = Project.search([
                ("sale_order_id", "=", order.id),
            ], order="id")
            if existing:
                project = existing[:1]
                if project.state == "installation":
                    project.contract_value = contract_value
                project._teim_ensure_units(specs)
                continue
            project = Project.create(order._teim_prepare_elevator_project_vals(
                first_line,
                unit_index=1,
                unit_ref="L1",
                contract_value=contract_value,
            ))
            project._teim_ensure_units(specs)

    def _teim_prepare_elevator_project_vals(self, line, unit_index=1, unit_ref=None, contract_value=None):
        self.ensure_one()
        product = line.product_id
        template = product.product_tmpl_id
        vals = {
            "partner_id": self.partner_id.id,
            "sale_order_id": self.id,
            "sale_order_line_id": line.id,
            "contract_value": line.price_subtotal if contract_value is None else contract_value,
            "company_id": self.company_id.id,
            "state": "installation",
            "ex_work_date": self.ex_work_date,
            "unit_index": unit_index,
            "unit_ref": unit_ref or "L%s" % unit_index,
            "location": unit_ref or "L%s" % unit_index,
        }
        if self.opportunity_id:
            vals["lead_id"] = self.opportunity_id.id
            if self.opportunity_id.partner_id:
                vals["partner_id"] = self.opportunity_id.partner_id.id
        # Copy elevator attributes from product attributes when present.
        attr_map = {
            "capacity_kg": ["capacity kg", "capacity (kg)", "capacity_kg"],
            "capacity_persons": ["capacity persons", "capacity (persons)", "capacity_persons"],
            "floors": ["floors", "number of floors"],
            "stops": ["stops", "number of stops"],
            "speed_ms": ["speed", "speed (m/s)", "speed_ms"],
            "model": ["model"],
        }
        for field_name, attr_names in attr_map.items():
            for ptav in template.attribute_line_ids:
                attr_name = ptav.attribute_id.name.lower()
                if attr_name in attr_names and ptav.value_ids:
                    value = ptav.value_ids[0].name
                    if field_name in ("capacity_kg", "speed_ms"):
                        try:
                            vals[field_name] = float(value)
                        except ValueError:
                            pass
                    elif field_name in ("capacity_persons", "floors", "stops"):
                        try:
                            vals[field_name] = int(float(value))
                        except ValueError:
                            pass
                    elif field_name == "model":
                        elevator_model = self.env["teim.elevator.model"].search(
                            [("name", "=", value)], limit=1
                        )
                        if elevator_model:
                            vals["model"] = elevator_model.id
                            if elevator_model.brand_id:
                                vals["brand"] = elevator_model.brand_id.id
                    else:
                        vals[field_name] = value
        lead = self.opportunity_id
        if lead and lead.tech_brand:
            vals["brand"] = lead.tech_brand.id
        if lead and lead.tech_model:
            vals["model"] = lead.tech_model.id
            if lead.tech_model.brand_id:
                vals["brand"] = lead.tech_model.brand_id.id
        return vals

    # Contract value follows the sales order while the project is still in installation.
    def write(self, vals):
        if "workshop_sale_channel" in vals and not self.env.context.get("teim_skip_sale_channel"):
            locked = self.filtered(lambda order: order.opportunity_id.is_elevator_crm)
            if locked and vals.get("workshop_sale_channel") != "elevator":
                vals = dict(vals)
                vals["workshop_sale_channel"] = "elevator"
        res = super().write(vals)
        if {"opportunity_id", "workshop_sale_channel"} & set(vals):
            self._teim_apply_elevator_sale_channel()
        if "ex_work_date" in vals:
            self._teim_sync_ex_work_date()
        if "order_line" in vals:
            self._teim_sync_contract_values()
        if (
            "subscription_state" in vals
            and not self.env.context.get("teim_defer_subscription_gate")
            and not self.env.context.get("teim_skip_subscription_gate")
        ):
            self._teim_apply_maintenance_gate()
        return res

    def _teim_apply_maintenance_gate(self):
        agreements = self.mapped("teim_maintenance_agreement_id")
        agreements._teim_apply_gate()

    def _teim_apply_elevator_sale_channel(self):
        if "workshop_sale_channel" not in self._fields:
            return
        elevator_orders = self.filtered(
            lambda order: order.opportunity_id.is_elevator_crm and order.workshop_sale_channel != "elevator"
        )
        if elevator_orders:
            elevator_orders.with_context(teim_skip_sale_channel=True).write({
                "workshop_sale_channel": "elevator",
            })

    def _teim_sync_ex_work_date(self):
        for order in self:
            if not order.ex_work_date:
                continue
            projects = order.teim_elevator_project_ids
            if order.opportunity_id:
                projects |= order.opportunity_id.teim_elevator_project_ids
            projects.filtered(lambda project: project.ex_work_date != order.ex_work_date).write({
                "ex_work_date": order.ex_work_date,
            })

    def _teim_sync_contract_values(self):
        for order in self:
            projects = order.teim_elevator_project_ids.filtered(
                lambda p: p.state == "installation" and p.sale_order_line_id
            )
            if order.opportunity_id:
                projects |= order.opportunity_id.teim_elevator_project_ids.filtered(
                    lambda p: p.state == "installation"
                )
            for project in projects:
                if project.lead_id:
                    project.contract_value = project.lead_id._teim_job_contract_value(order)
                else:
                    project.contract_value = order.amount_untaxed

    def action_view_teim_elevator_projects(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Elevator Projects"),
            "res_model": "teim.elevator.project",
            "view_mode": "list,form",
            "domain": [("sale_order_id", "=", self.id)],
        }


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        copy=False,
        index=True,
        ondelete="set null",
    )
    teim_maintenance_month = fields.Date(
        string="Maintenance Month",
        copy=False,
        index=True,
    )
