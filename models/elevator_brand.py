from odoo import fields, models


class TeimBrand(models.Model):
    _name = "teim.brand"
    _description = "Elevator Brand"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    model_ids = fields.One2many(
        comodel_name="teim.elevator.model",
        inverse_name="brand_id",
        string="Models",
    )

    _name_uniq = models.Constraint(
        "UNIQUE(name)",
        "Brand names must be unique.",
    )


class TeimElevatorModel(models.Model):
    _name = "teim.elevator.model"
    _description = "Elevator Model"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    brand_id = fields.Many2one(
        comodel_name="teim.brand",
        string="Brand",
        ondelete="restrict",
        index=True,
    )
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _name_brand_uniq = models.Constraint(
        "UNIQUE(name, brand_id)",
        "This model already exists for the brand.",
    )
