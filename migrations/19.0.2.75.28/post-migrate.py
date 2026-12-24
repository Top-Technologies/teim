def migrate(cr, version):
    cr.execute(
        """
        UPDATE teim_handover AS handover
           SET unit_id = unit.id
          FROM teim_elevator_unit AS unit
         WHERE handover.unit_id IS NULL
           AND unit.project_id = handover.elevator_project_id
           AND unit.id = (
                SELECT current_unit_id
                  FROM teim_elevator_project
                 WHERE id = handover.elevator_project_id
           )
        """
    )
    cr.execute(
        """
        UPDATE teim_handover AS handover
           SET unit_id = unit.id
          FROM teim_elevator_unit AS unit
         WHERE handover.unit_id IS NULL
           AND unit.project_id = handover.elevator_project_id
           AND unit.unit_index = (
                SELECT MIN(unit_index)
                  FROM teim_elevator_unit
                 WHERE project_id = handover.elevator_project_id
           )
        """
    )
    cr.execute(
        """
        UPDATE teim_elevator_unit AS unit
           SET handover_id = handover.id
          FROM teim_handover AS handover
         WHERE handover.unit_id = unit.id
           AND (unit.handover_id IS NULL OR unit.handover_id != handover.id)
        """
    )
