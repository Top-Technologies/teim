from odoo import api, fields, models


class AccountAnalyticLine(models.Model):
    _inherit = "account.analytic.line"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        index=True,
        ondelete="set null",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("teim_elevator_project_id") and vals.get("task_id"):
                task = self.env["project.task"].browse(vals["task_id"])
                if task.teim_elevator_project_id:
                    vals["teim_elevator_project_id"] = task.teim_elevator_project_id.id
        return super().create(vals_list)
