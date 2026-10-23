from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    projects = env["teim.elevator.project"].search([("lead_id", "!=", False)])
    for project in projects:
        lead = project.lead_id
        vals = {}
        if not project.brand and lead.tech_brand:
            vals["brand"] = lead.tech_brand
        if not project.landing_doors and lead.tech_landing_doors:
            vals["landing_doors"] = lead.tech_landing_doors
        if vals:
            project.write(vals)
