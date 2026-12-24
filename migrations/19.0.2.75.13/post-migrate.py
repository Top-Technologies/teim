from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    projects = env["teim.elevator.project"].with_context(active_test=False).search([])
    for project in projects:
        vals = {}
        if not project.unit_index:
            vals["unit_index"] = 1
        if not project.unit_ref:
            vals["unit_ref"] = "L%s" % (vals.get("unit_index") or project.unit_index or 1)
        if vals:
            project.write(vals)
        unit = project.unit_ref or "L1"
        for installation in project.installation_project_ids:
            old_suffix = " - "
            label = installation.name or ""
            if " / %s - " % unit not in label and old_suffix in label:
                phase = label.split(old_suffix, 1)[-1]
                installation.name = "%s / %s - %s" % (project.name, unit, phase)
        for task in project.installation_project_ids.task_ids:
            name = task.name or ""
            marker = " — %s" % unit
            if name and marker not in name:
                task.name = "%s%s" % (name, marker)
        missing_unit = project.commissioning_certificate_ids.filtered(lambda cert: not cert.lift_unit)
        if missing_unit:
            missing_unit.write({"lift_unit": unit})
