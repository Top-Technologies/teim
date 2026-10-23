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


def _restore(cr, table, legacy, column, type_table):
    if not _column_exists(cr, table, legacy):
        return
    cr.execute(
        'SELECT id, "%s" FROM "%s" WHERE "%s" IS NOT NULL' % (legacy, table, legacy)
    )
    for row_id, code in cr.fetchall():
        cr.execute(
            'SELECT id FROM "%s" WHERE code = %%s LIMIT 1' % type_table,
            (code,),
        )
        match = cr.fetchone()
        if match:
            cr.execute(
                'UPDATE "%s" SET "%s" = %%s WHERE id = %%s' % (table, column),
                (match[0], row_id),
            )
    cr.execute('ALTER TABLE "%s" DROP COLUMN "%s"' % (table, legacy))


def migrate(cr, version):
    _restore(cr, "teim_elevator_project", "elevator_type_legacy", "elevator_type", "teim_elevator_type")
    _restore(cr, "teim_elevator_project", "drive_type_legacy", "drive_type", "teim_drive_type")
    _restore(cr, "crm_lead", "tech_elevator_type_legacy", "tech_elevator_type", "teim_elevator_type")
    _restore(cr, "crm_lead", "tech_drive_type_legacy", "tech_drive_type", "teim_drive_type")
