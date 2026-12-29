from odoo import SUPERUSER_ID, api
from odoo.fields import Date


DEMO_PREFIX = "DEMO below 5000"


def _backfill_subtask_units(env):
    tasks = env["project.task"].search([
        ("parent_id", "!=", False),
        ("teim_unit_id", "=", False),
        ("parent_id.teim_unit_id", "!=", False),
    ])
    for task in tasks:
        task.write({
            "teim_unit_id": task.parent_id.teim_unit_id.id,
            "teim_elevator_project_id": (
                task.teim_elevator_project_id.id
                or task.parent_id.teim_elevator_project_id.id
            ),
        })


def _ensure_demo_subtasks(env, project):
    for unit in project.unit_ids:
        parent = env["project.task"].search([
            ("teim_elevator_project_id", "=", project.id),
            ("teim_unit_id", "=", unit.id),
            ("parent_id", "=", False),
        ], limit=1)
        if not parent:
            continue
        name = "%s subtask — %s" % (DEMO_PREFIX, unit.unit_ref)
        existing = env["project.task"].search([
            ("parent_id", "=", parent.id),
            ("name", "=", name),
        ], limit=1)
        if existing:
            continue
        env["project.task"].create({
            "name": name,
            "parent_id": parent.id,
            "project_id": parent.project_id.id,
            "teim_elevator_project_id": project.id,
            "teim_unit_id": unit.id,
        })


def _ensure_demo_service_requests(env, project, units):
    specs = [
        {
            "description": "%s callback" % DEMO_PREFIX,
            "request_type": "callback",
            "unit": units[0],
            "callback_day_type": "normal",
            "callback_date": Date.today(),
            "is_chargeable": True,
            "cost_name": "Callback travel and inspection",
            "cost_amount": 1250.0,
        },
        {
            "description": "%s repair" % DEMO_PREFIX,
            "request_type": "repair",
            "unit": units[min(1, len(units) - 1)],
            "cost_name": "Repair labour and other costs",
            "cost_amount": 1860.0,
        },
        {
            "description": "%s inspection" % DEMO_PREFIX,
            "request_type": "inspection",
            "unit": units[min(2, len(units) - 1)],
            "cost_name": "Inspection other costs",
            "cost_amount": 980.0,
        },
    ]
    Service = env["teim.service.request"]
    for spec in specs:
        existing = Service.search([
            ("elevator_project_id", "=", project.id),
            ("description", "=", spec["description"]),
        ], limit=1)
        if existing:
            if not existing.cost_line_ids:
                existing.write({
                    "cost_line_ids": [(0, 0, {
                        "name": spec["cost_name"],
                        "category": "other",
                        "amount": spec["cost_amount"],
                    })],
                })
            continue
        vals = {
            "elevator_project_id": project.id,
            "unit_id": spec["unit"].id,
            "request_type": spec["request_type"],
            "description": spec["description"],
            "cost_line_ids": [(0, 0, {
                "name": spec["cost_name"],
                "category": "other",
                "amount": spec["cost_amount"],
            })],
        }
        if spec["request_type"] == "callback":
            vals.update({
                "callback_day_type": spec["callback_day_type"],
                "callback_date": spec["callback_date"],
                "is_chargeable": spec["is_chargeable"],
            })
        Service.create(vals)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _backfill_subtask_units(env)
    project = env["teim.elevator.project"].search([("name", "=", "ELV-01754")], limit=1)
    if not project:
        project = env["teim.elevator.project"].search([
            ("unit_ids", "!=", False),
        ], limit=1)
    if not project:
        return
    if not project.maintenance_agreement_id:
        env["teim.maintenance.agreement"].create({
            "elevator_project_id": project.id,
            "partner_id": project.partner_id.id,
            "fee": 3000.0,
            "duration_months": 12,
        })
    units = project.unit_ids.sorted("unit_index")
    if units:
        _ensure_demo_service_requests(env, project, units)
        _ensure_demo_subtasks(env, project)
    requests = env["teim.service.request"].search([
        ("description", "ilike", DEMO_PREFIX),
    ])
    if requests:
        env.add_to_compute(requests._fields["repair_cost"], requests)
        env.add_to_compute(requests._fields["billable_amount"], requests)
        env.add_to_compute(requests._fields["is_below_5000"], requests)
        requests.flush_recordset([
            "parts_cost",
            "labor_cost",
            "other_cost",
            "repair_cost",
            "billable_amount",
            "is_below_5000",
        ])
