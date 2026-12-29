from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class TeimSiteLift(models.Model):
    _name = "teim.site.lift"
    _description = "Site Measurement Lift"
    _order = "lead_id, id"

    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Client Request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(
        string="Lift No.",
        required=True,
        help="Configuration name, such as L1 or L2.",
    )
    elevator_category = fields.Selection(
        selection=[
            ("person", "Person elevator"),
            ("bed", "Bed elevator"),
            ("service", "Service elevator"),
        ],
        string="Elevator Category",
    )
    arrangement = fields.Selection(
        selection=[
            ("simplex", "Simplex"),
            ("duplex", "Duplex"),
        ],
        string="Arrangement",
        help="Duplex means two lifts share one shaft.",
    )
    vts_number = fields.Char(string="VTS Number")
    reference_number = fields.Char(string="VTS Reference number")
    machine_room_available = fields.Boolean(string="Machine Room Available")
    shaft_width = fields.Float(string="Shaft Width (mm)")
    shaft_depth = fields.Float(string="Shaft Depth (mm)")
    pit_depth = fields.Float(string="Pit Depth (mm)")
    overhead_height = fields.Float(string="Overhead Height (mm)")
    power_supply = fields.Char(string="Power Supply")
    door_opening_width = fields.Float(string="Door Opening Width (mm)")
    door_opening_height = fields.Float(string="Door Opening Height (mm)")
    floor_levels = fields.Text(string="Floor Levels")
    structural_requirements = fields.Text(string="Structural Requirements")
    customer_requirements = fields.Text(string="Customer Requirements")
    problems_constraints = fields.Text(string="Problems / Constraints")
    required_modifications = fields.Text(string="Required Modifications")
    floor_to_floor_height = fields.Float(
        string="Floor to Floor Height",
        help="Floor to floor height for this lift unit.",
    )
    travel_height = fields.Float(
        string="Travel Height",
        help="Travel height for this lift unit.",
    )
    tech_elevator_type = fields.Many2one(
        comodel_name="teim.elevator.type",
        string="Elevator Type",
        ondelete="restrict",
    )
    tech_brand = fields.Many2one(
        comodel_name="teim.brand",
        string="Brand",
        ondelete="restrict",
    )
    tech_model = fields.Many2one(
        comodel_name="teim.elevator.model",
        string="Model",
        ondelete="restrict",
        domain="[('brand_id', '=', tech_brand)]",
    )
    tech_capacity_kg = fields.Float(string="Capacity (kg)")
    tech_capacity_persons = fields.Integer(string="Capacity (persons)")
    tech_floors = fields.Integer(string="Number of Floors")
    tech_stops = fields.Integer(string="Number of Stops")
    tech_speed_ms = fields.Float(
        string="Speed (m/s)",
        help="Rated speed in metres per second.",
    )
    tech_drive_type = fields.Many2one(
        comodel_name="teim.drive.type",
        string="Drive Type",
        ondelete="restrict",
    )
    tech_door_type = fields.Selection(
        selection=[
            ("center_open", "Center Opening"),
            ("side_open", "Side Opening"),
            ("telescopic", "Telescopic"),
            ("other", "Other"),
        ],
        string="Door Type",
    )
    tech_landing_doors = fields.Integer(string="Landing Doors")
    tech_shaft_width = fields.Float(string="Shaft Width (mm)")
    tech_shaft_depth = fields.Float(string="Shaft Depth (mm)")
    tech_cabin_width = fields.Float(string="Cabin Width (mm)")
    tech_cabin_depth = fields.Float(string="Cabin Depth (mm)")
    tech_cabin_height = fields.Float(string="Cabin Height (mm)")
    full_shaft_width = fields.Integer(
        string="Full Shaft Width (mm)",
        help="Used when two lifts share one shaft.",
    )
    wall_thickness = fields.Integer(string="Wall Thickness (mm)")
    machine_room_height = fields.Integer(string="Machine Room Height (mm)")
    shaft_construction = fields.Selection(
        selection=[
            ("concrete", "Concrete"),
            ("brick", "Brick"),
            ("steel", "Steel shaft"),
        ],
        string="Shaft Construction",
    )
    shaft_front = fields.Selection(
        selection=[
            ("front_open", "Front open"),
            ("closed_cutout", "Closed with cut-out"),
        ],
        string="Shaft Front",
    )
    shaft_divider = fields.Selection(
        selection=[
            ("wall", "Wall"),
            ("trimmer", "Trimmer"),
        ],
        string="Shaft Divider",
        help="Trimmers are not supplied by Schindler.",
    )
    door_side = fields.Selection(
        selection=[
            ("left", "On the left side"),
            ("right", "On the right side"),
        ],
        string="Door Side",
    )
    total_travel = fields.Integer(
        string="Total Travel (mm)",
        compute="_compute_total_travel",
        store=True,
        help="Sum of the floor-to-floor distances.",
    )
    landing_ids = fields.One2many(
        comodel_name="teim.site.landing",
        inverse_name="lift_id",
        string="Landings",
    )

    @api.depends("landing_ids.floor_to_floor_distance")
    def _compute_total_travel(self):
        for lift in self:
            lift.total_travel = sum(lift.landing_ids.mapped("floor_to_floor_distance"))

    @api.onchange("tech_brand")
    def _onchange_tech_brand(self):
        if self.tech_model.brand_id and self.tech_model.brand_id != self.tech_brand:
            self.tech_model = False

    @api.onchange("tech_model")
    def _onchange_tech_model(self):
        if self.tech_model.brand_id and self.tech_brand != self.tech_model.brand_id:
            self.tech_brand = self.tech_model.brand_id

    @api.constrains("tech_brand", "tech_model")
    def _check_tech_brand_model(self):
        for lift in self:
            if (
                lift.tech_model.brand_id
                and lift.tech_brand
                and lift.tech_model.brand_id != lift.tech_brand
            ):
                raise ValidationError(_("The model does not belong to the selected brand."))


class TeimSiteLanding(models.Model):
    _name = "teim.site.landing"
    _description = "Site Measurement Landing"
    _order = "sequence, id"

    lift_id = fields.Many2one(
        comodel_name="teim.site.lift",
        string="Lift",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    landing_no = fields.Integer(
        string="Landing",
        compute="_compute_level_above_reference",
        store=True,
    )
    floor_designation = fields.Char(
        string="Floor Designation",
        help="For example G, 1, 2, or B1.",
    )
    is_main_landing = fields.Boolean(string="Main Landing")
    floor_to_floor_distance = fields.Integer(
        string="Floor-to-Floor Distance (mm)",
        default=3000,
    )
    level_above_reference = fields.Float(
        string="Floor Level Above Reference (m)",
        compute="_compute_level_above_reference",
        store=True,
        digits=(16, 3),
        help="Running total of the distances below this floor, in metres.",
    )

    @api.depends(
        "sequence",
        "floor_to_floor_distance",
        "lift_id.landing_ids.sequence",
        "lift_id.landing_ids.floor_to_floor_distance",
    )
    def _compute_level_above_reference(self):
        for landing in self:
            ordered = landing.lift_id.landing_ids.sorted(
                key=lambda item: (item.sequence, str(item.id))
            )
            running = 0
            number = 0
            landing.landing_no = 0
            landing.level_above_reference = 0.0
            for item in ordered:
                number += 1
                if item == landing:
                    landing.landing_no = number
                    landing.level_above_reference = running / 1000.0
                    break
                running += item.floor_to_floor_distance or 0

    @api.onchange("is_main_landing")
    def _onchange_is_main_landing(self):
        if not self.is_main_landing:
            return
        for landing in self.lift_id.landing_ids:
            if landing != self and landing.is_main_landing:
                landing.is_main_landing = False

    @api.constrains("is_main_landing", "lift_id")
    def _check_one_main_landing(self):
        for lift in self.mapped("lift_id"):
            if len(lift.landing_ids.filtered("is_main_landing")) > 1:
                raise ValidationError(_("Only one main landing is allowed for each lift."))
