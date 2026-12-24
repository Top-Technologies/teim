import math

from odoo import api, fields, models


class TeimSparePartBreakdownLine(models.Model):
    _name = "teim.spare.part.breakdown.line"
    _description = "Spare Part Cost Breakdown Line"
    _order = "sequence, id"

    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Opportunity",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one(
        comodel_name="product.product",
        string="Product",
    )
    name = fields.Char(string="Description", required=True)
    schindler_unit_price = fields.Float(string="Schindler Unit Price")
    quantity = fields.Float(string="Quantity", default=1.0)
    total_schindler_price = fields.Float(
        string="Total Schindler Price",
        compute="_compute_total_schindler_price",
        store=True,
    )
    percentage_share = fields.Float(
        string="Percentage",
        compute="_compute_tana_prices",
        store=True,
        digits=(16, 6),
    )
    tana_unit_price = fields.Float(
        string="Tana Unit Price",
        compute="_compute_tana_prices",
        store=True,
    )
    tana_total_price = fields.Float(
        string="Tana Total Price",
        compute="_compute_tana_prices",
        store=True,
    )
    tana_unit_price_roundup = fields.Float(
        string="Tana Unit Price Roundup",
        compute="_compute_tana_prices",
        store=True,
    )
    tana_total_price_roundup = fields.Float(
        string="Tana Total Price Roundup",
        compute="_compute_tana_prices",
        store=True,
    )

    @api.onchange("product_id")
    def _onchange_product_id(self):
        if self.product_id and not self.name:
            self.name = self.product_id.display_name

    @api.depends("schindler_unit_price", "quantity")
    def _compute_total_schindler_price(self):
        for line in self:
            line.total_schindler_price = (line.schindler_unit_price or 0.0) * (line.quantity or 0.0)

    @api.depends(
        "total_schindler_price",
        "quantity",
        "lead_id.sp_material_usd",
        "lead_id.sp_total_cost_etb",
    )
    def _compute_tana_prices(self):
        for line in self:
            quantity = line.quantity or 0.0
            material = line.lead_id.sp_material_usd or 0.0
            share = (line.total_schindler_price or 0.0) / material if material else 0.0
            tana_total = share * (line.lead_id.sp_total_cost_etb or 0.0)
            tana_unit = tana_total / quantity if quantity else 0.0
            roundup_unit = math.ceil(tana_unit) if tana_unit else 0.0
            line.percentage_share = share
            line.tana_total_price = tana_total
            line.tana_unit_price = tana_unit
            line.tana_unit_price_roundup = roundup_unit
            line.tana_total_price_roundup = roundup_unit * quantity
