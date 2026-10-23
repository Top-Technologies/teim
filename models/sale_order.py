from odoo import api, fields, models, _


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

    @api.depends("teim_elevator_project_ids")
    def _compute_teim_elevator_project_count(self):
        for order in self:
            order.teim_elevator_project_count = len(order.teim_elevator_project_ids)

    def action_confirm(self):
        res = super().action_confirm()
        self._teim_create_elevator_projects()
        return res

    def _teim_create_elevator_projects(self):
        Project = self.env["teim.elevator.project"]
        for order in self:
            lines = order.order_line.filtered(
                lambda line: line.product_id.is_elevator and not line.display_type
            )
            linked = order.teim_elevator_project_ids
            if order.opportunity_id:
                linked |= order.opportunity_id.teim_elevator_project_ids
            pending = linked.filtered(lambda project: not project.sale_order_line_id)
            for line in lines:
                existing = Project.search([("sale_order_line_id", "=", line.id)], limit=1)
                if existing:
                    continue
                if pending:
                    project = pending[0]
                    pending -= project
                    project.write({
                        "sale_order_id": order.id,
                        "sale_order_line_id": line.id,
                        "contract_value": line.price_subtotal,
                        "lead_id": project.lead_id.id or order.opportunity_id.id,
                    })
                    continue
                vals = order._teim_prepare_elevator_project_vals(line)
                project = Project.create(vals)
                if order.opportunity_id:
                    purchase = order.opportunity_id._teim_main_purchase_order()
                    if purchase and not purchase.teim_elevator_project_id:
                        purchase.teim_elevator_project_id = project.id

    def _teim_prepare_elevator_project_vals(self, line):
        self.ensure_one()
        product = line.product_id
        template = product.product_tmpl_id
        vals = {
            "partner_id": self.partner_id.id,
            "sale_order_id": self.id,
            "sale_order_line_id": line.id,
            "contract_value": line.price_subtotal,
            "company_id": self.company_id.id,
            "state": "installation",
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
        res = super().write(vals)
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

    def _teim_sync_contract_values(self):
        for order in self:
            for project in order.teim_elevator_project_ids.filtered(
                lambda p: p.state == "installation" and p.sale_order_line_id
            ):
                project.contract_value = project.sale_order_line_id.price_subtotal

    def action_view_teim_elevator_projects(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Elevator Projects"),
            "res_model": "teim.elevator.project",
            "view_mode": "list,form",
            "domain": [("sale_order_id", "=", self.id)],
        }
