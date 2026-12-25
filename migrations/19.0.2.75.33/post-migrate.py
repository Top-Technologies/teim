from dateutil.relativedelta import relativedelta

from odoo import SUPERUSER_ID, api, fields


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    units = env["teim.elevator.unit"].search([])
    for unit in units:
        start = unit._teim_handover_start()
        if not start:
            continue
        if not unit.warranty_start_date:
            period = unit.warranty_period or unit.project_id.warranty_period or 12
            unit.write({
                "warranty_start_date": start,
                "warranty_end_date": start + relativedelta(months=period),
            })
        unit._teim_schedule_next_cpsi()
    env["teim.elevator.project"].search([])._teim_sync_project_cpsi_from_units()
    env["teim.elevator.project"]._cron_move_no_agreement()
