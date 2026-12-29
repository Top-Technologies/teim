from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    requests = env["teim.service.request"].search([])
    if requests:
        env.add_to_compute(requests._fields["billable_amount"], requests)
        env.add_to_compute(requests._fields["is_below_5000"], requests)
        requests.flush_recordset(["billable_amount", "is_below_5000"])
        converted = requests.filtered(
            lambda req: req.is_below_5000
            and req.sale_order_id
            and req.sale_order_id.teim_maintenance_agreement_id
        )
        converted.write({
            "below_5000_converted": True,
            "below_5000_invoiced": True,
        })
    agreements = env["teim.maintenance.agreement"].search([
        ("sale_order_id", "!=", False),
        ("sale_order_id.state", "in", ("draft", "sent")),
    ])
    agreements._teim_sync_draft_sale_line()
