from odoo import fields, models


class TeimTerritory(models.Model):
    _name = "teim.territory"
    _description = "Maintenance Territory"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name, id"

    name = fields.Char(required=True, tracking=True)
    company_id = fields.Many2one(
        comodel_name="res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    technician_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Technician",
        required=True,
        tracking=True,
        help="Field service visits in this territory are assigned to this technician.",
    )
    team_leader_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Team Leader",
        tracking=True,
        help="Team leader for this territory. Filled automatically when the territory is selected.",
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            "name_company_uniq",
            "unique(name, company_id)",
            "A territory with this name already exists in the company.",
        ),
    ]
