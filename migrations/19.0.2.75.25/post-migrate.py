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


def migrate(cr, version):
    cr.execute(
        """
        DELETE FROM ir_ui_view
         WHERE id IN (
            SELECT res_id
              FROM ir_model_data
             WHERE module = 'teim'
               AND name IN (
                    'workshop_spare_request_view_form_teim',
                    'workshop_spare_request_view_list_teim'
               )
         )
        """
    )
    cr.execute(
        """
        DELETE FROM ir_model_data
         WHERE module = 'teim'
           AND name IN (
                'workshop_spare_request_view_form_teim',
                'workshop_spare_request_view_list_teim'
           )
        """
    )
    if _column_exists(cr, "workshop_spare_request", "teim_service_request_id"):
        cr.execute("ALTER TABLE workshop_spare_request DROP COLUMN IF EXISTS teim_service_request_id")
    if _column_exists(cr, "workshop_spare_request", "teim_elevator_project_id"):
        cr.execute("ALTER TABLE workshop_spare_request DROP COLUMN IF EXISTS teim_elevator_project_id")
