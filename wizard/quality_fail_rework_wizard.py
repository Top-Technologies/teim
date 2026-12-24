from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TeimQualityFailReworkWizard(models.TransientModel):
    _name = "teim.quality.fail.rework.wizard"
    _description = "Quality Fail Rework"

    task_id = fields.Many2one(
        comodel_name="project.task",
        string="Quality Check",
        ondelete="cascade",
    )
    certificate_id = fields.Many2one(
        comodel_name="teim.commissioning.certificate",
        string="Certificate",
        ondelete="cascade",
    )
    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="cascade",
    )
    work_task_ids = fields.Many2many(
        comodel_name="project.task",
        relation="teim_quality_fail_rework_task_rel",
        column1="wizard_id",
        column2="task_id",
        string="Failed Tasks",
        required=True,
    )
    allowed_task_ids = fields.Many2many(
        comodel_name="project.task",
        relation="teim_quality_fail_allowed_task_rel",
        column1="wizard_id",
        column2="task_id",
        string="Allowed Tasks",
    )
    notes = fields.Text(string="Fail Notes")

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        task = self.env["project.task"].browse(values.get("task_id") or self.env.context.get("default_task_id"))
        certificate = self.env["teim.commissioning.certificate"].browse(
            values.get("certificate_id") or self.env.context.get("default_certificate_id")
        )
        if not task and certificate:
            task = certificate.task_id
        if task:
            values["task_id"] = task.id
            values["elevator_project_id"] = task.teim_elevator_project_id.id
            allowed = task._teim_quality_work_tasks()
            values["allowed_task_ids"] = [(6, 0, allowed.ids)]
            failed = task._teim_failed_checklist_work_tasks()
            if failed:
                values["work_task_ids"] = [(6, 0, failed.ids)]
        elif certificate:
            values["elevator_project_id"] = certificate.elevator_project_id.id
        return values

    def action_confirm(self):
        self.ensure_one()
        if not self.work_task_ids:
            raise UserError(_("Select the failed task that needs rework."))
        quality_task = self.task_id or self.certificate_id.task_id
        if not quality_task:
            raise UserError(_("The quality check work order is missing."))
        quality_task._teim_apply_quality_fail(self.work_task_ids, notes=self.notes)
        return {"type": "ir.actions.act_window_close"}
