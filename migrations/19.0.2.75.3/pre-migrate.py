def _column_type(cr, table, column):
    cr.execute(
        """
        SELECT data_type
          FROM information_schema.columns
         WHERE table_name = %s
           AND column_name = %s
        """,
        (table, column),
    )
    row = cr.fetchone()
    return row[0] if row else None


def migrate(cr, version):
    text_columns = []
    for column in ("eb_site_location", "sp_site_location", "eb_model"):
        data_type = _column_type(cr, "crm_lead", column)
        if data_type in ("character varying", "text", "character"):
            text_columns.append(column)
    if not text_columns:
        return

    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS teim_cost_header_migration (
            lead_id integer PRIMARY KEY,
            eb_site_location varchar,
            sp_site_location varchar,
            eb_model varchar
        )
        """
    )
    cr.execute(
        """
        INSERT INTO teim_cost_header_migration (lead_id, eb_site_location, sp_site_location, eb_model)
        SELECT id, eb_site_location, sp_site_location, eb_model
          FROM crm_lead
        ON CONFLICT (lead_id) DO NOTHING
        """
    )
    for column in text_columns:
        cr.execute('ALTER TABLE crm_lead DROP COLUMN IF EXISTS "%s"' % column)
