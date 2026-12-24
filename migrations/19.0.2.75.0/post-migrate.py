from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    cr.execute(
        """
        SELECT 1
          FROM information_schema.tables
         WHERE table_name = 'teim_cost_unit_migration'
        """
    )
    saved = {}
    if cr.fetchone():
        cr.execute(
            """
            SELECT lead_id, unit_count, total_stops, site_elevator_count, tech_floors
              FROM teim_cost_unit_migration
            """
        )
        saved = {
            row[0]: {
                "unit_count": row[1],
                "total_stops": row[2],
                "site_elevator_count": row[3],
                "tech_floors": row[4],
            }
            for row in cr.fetchall()
        }
    leads = env["crm.lead"].search([("is_elevator_crm", "=", True)])
    Unit = env["teim.elevator.breakdown.unit"]
    for lead in leads:
        if lead.eb_unit_line_ids:
            continue
        previous = saved.get(lead.id, {})
        count = previous.get("unit_count") or previous.get("site_elevator_count") or 3
        stops = previous.get("total_stops") or 0
        base = stops // count if count and stops else (previous.get("tech_floors") or 12)
        remainder = stops % count if count and stops else 0
        Unit.create([
            {
                "lead_id": lead.id,
                "sequence": (index + 1) * 10,
                "name": "Unit %s" % (index + 1),
                "floors": base + (1 if index < remainder else 0),
            }
            for index in range(count)
        ])
    if leads:
        leads._compute_eb_unit_totals()
        leads._compute_elevator_breakdown()
        leads.flush_recordset()
    cr.execute("DROP TABLE IF EXISTS teim_cost_unit_migration")
