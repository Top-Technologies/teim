from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.cr.execute(
        """
        UPDATE teim_service_request
           SET is_chargeable = TRUE
         WHERE is_chargeable IS DISTINCT FROM TRUE
        """
    )
