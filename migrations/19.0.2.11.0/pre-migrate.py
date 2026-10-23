def _rename_selection(cr, table, column):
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
    _rename_selection(cr, "teim_elevator_project", "elevator_type")
    _rename_selection(cr, "teim_elevator_project", "drive_type")
    _rename_selection(cr, "crm_lead", "tech_elevator_type")
    _rename_selection(cr, "crm_lead", "tech_drive_type")
