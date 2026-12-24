from odoo import fields, models, _
from odoo.exceptions import UserError

from odoo.addons.workshop_management.models.workshop_work_order import TIMER_PAUSE_REASONS


class TeimTaskTimerPauseWizard(models.TransientModel):
    _name = "teim.task.timer.pause.wizard"
    _description = "Pause Task Timer Reason"

    task_id = fields.Many2one(
        comodel_name="project.task",
        string="Task",
        required=True,
        ondelete="cascade",
    )
    pause_reason = fields.Selection(
        selection=TIMER_PAUSE_REASONS,
        string="Pause Reason",
        required=True,
    )
    notes = fields.Text(string="Notes")

    def action_confirm(self):
        self.ensure_one()
        if not self.pause_reason:
            raise UserError(_("Select a pause reason before pausing the timer."))
        self.task_id.action_teim_timer_pause(
            reason=self.pause_reason,
            notes=self.notes,
        )
        return {"type": "ir.actions.act_window_close"}
