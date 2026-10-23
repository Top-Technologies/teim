def migrate(cr, version):
    cr.execute(
        """
        UPDATE teim_elevator_project
           SET state = 'testing'
         WHERE state = 'client_inspection'
        """
    )
