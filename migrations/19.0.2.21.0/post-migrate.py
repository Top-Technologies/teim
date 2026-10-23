def migrate(cr, version):
    cr.execute(
        """
        UPDATE teim_site_survey
           SET state = 'submitted'
         WHERE state = 'tech_approved'
        """
    )
