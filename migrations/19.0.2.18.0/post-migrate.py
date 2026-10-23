from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    cr.execute(
        """
        UPDATE teim_elevator_project
           SET state = 'installation'
         WHERE state IN ('quotation', 'confirmed')
        """
    )
    env = api.Environment(cr, SUPERUSER_ID, {})
    projects = env["teim.elevator.project"].search([
        ("state", "=", "installation"),
        ("project_id", "=", False),
    ])
    projects._teim_ensure_installation_project()
