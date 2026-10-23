def _rename_char(cr, table, column):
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
    if not row or row[0] not in ("character varying", "text"):
        return
    legacy = "%s_legacy" % column
    cr.execute(
        'ALTER TABLE "%s" RENAME COLUMN "%s" TO "%s"' % (table, column, legacy)
    )


def migrate(cr, version):
    _rename_char(cr, "teim_elevator_project", "brand")
    _rename_char(cr, "teim_elevator_project", "model")
    _rename_char(cr, "crm_lead", "tech_brand")
    _rename_char(cr, "crm_lead", "tech_model")
