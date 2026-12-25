from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    requests = env["teim.service.request"].search([("request_type", "=", "maintenance")])
    for request in requests:
        task = request.fsm_task_id
        if not task:
            continue
        task.write({
            "teim_is_monthly_service": True,
            "teim_monthly_service_date": request.elevator_project_id.next_visit_date,
            "teim_visit_clock_in": request.clock_in,
            "teim_visit_clock_out": request.clock_out,
        })
        request.visit_line_ids.filtered(lambda line: not line.task_id).write({"task_id": task.id})
        task._teim_create_monthly_service_checklist()
    env["teim.elevator.project"].search([
        ("territory_id", "!=", False),
    ])._teim_create_monthly_service_tasks()
    cron = env.ref("teim.ir_cron_teim_monthly_visit", raise_if_not_found=False)
    if cron:
        cron.name = "TEIM: monthly service tasks"
    plan = env.ref("teim.plan_maintenance_monthly", raise_if_not_found=False)
    if plan:
        plan.name = "TEIM Monthly Service"
