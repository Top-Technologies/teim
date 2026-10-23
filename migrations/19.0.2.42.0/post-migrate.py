from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["teim.elevator.project"].search([])._teim_ensure_missing_installation_projects()
