from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    agreements = env["teim.maintenance.agreement"].search([
        ("sale_order_id", "=", False),
        ("partner_id", "!=", False),
        ("state", "!=", "active"),
    ])
    agreements._teim_ensure_quotation()
