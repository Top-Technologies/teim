def migrate(cr, version):
    cr.execute(
        """
        UPDATE teim_commissioning_certificate
           SET test_stage = CASE round
                WHEN 'first' THEN 'mechanical'
                WHEN 'second' THEN 'electrical'
                WHEN 'audit' THEN 'acceptance'
               END
         WHERE round IN ('first', 'second', 'audit')
           AND test_stage IS NULL
        """
    )
    cr.execute(
        """
        UPDATE project_task AS task
           SET teim_test_type = certificate.test_stage
          FROM teim_commissioning_certificate AS certificate
         WHERE certificate.task_id = task.id
           AND certificate.test_stage IN ('mechanical', 'electrical', 'acceptance')
           AND task.teim_test_type IS NULL
        """
    )
