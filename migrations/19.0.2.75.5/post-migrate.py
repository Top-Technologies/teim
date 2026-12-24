def _xmlid_res_id(cr, module, name):
    cr.execute(
        """
        SELECT res_id
          FROM ir_model_data
         WHERE module = %s
           AND name = %s
        """,
        (module, name),
    )
    row = cr.fetchone()
    return row[0] if row else None


def migrate(cr, version):
    testing_id = _xmlid_res_id(cr, "teim", "teim_install_task_testing")
    commissioning_id = _xmlid_res_id(cr, "teim", "teim_install_task_commissioning")
    if testing_id:
        cr.execute(
            """
            UPDATE teim_installation_task_template
               SET name = 'Mechanical Revision'
             WHERE id = %s
            """,
            (testing_id,),
        )
        cr.execute(
            """
            UPDATE project_task
               SET name = 'Mechanical Revision'
             WHERE teim_installation_template_id = %s
               AND name IN ('1st Testing & Commissioning', 'Testing')
            """,
            (testing_id,),
        )
    if commissioning_id:
        cr.execute(
            """
            UPDATE teim_installation_task_template
               SET name = 'Testing & Commissioning'
             WHERE id = %s
            """,
            (commissioning_id,),
        )
        cr.execute(
            """
            UPDATE project_task
               SET name = 'Testing & Commissioning'
             WHERE teim_installation_template_id = %s
               AND name IN ('2nd Testing & Commissioning', 'Commissioning')
            """,
            (commissioning_id,),
        )

    mapping = (
        ("teim_checklist_mechanical_02", "teim_install_task_guide_rail"),
        ("teim_checklist_mechanical_03", "teim_install_task_machine"),
        ("teim_checklist_mechanical_04", "teim_install_task_machine"),
        ("teim_checklist_mechanical_05", "teim_install_task_counterweight"),
        ("teim_checklist_mechanical_06", "teim_install_task_cabin"),
        ("teim_checklist_electrical_02", "teim_install_task_electrical"),
        ("teim_checklist_electrical_03", "teim_install_task_electrical"),
        ("teim_checklist_electrical_04", "teim_install_task_safety"),
        ("teim_checklist_electrical_05", "teim_install_task_electrical"),
        ("teim_checklist_safety_02", "teim_install_task_safety"),
        ("teim_checklist_safety_03", "teim_install_task_safety"),
        ("teim_checklist_safety_04", "teim_install_task_safety"),
        ("teim_checklist_safety_05", "teim_install_task_safety"),
    )
    for item_xmlid, template_xmlid in mapping:
        item_id = _xmlid_res_id(cr, "teim", item_xmlid)
        template_id = _xmlid_res_id(cr, "teim", template_xmlid)
        if not item_id or not template_id:
            continue
        cr.execute(
            """
            UPDATE teim_checklist_template_item
               SET installation_template_id = %s
             WHERE id = %s
            """,
            (template_id, item_id),
        )
        cr.execute(
            """
            UPDATE teim_checklist_item AS item
               SET task_id = task.id
              FROM project_task AS task
             WHERE item.template_item_id = %s
               AND task.teim_elevator_project_id = item.elevator_project_id
               AND task.teim_installation_template_id = %s
               AND (item.task_id IS NULL OR item.task_id != task.id)
            """,
            (item_id, template_id),
        )
