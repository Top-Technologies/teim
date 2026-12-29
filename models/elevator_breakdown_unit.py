from odoo import fields, models


class TeimElevatorBreakdownUnit(models.Model):
    _name = "teim.elevator.breakdown.unit"
    _description = "Elevator Cost Breakdown Unit"
    _order = "sequence, id"

    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Opportunity",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    name = fields.Char(string="Unit", required=True, default="Unit")
    floors = fields.Integer(string="Number of Floors", default=12)
    capacity = fields.Char(string="Capacity", default="800KG")
