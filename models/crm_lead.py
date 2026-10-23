from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class CrmLead(models.Model):
    _inherit = "crm.lead"

    is_elevator_crm = fields.Boolean(string="Elevator CRM")
    site_shaft_width = fields.Float(string="Shaft Width (mm)")
    site_shaft_depth = fields.Float(string="Shaft Depth (mm)")
    site_pit_depth = fields.Float(string="Pit Depth (mm)")
    site_overhead_height = fields.Float(string="Overhead Height (mm)")
    site_machine_room_available = fields.Boolean(string="Machine Room Available")
    site_power_supply = fields.Char(string="Power Supply")
    site_door_opening_width = fields.Float(string="Door Opening Width (mm)")
    site_door_opening_height = fields.Float(string="Door Opening Height (mm)")
    site_floor_levels = fields.Text(string="Floor Levels")
    site_structural_requirements = fields.Text(string="Structural Requirements")
    site_customer_requirements = fields.Text(string="Customer Requirements")
    site_problems_constraints = fields.Text(string="Problems / Constraints")
    site_required_modifications = fields.Text(string="Required Modifications")
    site_attachment_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="crm_lead_site_attachment_rel",
        column1="lead_id",
        column2="attachment_id",
        string="Site Photographs",
    )
    site_project_name = fields.Char(
        string="Project Name",
        help="Building or project name.",
    )
    site_address = fields.Char(string="Site Address")
    site_project_ref = fields.Char(
        string="Project ID",
        help="Schindler project number, kept for cross reference.",
    )
    site_opportunity_ref = fields.Char(
        string="Opportunity ID",
        help="Schindler opportunity number.",
    )
    site_building_category = fields.Selection(
        selection=[
            ("premium_residential", "Premium Residential"),
        ],
        string="Building Category",
    )
    site_building_rise = fields.Selection(
        selection=[
            ("low", "Low rise (2-7)"),
            ("middle", "Middle rise (8-19)"),
            ("standard_high", "Standard High-rise (20-39 Stops)"),
            ("premium_high", "Premium High rise (40+)"),
        ],
        string="Building Rise",
    )
    site_market_segment = fields.Selection(
        selection=[
            ("residential", "Residential"),
            ("commercial", "Commercial"),
            ("hospital", "Hospital"),
        ],
        string="Market Segment",
    )
    site_success_probability = fields.Selection(
        selection=[
            ("low", "Low (25%)"),
            ("middle", "Middle (50%)"),
            ("high", "High (90%)"),
        ],
        string="Success Probability",
    )
    site_opportunity_status = fields.Selection(
        selection=[
            ("on_hold", "On hold"),
            ("in_progress", "In progress"),
            ("lost", "Lost"),
            ("won", "Won"),
        ],
        string="Opportunity Status",
    )
    site_elevator_category = fields.Selection(
        selection=[
            ("person", "Person elevator"),
            ("bed", "Bed elevator"),
            ("service", "Service elevator"),
        ],
        string="Elevator Category",
    )
    site_arrangement = fields.Selection(
        selection=[
            ("simplex", "Simplex"),
            ("duplex", "Duplex"),
        ],
        string="Arrangement",
    )
    site_product_line = fields.Selection(
        selection=[
            ("mrl", "MRL (machine-room-less)"),
            ("mra", "MRA (with machine room)"),
        ],
        string="Product Line",
    )
    site_shaft_construction = fields.Selection(
        selection=[
            ("concrete", "Concrete"),
            ("brick", "Brick"),
            ("steel", "Steel shaft"),
        ],
        string="Shaft Construction",
    )
    site_shaft_front = fields.Selection(
        selection=[
            ("front_open", "Front open"),
            ("closed_cutout", "Closed with cut-out"),
        ],
        string="Shaft Front",
    )
    site_shaft_divider = fields.Selection(
        selection=[
            ("wall", "Wall"),
            ("trimmer", "Trimmer"),
        ],
        string="Shaft Divider",
    )
    site_door_side = fields.Selection(
        selection=[
            ("left", "On the left side"),
            ("right", "On the right side"),
        ],
        string="Door Side",
    )
    site_start_date = fields.Date(string="Start Date")
    site_expected_order_date = fields.Date(string="Expected Order Receipt Date")
    site_first_offer_date = fields.Date(string="First Offer Submit Date")
    site_latest_offer_date = fields.Date(string="Latest Offer Submit Date")
    site_elevator_count = fields.Integer(string="Elevators (units)")
    site_escalator_count = fields.Integer(string="Escalators (units)")
    site_lift_ids = fields.One2many(
        comodel_name="teim.site.lift",
        inverse_name="lead_id",
        string="Lift Units",
    )
    site_shaft_approved_by = fields.Char(string="Shaft Sheet Approved By")
    site_shaft_approval_date = fields.Date(string="Approval Date")
    site_signed_shaft_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="crm_lead_signed_shaft_rel",
        column1="lead_id",
        column2="attachment_id",
        string="Signed Shaft Sheet",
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
    teim_purchase_order_ids = fields.One2many(
        comodel_name="purchase.order",
        inverse_name="teim_lead_id",
        string="Vendor Quotations",
    )
    teim_purchase_order_count = fields.Integer(
        compute="_compute_teim_purchase_order_count",
    )
    teim_elevator_project_ids = fields.One2many(
        comodel_name="teim.elevator.project",
        inverse_name="lead_id",
        string="Elevator Projects",
    )
    teim_elevator_project_count = fields.Integer(
        compute="_compute_teim_elevator_project_count",
    )

    @api.onchange("site_product_line")
    def _onchange_site_product_line(self):
        self.site_machine_room_available = self.site_product_line == "mra"

    @api.onchange("site_success_probability")
    def _onchange_site_success_probability(self):
        probability = {"low": 25.0, "middle": 50.0, "high": 90.0}
        if self.site_success_probability:
            self.probability = probability[self.site_success_probability]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "site_product_line" in vals and "site_machine_room_available" not in vals:
                vals["site_machine_room_available"] = vals["site_product_line"] == "mra"
        return super().create(vals_list)

    def write(self, vals):
        if "site_product_line" in vals and "site_machine_room_available" not in vals:
            vals = dict(vals)
            vals["site_machine_room_available"] = vals["site_product_line"] == "mra"
        return super().write(vals)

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
        for lead in self:
            if (
                lead.tech_model.brand_id
                and lead.tech_brand
                and lead.tech_model.brand_id != lead.tech_brand
            ):
                raise ValidationError(_("The model does not belong to the selected brand."))

    @api.depends("teim_purchase_order_ids")
    def _compute_teim_purchase_order_count(self):
        for lead in self:
            lead.teim_purchase_order_count = len(lead.teim_purchase_order_ids)

    @api.depends("teim_elevator_project_ids")
    def _compute_teim_elevator_project_count(self):
        for lead in self:
            lead.teim_elevator_project_count = len(lead.teim_elevator_project_ids)

    def action_view_vendor_quotations(self):
        self.ensure_one()
        action = {
            "type": "ir.actions.act_window",
            "name": _("Vendor Quotations"),
            "res_model": "purchase.order",
            "domain": [("teim_lead_id", "=", self.id)],
            "context": {
                "default_teim_lead_id": self.id,
                "default_origin": self.name,
            },
        }
        if len(self.teim_purchase_order_ids) == 1:
            action.update({
                "view_mode": "form",
                "res_id": self.teim_purchase_order_ids.id,
            })
        else:
            action["view_mode"] = "list,form"
        return action

    def action_vendor_quotation(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Vendor Quotation"),
            "res_model": "purchase.order",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_teim_lead_id": self.id,
                "default_origin": self.name,
            },
        }

    def _teim_main_purchase_order(self):
        self.ensure_one()
        orders = self.teim_purchase_order_ids.filtered(lambda order: order.state != "cancel")
        return orders.sorted("id")[-1:]

    def _teim_elevator_sale_order(self):
        self.ensure_one()
        orders = self.order_ids.filtered(lambda order: order.state != "cancel")
        confirmed = orders.filtered(lambda order: order.state not in ("draft", "sent"))
        return (confirmed or orders)[:1]

    def action_create_elevator_project(self):
        self.ensure_one()
        projects = self.teim_elevator_project_ids
        if not projects:
            projects = self._teim_create_elevator_project()
        if len(projects) == 1 and not projects.survey_id:
            survey = self.env["teim.site.survey"].create({
                "elevator_project_id": projects.id,
                "shaft_width": self.site_shaft_width,
                "shaft_depth": self.site_shaft_depth,
                "pit_depth": self.site_pit_depth,
                "overhead_height": self.site_overhead_height,
                "machine_room_available": self.site_machine_room_available,
                "power_supply": self.site_power_supply,
                "door_opening_width": self.site_door_opening_width,
                "door_opening_height": self.site_door_opening_height,
                "floor_levels": self.site_floor_levels,
                "structural_requirements": self.site_structural_requirements,
                "customer_requirements": self.site_customer_requirements,
                "problems_constraints": self.site_problems_constraints,
                "required_modifications": self.site_required_modifications,
                "attachment_ids": [(6, 0, self.site_attachment_ids.ids)],
            })
            return {
                "type": "ir.actions.act_window",
                "name": _("Site Survey"),
                "res_model": "teim.site.survey",
                "view_mode": "form",
                "res_id": survey.id,
                "target": "new",
            }
        return self._teim_open_elevator_projects(projects)

    def _teim_create_elevator_project(self):
        self.ensure_one()
        if not self.partner_id:
            raise UserError(_("Set the customer on this request before creating a project."))
        sale = self._teim_elevator_sale_order()
        if not sale or not self.teim_purchase_order_ids:
            raise UserError(_("Create a sales quotation and a vendor quotation first."))
        elevator_line = sale.order_line.filtered(
            lambda line: line.product_id.is_elevator and not line.display_type
        )[:1]
        project = self.env["teim.elevator.project"].create({
            "partner_id": self.partner_id.id,
            "lead_id": self.id,
            "sale_order_id": sale.id,
            "sale_order_line_id": elevator_line.id,
            "company_id": sale.company_id.id,
            "contract_value": (
                elevator_line.price_subtotal if elevator_line else sale.amount_untaxed
            ),
            "state": "installation",
            "elevator_type": self.tech_elevator_type.id,
            "brand": self.tech_brand.id,
            "model": self.tech_model.id,
            "landing_doors": self.tech_landing_doors,
            "capacity_kg": self.tech_capacity_kg,
            "capacity_persons": self.tech_capacity_persons,
            "floors": self.tech_floors,
            "stops": self.tech_stops,
            "speed_ms": self.tech_speed_ms,
            "drive_type": self.tech_drive_type.id,
            "door_type": self.tech_door_type,
            "shaft_width": self.tech_shaft_width or self.site_shaft_width,
            "shaft_depth": self.tech_shaft_depth or self.site_shaft_depth,
            "cabin_width": self.tech_cabin_width,
            "cabin_depth": self.tech_cabin_depth,
            "cabin_height": self.tech_cabin_height,
        })
        self.teim_purchase_order_ids.filtered(
            lambda order: not order.teim_elevator_project_id
        ).write({"teim_elevator_project_id": project.id})
        return project

    def _teim_open_elevator_projects(self, projects):
        self.ensure_one()
        action = {
            "type": "ir.actions.act_window",
            "name": _("Elevator Project"),
            "res_model": "teim.elevator.project",
            "target": "current",
        }
        if len(projects) == 1:
            action.update({
                "view_mode": "form",
                "res_id": projects.id,
            })
        else:
            action.update({
                "view_mode": "list,form",
                "domain": [("id", "in", projects.ids)],
            })
        return action
