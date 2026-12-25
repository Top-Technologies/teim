def _column_exists(cr, table, column):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = %s
           AND column_name = %s
        """,
        (table, column),
    )
    return bool(cr.fetchone())


def _table_exists(cr, table):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.tables
         WHERE table_name = %s
        """,
        (table,),
    )
    return bool(cr.fetchone())


def _int_expr(cr, column):
    if _column_exists(cr, "crm_lead", column):
        return 'COALESCE("%s", 0)' % column
    return "0"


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
    if not _table_exists(cr, "crm_lead"):
        return
    where = ""
    if _column_exists(cr, "crm_lead", "is_elevator_crm"):
        where = "WHERE is_elevator_crm IS TRUE"
    cr.execute(
        """
        INSERT INTO teim_cost_unit_migration (
            lead_id, unit_count, total_stops, site_elevator_count, tech_floors
        )
        SELECT id,
               %s,
               %s,
               %s,
               %s
          FROM crm_lead
          %s
        """
        % (
            _int_expr(cr, "eb_unit_count"),
            _int_expr(cr, "eb_total_stops"),
            _int_expr(cr, "site_elevator_count"),
            _int_expr(cr, "tech_floors"),
            where,
        )
    )
