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


def _currency_id(cr, name):
    cr.execute(
        """
        SELECT id
          FROM res_currency
         WHERE name = %s
         LIMIT 1
        """,
        (name,),
    )
    row = cr.fetchone()
    return row[0] if row else None


def migrate(cr, version):
    if not _column_exists(cr, "crm_lead", "sp_currency_label"):
        return
    usd_id = _currency_id(cr, "USD")
    eur_id = _currency_id(cr, "EUR")
    saved = {}
    if _table_exists(cr, "teim_spare_currency_migration"):
        cr.execute("SELECT lead_id, sp_currency_label FROM teim_spare_currency_migration")
        saved = {row[0]: (row[1] or "").strip().lower() for row in cr.fetchall()}

    cr.execute("SELECT id FROM crm_lead")
    for lead_id, in cr.fetchall():
        legacy = saved.get(lead_id, "usd")
        currency_id = eur_id if legacy == "eur" else usd_id
        if not currency_id:
            continue
        cr.execute(
            """
            UPDATE crm_lead
               SET sp_currency_label = COALESCE(sp_currency_label, %s)
             WHERE id = %s
            """,
            (currency_id, lead_id),
        )

    if _table_exists(cr, "teim_spare_currency_migration"):
        cr.execute("DROP TABLE teim_spare_currency_migration")
