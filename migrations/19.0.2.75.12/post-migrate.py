def migrate(cr, version):
    cr.execute(
        """
        UPDATE product_template
           SET recurring_invoice = FALSE
         WHERE id IN (
            SELECT res_id
              FROM ir_model_data
             WHERE module = 'teim'
               AND name = 'product_elevator_maintenance'
         )
        """
    )
