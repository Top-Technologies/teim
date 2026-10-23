from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    is_elevator = fields.Boolean(
        string="Is Elevator Product",
        help="When confirmed on a sales order, auto-creates a TEIM elevator project.",
    )
