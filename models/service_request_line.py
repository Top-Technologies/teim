from odoo import api, fields, models


class TeimServiceRequestLine(models.Model):
    _name = "teim.service.request.line"
    _description = "Service Request Parts Line"
    _order = "id"

    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    product_id = fields.Many2one(
        comodel_name="product.product",
        string="Part",
        required=True,
    )
    product_uom_id = fields.Many2one(
        related="product_id.uom_id",
        readonly=True,
    )
    quantity = fields.Float(string="Quantity", default=1.0, required=True)
    unit_cost = fields.Float(
        string="Unit Cost",
        compute="_compute_unit_cost",
        store=True,
    )
    subtotal = fields.Float(
        string="Subtotal",
        compute="_compute_subtotal",
        store=True,
    )
    stock_move_id = fields.Many2one(
        comodel_name="stock.move",
        string="Stock Move",
        copy=False,
        ondelete="set null",
    )
    company_id = fields.Many2one(
        related="service_request_id.company_id",
        store=True,
    )

    @api.depends("product_id")
    def _compute_unit_cost(self):
        for line in self:
            line.unit_cost = line.product_id.standard_price if line.product_id else 0.0

    @api.depends("quantity", "unit_cost")
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.unit_cost
