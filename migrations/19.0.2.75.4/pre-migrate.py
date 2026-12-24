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
    data_type = _column_type(cr, "crm_lead", "sp_currency_label")
    if data_type not in ("character varying", "text", "character"):
        return
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS teim_spare_currency_migration (
            lead_id integer PRIMARY KEY,
            sp_currency_label varchar
        )
        """
    )
    cr.execute(
        """
        INSERT INTO teim_spare_currency_migration (lead_id, sp_currency_label)
        SELECT id, sp_currency_label
          FROM crm_lead
        ON CONFLICT (lead_id) DO NOTHING
        """
    )
    cr.execute("ALTER TABLE crm_lead DROP COLUMN IF EXISTS sp_currency_label")
