from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    units = env["teim.elevator.breakdown.unit"].search([("capacity", "in", [False, ""])])
    for unit in units:
        lead = unit.lead_id
        lifts = lead.site_lift_ids.sorted("id")
        units_sorted = lead.eb_unit_line_ids.sorted("sequence")
        index = units_sorted.ids.index(unit.id) if unit.id in units_sorted.ids else 0
        lift = lifts[index] if index < len(lifts) else None
        unit.capacity = lead._teim_default_unit_capacity(lift)
    offers = env["teim.lift.offer"].search([])
    for offer in offers:
        offer._refresh_from_lead()
