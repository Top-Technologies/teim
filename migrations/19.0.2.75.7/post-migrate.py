def migrate(cr, version):
    cr.execute(
        """
        UPDATE project_project
           SET name = replace(name::text, 'Overall Inspection', 'SIAS')::jsonb
         WHERE name::text LIKE '%Overall Inspection%'
        """
    )
    cr.execute(
        """
        UPDATE project_task
           SET name = 'Testing & Commissioning'
         WHERE name IN ('2nd Testing & Commissioning', 'Commissioning')
        """
    )
