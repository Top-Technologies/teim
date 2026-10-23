from odoo import fields, models


class TeimElevatorType(models.Model):
    _name = "teim.elevator.type"
    _description = "Elevator Type"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    code = fields.Char(
        string="Code",
        help="Kept so existing projects still match the type they were given.",
    )
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("name_uniq", "unique(name)", "Elevator type names must be unique."),
        ("code_uniq", "unique(code)", "Elevator type codes must be unique."),
    ]


class TeimDriveType(models.Model):
    _name = "teim.drive.type"
    _description = "Drive Type"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    code = fields.Char(
        string="Code",
        help="Kept so existing projects still match the drive they were given.",
    )
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("name_uniq", "unique(name)", "Drive type names must be unique."),
        ("code_uniq", "unique(code)", "Drive type codes must be unique."),
    ]
