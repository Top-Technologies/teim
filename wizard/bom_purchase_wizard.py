from odoo import fields, models, _
from odoo.exceptions import UserError


class TeimBomPurchaseWizard(models.TransientModel):
    _name = "teim.bom.purchase.wizard"
    _description = "Generate Purchase Order from BOM"

    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
    )
    bom_line_ids = fields.Many2many(
        comodel_name="teim.elevator.bom.line",
        string="BOM Lines",
        required=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Vendor",
        domain="[('supplier_rank', '>', 0)]",
    )

    def action_create_purchase_order(self):
        self.ensure_one()
        if not self.bom_line_ids:
            raise UserError(_("Please select at least one BOM line."))
        po_vals = {
            "partner_id": self.partner_id.id,
            "teim_elevator_project_id": self.elevator_project_id.id,
            "company_id": self.elevator_project_id.company_id.id,
            "order_line": [],
        }
        for bom_line in self.bom_line_ids:
            seller = bom_line.product_id._select_seller(
                partner_id=self.partner_id,
                quantity=bom_line.qty_required,
            )
            vendor = self.partner_id or (seller.partner_id if seller else False)
            if not po_vals["partner_id"] and vendor:
                po_vals["partner_id"] = vendor.id
            po_vals["order_line"].append((0, 0, {
                "product_id": bom_line.product_id.id,
                "name": bom_line.product_id.display_name,
                "product_qty": bom_line.qty_required,
                "product_uom_id": bom_line.product_id.uom_id.id,
                "price_unit": seller.price if seller else bom_line.product_id.standard_price,
                "teim_bom_line_id": bom_line.id,
            }))
        if not po_vals["partner_id"]:
            raise UserError(_("Please select a vendor."))
        po = self.env["purchase.order"].create(po_vals)
        return {
            "type": "ir.actions.act_window",
            "name": _("Purchase Order"),
            "res_model": "purchase.order",
            "res_id": po.id,
            "view_mode": "form",
            "target": "current",
        }
