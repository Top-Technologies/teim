def migrate(cr, version):
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS teim_cost_unit_migration (
            lead_id integer PRIMARY KEY,
            unit_count integer,
            total_stops integer,
            site_elevator_count integer,
            tech_floors integer
        )
        """
    )
    cr.execute("DELETE FROM teim_cost_unit_migration")
    cr.execute(
        """
        INSERT INTO teim_cost_unit_migration (
            lead_id, unit_count, total_stops, site_elevator_count, tech_floors
        )
        SELECT id,
               COALESCE(eb_unit_count, 0),
               COALESCE(eb_total_stops, 0),
               COALESCE(site_elevator_count, 0),
               COALESCE(tech_floors, 0)
          FROM crm_lead
         WHERE is_elevator_crm IS TRUE
        """
    )
