from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["teim.elevator.project"].search([])._teim_create_monthly_service_tasks()
