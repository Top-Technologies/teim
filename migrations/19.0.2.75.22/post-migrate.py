from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Project = env["teim.elevator.project"].sudo()
    sias_templates = env["teim.installation.task.template"]
    for xmlid in (
        "teim.teim_install_task_customer_training",
        "teim.teim_install_task_audit_report",
        "teim.teim_install_task_open_item_list",
    ):
        template = env.ref(xmlid, raise_if_not_found=False)
        if template:
            sias_templates |= template
    for elevator in Project.search([]):
        sias_projects = elevator.installation_project_ids.filtered(
            lambda project: project.teim_installation_group == "inspection"
        )
        if len(sias_projects) < 2 or not sias_templates:
            continue
        for installation in sias_projects:
            units = elevator._teim_installation_project_units(installation)
            if not units:
                continue
            misplaced = installation.task_ids.filtered(
                lambda task: task.teim_installation_template_id in sias_templates
                and task.teim_unit_id
                and task.teim_unit_id not in units
                and task.state != "1_done"
            )
            if misplaced:
                misplaced.unlink()
    Project.search([])._teim_ensure_missing_installation_tasks()
