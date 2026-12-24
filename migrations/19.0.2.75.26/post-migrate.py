def migrate(cr, version):
    cr.execute(
        """
        UPDATE ir_act_window
           SET domain = '[]',
               context = '{}'
         WHERE id IN (
            SELECT res_id
              FROM ir_model_data
             WHERE module = 'teim'
               AND name = 'teim_spare_request_action'
               AND model = 'ir.actions.act_window'
         )
        """
    )
