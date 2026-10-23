from odoo import fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        index=True,
        ondelete="set null",
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        index=True,
        ondelete="set null",
    )
    teim_handover_id = fields.Many2one(
        comodel_name="teim.handover",
        string="Handover",
        index=True,
        ondelete="set null",
    )
    teim_picking_purpose = fields.Selection(
        selection=[
            ("receive", "Receive"),
            ("issue_site", "Issue to Site"),
            ("install", "Install / Consume"),
            ("service", "Service Parts"),
            ("handover", "Handover"),
        ],
        string="TEIM Purpose",
    )

    def button_validate(self):
        res = super().button_validate()
        self.filtered(lambda p: p.state == "done")._teim_update_bom_quantities()
        return res

    def _teim_update_bom_quantities(self):
        for picking in self:
            for move in picking.move_ids.filtered("teim_bom_line_id"):
                move.teim_bom_line_id._teim_recompute_from_moves()


class StockMove(models.Model):
    _inherit = "stock.move"

    teim_bom_line_id = fields.Many2one(
        comodel_name="teim.elevator.bom.line",
        string="BOM Line",
        ondelete="set null",
        index=True,
    )
    teim_service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        ondelete="set null",
        index=True,
    )
    teim_is_installed = fields.Boolean(
        string="Counts as Installed",
        help="When done, this move counts toward BOM installed quantity.",
    )

    def _action_done(self, cancel_backorder=False):
        res = super()._action_done(cancel_backorder=cancel_backorder)
        for move in self.filtered("teim_bom_line_id"):
            move.teim_bom_line_id._teim_recompute_from_moves()
        return res
