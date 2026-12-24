def migrate(cr, version):
    cr.execute(
        """
        UPDATE teim_elevator_project AS project
           SET mechanical_advance_percent = settings.mechanical_advance_percent,
               electrical_advance_percent = settings.electrical_advance_percent
          FROM teim_settings AS settings
         WHERE settings.company_id = project.company_id
           AND COALESCE(project.mechanical_advance_percent, 0) = 0
           AND COALESCE(project.electrical_advance_percent, 0) = 0
           AND COALESCE(settings.mechanical_advance_percent, 0) > 0
           AND COALESCE(settings.electrical_advance_percent, 0) > 0
        """
    )
    cr.execute(
        """
        UPDATE teim_elevator_unit AS unit
           SET mechanical_advance_percent = project.mechanical_advance_percent,
               electrical_advance_percent = project.electrical_advance_percent
          FROM teim_elevator_project AS project
         WHERE unit.project_id = project.id
           AND COALESCE(unit.mechanical_advance_percent, 0) = 0
           AND COALESCE(unit.electrical_advance_percent, 0) = 0
           AND COALESCE(project.mechanical_advance_percent, 0) > 0
           AND COALESCE(project.electrical_advance_percent, 0) > 0
        """
    )
