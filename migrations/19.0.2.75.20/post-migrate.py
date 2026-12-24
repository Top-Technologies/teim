from odoo import SUPERUSER_ID, api


UNIT_COPY_FIELDS = (
    "unit_index",
    "unit_ref",
    "site_lift_id",
    "location",
    "serial_no",
    "state",
    "survey_id",
    "technical_design_id",
    "handover_id",
    "maintenance_equipment_id",
    "commission_no",
    "end_of_production_date",
    "warranty_period",
    "warranty_start_date",
    "warranty_end_date",
    "cpsi_status",
    "maintenance_interval_months",
    "next_maintenance_date",
    "cpsi_five_year_alert_sent",
    "warranty_alert_date",
    "sale_order_id",
    "contract_value",
)

RELATED_MODELS = (
    ("teim.site.survey", "elevator_project_id", "unit_id"),
    ("teim.technical.design", "elevator_project_id", "unit_id"),
    ("teim.handover", "elevator_project_id", "unit_id"),
    ("teim.checklist.item", "elevator_project_id", "unit_id"),
    ("teim.commissioning.certificate", "elevator_project_id", "unit_id"),
    ("teim.elevator.bom.line", "elevator_project_id", "unit_id"),
    ("teim.service.request", "elevator_project_id", "unit_id"),
    ("project.task", "teim_elevator_project_id", "teim_unit_id"),
    ("maintenance.equipment", "teim_elevator_project_id", "teim_unit_id"),
)

RELINK_MODELS = RELATED_MODELS + (
    ("project.project", "teim_elevator_project_id", False),
    ("teim.project.cost", "elevator_project_id", False),
    ("purchase.order", "teim_elevator_project_id", False),
    ("stock.picking", "teim_elevator_project_id", False),
    ("account.move", "teim_elevator_project_id", False),
    ("teim.maintenance.agreement", "elevator_project_id", False),
)


def _unit_vals_from_project(project):
    vals = {"project_id": project.id}
    for field_name in UNIT_COPY_FIELDS:
        value = project[field_name]
        field = project._fields[field_name]
        vals[field_name] = value.id if field.type == "many2one" else value
    if not vals.get("unit_index"):
        vals["unit_index"] = 1
    if not vals.get("unit_ref"):
        vals["unit_ref"] = "L%s" % vals["unit_index"]
    if not vals.get("state"):
        vals["state"] = project.state or "installation"
    return vals


def _tag_project_records(env, project, unit):
    for model_name, project_field, unit_field in RELATED_MODELS:
        if model_name not in env:
            continue
        records = env[model_name].sudo().search([(project_field, "=", project.id)])
        if unit_field:
            records.filtered(lambda rec: not rec[unit_field]).write({unit_field: unit.id})


def _ensure_unit_for_project(env, project):
    Unit = env["teim.elevator.unit"].sudo()
    unit = project.unit_ids[:1]
    if not unit:
        unit = Unit.create(_unit_vals_from_project(project))
    if project.current_unit_id != unit:
        project.with_context(
            teim_skip_unit_sync=True,
            teim_skip_state_guard=True,
            teim_skip_equipment_sync=True,
        ).write({"current_unit_id": unit.id})
    _tag_project_records(env, project, unit)
    return unit


def _relink_project(env, source, target, unit):
    for model_name, project_field, unit_field in RELINK_MODELS:
        if model_name not in env:
            continue
        records = env[model_name].sudo().search([(project_field, "=", source.id)])
        vals = {project_field: target.id}
        if unit_field:
            vals[unit_field] = unit.id
        if records:
            records.write(vals)
    env["mail.message"].sudo().search([
        ("model", "=", "teim.elevator.project"),
        ("res_id", "=", source.id),
    ]).write({"res_id": target.id})
    env["mail.activity"].sudo().search([
        ("res_model", "=", "teim.elevator.project"),
        ("res_id", "=", source.id),
    ]).write({"res_id": target.id})
    env["ir.attachment"].sudo().search([
        ("res_model", "=", "teim.elevator.project"),
        ("res_id", "=", source.id),
    ]).write({"res_id": target.id})


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Project = env["teim.elevator.project"].sudo().with_context(active_test=False)
    projects = Project.search([], order="id")
    for project in projects:
        _ensure_unit_for_project(env, project)

    leads = projects.mapped("lead_id")
    for lead in leads:
        siblings = Project.search([("lead_id", "=", lead.id)], order="id")
        if len(siblings) <= 1:
            continue
        keeper = siblings[:1]
        extras = siblings[1:]
        used_indexes = set(keeper.unit_ids.mapped("unit_index"))
        contract_value = keeper.contract_value or 0.0
        for extra in extras:
            contract_value += extra.contract_value or 0.0
            unit_index = extra.unit_index or (max(used_indexes or [0]) + 1)
            while unit_index in used_indexes:
                unit_index += 1
            used_indexes.add(unit_index)
            unit_vals = _unit_vals_from_project(extra)
            unit_vals.update({
                "project_id": keeper.id,
                "unit_index": unit_index,
            })
            unit = env["teim.elevator.unit"].sudo().create(unit_vals)
            extra_unit = extra.unit_ids[:1]
            _relink_project(env, extra, keeper, unit)
            if extra_unit:
                extra_unit.unlink()
            extra.with_context(
                teim_skip_unit_sync=True,
                teim_skip_state_guard=True,
            ).unlink()
        keeper.with_context(
            teim_skip_unit_sync=True,
            teim_skip_state_guard=True,
            teim_skip_equipment_sync=True,
        ).write({
            "contract_value": contract_value,
            "current_unit_id": keeper.unit_ids.sorted("unit_index")[:1].id,
        })
        keeper._teim_load_current_unit()
        if lead.site_elevator_count and lead.site_elevator_count < len(keeper.unit_ids):
            lead.site_elevator_count = len(keeper.unit_ids)
