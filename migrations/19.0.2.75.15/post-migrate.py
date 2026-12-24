from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    agreements = env["teim.maintenance.agreement"].search([])
    agreements._teim_sync_unit_projects()
    for agreement in agreements:
        if agreement.elevator_project_id and agreement.state != "received":
            agreement.unit_count = len(agreement.unit_project_ids) or 1
        elif not agreement.unit_count:
            agreement.unit_count = 1
