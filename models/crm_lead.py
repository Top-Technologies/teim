from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class CrmLead(models.Model):
    _inherit = "crm.lead"

    is_elevator_crm = fields.Boolean(string="Elevator CRM")
    current_site_lift_id = fields.Many2one(
        comodel_name="teim.site.lift",
        string="Lift Unit",
        copy=False,
        domain="[('lead_id', '=', id)]",
        help="Select a lift unit to view that unit's site measurement and technical assessment.",
    )
    site_shaft_width = fields.Float(
        related="current_site_lift_id.shaft_width",
        string="Shaft Width (mm)",
        readonly=False,
        store=True,
    )
    site_shaft_depth = fields.Float(
        related="current_site_lift_id.shaft_depth",
        string="Shaft Depth (mm)",
        readonly=False,
        store=True,
    )
    site_pit_depth = fields.Float(
        related="current_site_lift_id.pit_depth",
        string="Pit Depth (mm)",
        readonly=False,
        store=True,
    )
    site_overhead_height = fields.Float(
        related="current_site_lift_id.overhead_height",
        string="Overhead Height (mm)",
        readonly=False,
        store=True,
    )
    site_machine_room_available = fields.Boolean(
        related="current_site_lift_id.machine_room_available",
        string="Machine Room Available",
        readonly=False,
        store=True,
    )
    site_power_supply = fields.Char(
        related="current_site_lift_id.power_supply",
        string="Power Supply",
        readonly=False,
        store=True,
    )
    site_door_opening_width = fields.Float(
        related="current_site_lift_id.door_opening_width",
        string="Door Opening Width (mm)",
        readonly=False,
        store=True,
    )
    site_door_opening_height = fields.Float(
        related="current_site_lift_id.door_opening_height",
        string="Door Opening Height (mm)",
        readonly=False,
        store=True,
    )
    site_floor_levels = fields.Text(
        related="current_site_lift_id.floor_levels",
        string="Floor Levels",
        readonly=False,
        store=True,
    )
    site_structural_requirements = fields.Text(
        related="current_site_lift_id.structural_requirements",
        string="Structural Requirements",
        readonly=False,
        store=True,
    )
    site_customer_requirements = fields.Text(
        related="current_site_lift_id.customer_requirements",
        string="Customer Requirements",
        readonly=False,
        store=True,
    )
    site_problems_constraints = fields.Text(
        related="current_site_lift_id.problems_constraints",
        string="Problems / Constraints",
        readonly=False,
        store=True,
    )
    site_required_modifications = fields.Text(
        related="current_site_lift_id.required_modifications",
        string="Required Modifications",
        readonly=False,
        store=True,
    )
    site_floor_to_floor_height = fields.Float(
        related="current_site_lift_id.floor_to_floor_height",
        string="Floor to Floor Height",
        readonly=False,
        store=True,
    )
    site_travel_height = fields.Float(
        related="current_site_lift_id.travel_height",
        string="Travel Height",
        readonly=False,
        store=True,
    )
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
    site_latitude = fields.Float(string="Site Latitude", digits=(10, 7))
    site_longitude = fields.Float(string="Site Longitude", digits=(10, 7))
    site_map_located = fields.Boolean(
        string="Site Identified on Map",
        compute="_compute_site_map_located",
    )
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
        related="current_site_lift_id.elevator_category",
        string="Elevator Category",
        readonly=False,
        store=True,
    )
    site_arrangement = fields.Selection(
        related="current_site_lift_id.arrangement",
        string="Arrangement",
        readonly=False,
        store=True,
    )
    site_product_line = fields.Selection(
        selection=[
            ("mrl", "MRL (machine-room-less)"),
            ("mra", "MRA (with machine room)"),
        ],
        string="Product Line",
    )
    site_shaft_construction = fields.Selection(
        related="current_site_lift_id.shaft_construction",
        string="Shaft Construction",
        readonly=False,
        store=True,
    )
    site_shaft_front = fields.Selection(
        related="current_site_lift_id.shaft_front",
        string="Shaft Front",
        readonly=False,
        store=True,
    )
    site_shaft_divider = fields.Selection(
        related="current_site_lift_id.shaft_divider",
        string="Shaft Divider",
        readonly=False,
        store=True,
    )
    site_door_side = fields.Selection(
        related="current_site_lift_id.door_side",
        string="Door Side",
        readonly=False,
        store=True,
    )
    site_start_date = fields.Date(string="Start Date")
    site_expected_order_date = fields.Date(string="Expected Order Receipt Date")
    site_offer_date_ids = fields.One2many(
        comodel_name="teim.site.offer.date",
        inverse_name="lead_id",
        string="Offer Submit Dates",
    )
    site_first_offer_date = fields.Date(
        string="First Offer Submit Date",
        compute="_compute_site_offer_dates",
        store=True,
    )
    site_latest_offer_date = fields.Date(
        string="Latest Offer Submit Date",
        compute="_compute_site_offer_dates",
        store=True,
    )
    teim_activity_ids = fields.One2many(
        comodel_name="teim.crm.activity",
        inverse_name="lead_id",
        string="Activities",
    )
    site_elevator_count = fields.Integer(string="Elevators (units)")
    site_escalator_count = fields.Integer(string="Escalators (units)")
    site_escalator_width = fields.Float(string="Escalator Width (mm)")
    site_escalator_height = fields.Float(string="Escalator Height (mm)")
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
        related="current_site_lift_id.tech_elevator_type",
        string="Elevator Type",
        readonly=False,
        store=True,
    )
    tech_brand = fields.Many2one(
        related="current_site_lift_id.tech_brand",
        string="Brand",
        readonly=False,
        store=True,
    )
    tech_model = fields.Many2one(
        related="current_site_lift_id.tech_model",
        string="Model",
        readonly=False,
        store=True,
        domain="[('brand_id', '=', tech_brand)]",
    )
    tech_capacity_kg = fields.Float(
        related="current_site_lift_id.tech_capacity_kg",
        string="Capacity (kg)",
        readonly=False,
        store=True,
    )
    tech_capacity_persons = fields.Integer(
        related="current_site_lift_id.tech_capacity_persons",
        string="Capacity (persons)",
        readonly=False,
        store=True,
    )
    tech_floors = fields.Integer(
        related="current_site_lift_id.tech_floors",
        string="Number of Floors",
        readonly=False,
        store=True,
    )
    tech_stops = fields.Integer(
        related="current_site_lift_id.tech_stops",
        string="Number of Stops",
        readonly=False,
        store=True,
    )
    tech_speed_ms = fields.Float(
        related="current_site_lift_id.tech_speed_ms",
        string="Speed (m/s)",
        readonly=False,
        store=True,
        help="Rated speed in metres per second.",
    )
    tech_drive_type = fields.Many2one(
        related="current_site_lift_id.tech_drive_type",
        string="Drive Type",
        readonly=False,
        store=True,
    )
    tech_door_type = fields.Selection(
        related="current_site_lift_id.tech_door_type",
        string="Door Type",
        readonly=False,
        store=True,
    )
    tech_landing_doors = fields.Integer(
        related="current_site_lift_id.tech_landing_doors",
        string="Landing Doors",
        readonly=False,
        store=True,
    )
    tech_shaft_width = fields.Float(
        related="current_site_lift_id.tech_shaft_width",
        string="Shaft Width (mm)",
        readonly=False,
        store=True,
    )
    tech_shaft_depth = fields.Float(
        related="current_site_lift_id.tech_shaft_depth",
        string="Shaft Depth (mm)",
        readonly=False,
        store=True,
    )
    tech_cabin_width = fields.Float(
        related="current_site_lift_id.tech_cabin_width",
        string="Cabin Width (mm)",
        readonly=False,
        store=True,
    )
    tech_cabin_depth = fields.Float(
        related="current_site_lift_id.tech_cabin_depth",
        string="Cabin Depth (mm)",
        readonly=False,
        store=True,
    )
    tech_cabin_height = fields.Float(
        related="current_site_lift_id.tech_cabin_height",
        string="Cabin Height (mm)",
        readonly=False,
        store=True,
    )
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
    teim_units_pending = fields.Boolean(
        compute="_compute_teim_units_pending",
    )

    @api.depends("site_latitude", "site_longitude")
    def _compute_site_map_located(self):
        for lead in self:
            lead.site_map_located = bool(lead.site_latitude and lead.site_longitude)

    @api.depends("site_offer_date_ids.offer_date")
    def _compute_site_offer_dates(self):
        for lead in self:
            dates = [date for date in lead.site_offer_date_ids.mapped("offer_date") if date]
            lead.site_first_offer_date = min(dates) if dates else False
            lead.site_latest_offer_date = max(dates) if dates else False

    def _teim_sync_offer_dates(self):
        self.invalidate_recordset(["site_offer_date_ids", "site_first_offer_date", "site_latest_offer_date"])
        self._compute_site_offer_dates()

    def action_locate_site_address(self):
        self.ensure_one()
        if not self.site_address:
            raise UserError(_("Enter the site address before locating it on the map."))
        geocoder = self.env["base.geocoder"]
        result = geocoder.geo_find(self.site_address)
        if not result:
            raise UserError(_("The site address could not be identified on the map."))
        self.write({
            "site_latitude": result[0],
            "site_longitude": result[1],
        })
        return True

    def action_set_site_from_map(self, latitude, longitude):
        self.ensure_one()
        values = {
            "site_latitude": latitude,
            "site_longitude": longitude,
        }
        reverse = self.env["base.geocoder"]._call_openstreetmap_reverse(latitude, longitude)
        address = reverse.get("display_name") if reverse else False
        if address:
            values["site_address"] = address
        self.write(values)
        return {
            "site_address": self.site_address,
            "site_latitude": self.site_latitude,
            "site_longitude": self.site_longitude,
        }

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
        leads = super().create(vals_list)
        leads._teim_ensure_site_lifts()
        leads._teim_ensure_current_site_lift()
        return leads

    def write(self, vals):
        if "site_product_line" in vals and "site_machine_room_available" not in vals:
            vals = dict(vals)
            vals["site_machine_room_available"] = vals["site_product_line"] == "mra"
        result = super().write(vals)
        if "site_elevator_count" in vals:
            self._teim_ensure_site_lifts()
        self._teim_ensure_current_site_lift()
        return result

    def _teim_ensure_current_site_lift(self):
        for lead in self:
            if lead.current_site_lift_id and lead.current_site_lift_id.lead_id == lead:
                continue
            first = lead.site_lift_ids.sorted("id")[:1]
            if first:
                super(CrmLead, lead).write({"current_site_lift_id": first.id})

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

    @api.depends(
        "teim_elevator_project_ids",
        "teim_elevator_project_ids.unit_ids",
        "site_elevator_count",
        "site_lift_ids",
        "order_ids.order_line.product_uom_qty",
        "order_ids.order_line.product_id",
        "order_ids.state",
    )
    def _compute_teim_units_pending(self):
        for lead in self:
            sale = lead._teim_elevator_sale_order()
            needed = len(lead._teim_unit_specs(sale))
            created_units = len(lead.teim_elevator_project_ids.mapped("unit_ids"))
            if not created_units:
                created_units = len(lead.teim_elevator_project_ids)
            lead.teim_units_pending = created_units < needed

    @api.onchange("site_elevator_count")
    def _onchange_site_elevator_count(self):
        if not self.is_elevator_crm or self.site_elevator_count <= 0:
            return
        existing_names = set(self.site_lift_ids.mapped("name"))
        commands = []
        for index in range(1, self.site_elevator_count + 1):
            name = "L%s" % index
            if name not in existing_names and len(self.site_lift_ids) + len(commands) < self.site_elevator_count:
                commands.append(fields.Command.create({"name": name}))
        if commands:
            self.site_lift_ids = commands

    def _teim_ensure_site_lifts(self):
        Lift = self.env["teim.site.lift"]
        for lead in self.filtered("is_elevator_crm"):
            count = lead.site_elevator_count or 0
            if count <= 0:
                continue
            existing_names = set(lead.site_lift_ids.mapped("name"))
            for index in range(1, count + 1):
                if len(lead.site_lift_ids) >= count:
                    break
                name = "L%s" % index
                if name in existing_names:
                    continue
                Lift.create({
                    "lead_id": lead.id,
                    "name": name,
                })
                existing_names.add(name)
            lead._teim_ensure_current_site_lift()

    def _teim_elevator_sale_qty(self, sale):
        if not sale:
            return 0
        lines = sale.order_line.filtered(
            lambda line: line.product_id.is_elevator and not line.display_type
        )
        return int(sum(lines.mapped("product_uom_qty")))

    def _teim_unit_specs(self, sale=None):
        self.ensure_one()
        specs = []
        if self.site_lift_ids:
            for index, lift in enumerate(self.site_lift_ids.sorted("id"), start=1):
                specs.append({
                    "unit_index": index,
                    "unit_ref": (lift.name or "").strip() or "L%s" % index,
                    "site_lift_id": lift.id,
                    "floors": len(lift.landing_ids) or lift.tech_floors or self.tech_floors,
                })
            return specs
        count = self.site_elevator_count or self._teim_elevator_sale_qty(sale) or 1
        count = max(int(count), 1)
        for index in range(1, count + 1):
            specs.append({
                "unit_index": index,
                "unit_ref": "L%s" % index,
                "site_lift_id": False,
                "floors": self.tech_floors,
            })
        return specs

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

    def _prepare_opportunity_quotation_context(self):
        quotation_context = super()._prepare_opportunity_quotation_context()
        if self.is_elevator_crm:
            quotation_context["default_workshop_sale_channel"] = "elevator"
        return quotation_context

    def action_new_quotation(self):
        self.ensure_one()
        if self.is_elevator_crm:
            return {
                "type": "ir.actions.act_window",
                "name": _("Cost Breakdown Quotation"),
                "res_model": "teim.cost.breakdown.quotation.wizard",
                "view_mode": "form",
                "target": "new",
                "context": {
                    "default_lead_id": self.id,
                },
            }
        return super().action_new_quotation()

    def _teim_blank_quotation_action(self):
        self.ensure_one()
        return super().action_new_quotation()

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
        created = self._teim_ensure_elevator_projects()
        projects = self.teim_elevator_project_ids
        surveys = self.env["teim.site.survey"]
        for project in projects:
            for unit in project.unit_ids.filtered(lambda item: not item.survey_id):
                surveys |= self.env["teim.site.survey"].create(
                    self._teim_prepare_unit_survey_vals(project, unit)
                )
        if len(surveys) == 1 and len(projects) == 1:
            return {
                "type": "ir.actions.act_window",
                "name": _("Site Survey"),
                "res_model": "teim.site.survey",
                "view_mode": "form",
                "res_id": surveys.id,
                "target": "new",
            }
        return self._teim_open_elevator_projects(projects)

    def _teim_prepare_unit_survey_vals(self, project, unit=None):
        self.ensure_one()
        unit = unit or project.current_unit_id
        lift = unit.site_lift_id if unit else self.current_site_lift_id
        return {
            "elevator_project_id": project.id,
            "unit_id": unit.id if unit else False,
            "shaft_width": (lift.shaft_width if lift else False) or self.site_shaft_width,
            "shaft_depth": (lift.shaft_depth if lift else False) or self.site_shaft_depth,
            "pit_depth": (lift.pit_depth if lift else False) or self.site_pit_depth,
            "overhead_height": (lift.overhead_height if lift else False) or self.site_overhead_height,
            "machine_room_available": lift.machine_room_available if lift else self.site_machine_room_available,
            "power_supply": (lift.power_supply if lift else False) or self.site_power_supply,
            "door_opening_width": (lift.door_opening_width if lift else False) or self.site_door_opening_width,
            "door_opening_height": (lift.door_opening_height if lift else False) or self.site_door_opening_height,
            "floor_levels": (lift.floor_levels if lift else False) or self.site_floor_levels,
            "structural_requirements": (lift.structural_requirements if lift else False) or self.site_structural_requirements,
            "customer_requirements": (lift.customer_requirements if lift else False) or self.site_customer_requirements,
            "problems_constraints": (lift.problems_constraints if lift else False) or self.site_problems_constraints,
            "required_modifications": (lift.required_modifications if lift else False) or self.site_required_modifications,
            "attachment_ids": [(6, 0, self.site_attachment_ids.ids)],
        }

    def _teim_job_contract_value(self, sale):
        self.ensure_one()
        orders = self.order_ids.filtered(
            lambda order: order.state != "cancel"
            and not order.teim_service_request_id
            and not order.teim_maintenance_agreement_id
        )
        if sale:
            orders |= sale
        total = 0.0
        for order in orders:
            elevator_lines = order.order_line.filtered(
                lambda line: line.product_id.is_elevator and not line.display_type
            )
            total += sum(elevator_lines.mapped("price_subtotal")) if elevator_lines else order.amount_untaxed
        return total

    def _teim_unit_contract_value(self, sale, unit_count):
        total = self._teim_job_contract_value(sale)
        return total / unit_count if unit_count else total

    def _teim_prepare_job_project_vals(self, sale, specs, contract_value):
        self.ensure_one()
        first = specs[0] if specs else {
            "unit_index": 1,
            "unit_ref": "L1",
            "site_lift_id": False,
            "floors": self.tech_floors,
        }
        lift = self.env["teim.site.lift"].browse(first.get("site_lift_id")) if first.get("site_lift_id") else self.current_site_lift_id
        elevator_line = sale.order_line.filtered(
            lambda line: line.product_id.is_elevator and not line.display_type
        )[:1] if sale else self.env["sale.order.line"]
        return {
            "partner_id": self.partner_id.id,
            "lead_id": self.id,
            "sale_order_id": sale.id if sale else False,
            "sale_order_line_id": elevator_line.id,
            "company_id": sale.company_id.id if sale else self.company_id.id,
            "contract_value": contract_value,
            "state": "installation",
            "site_name": self.site_project_name,
            "location": first["unit_ref"],
            "unit_index": first["unit_index"],
            "unit_ref": first["unit_ref"],
            "site_lift_id": first.get("site_lift_id") or False,
            "elevator_type": (lift.tech_elevator_type or self.tech_elevator_type).id,
            "brand": (lift.tech_brand or self.tech_brand).id,
            "model": (lift.tech_model or self.tech_model).id,
            "landing_doors": lift.tech_landing_doors or self.tech_landing_doors,
            "capacity_kg": lift.tech_capacity_kg or self.tech_capacity_kg,
            "capacity_persons": lift.tech_capacity_persons or self.tech_capacity_persons,
            "floors": first.get("floors") or lift.tech_floors or self.tech_floors,
            "stops": lift.tech_stops or self.tech_stops,
            "speed_ms": lift.tech_speed_ms or self.tech_speed_ms,
            "drive_type": (lift.tech_drive_type or self.tech_drive_type).id,
            "door_type": lift.tech_door_type or self.tech_door_type,
            "shaft_width": lift.tech_shaft_width or lift.shaft_width or self.tech_shaft_width or self.site_shaft_width,
            "shaft_depth": lift.tech_shaft_depth or lift.shaft_depth or self.tech_shaft_depth or self.site_shaft_depth,
            "cabin_width": lift.tech_cabin_width or self.tech_cabin_width,
            "cabin_depth": lift.tech_cabin_depth or self.tech_cabin_depth,
            "cabin_height": lift.tech_cabin_height or self.tech_cabin_height,
            "ex_work_date": sale.ex_work_date if sale else False,
        }

    def _teim_ensure_elevator_projects(self, sale=None, require_purchase=True):
        self.ensure_one()
        sale = sale or self._teim_elevator_sale_order()
        if not self.partner_id and sale and sale.partner_id:
            self.partner_id = sale.partner_id
        if not self.partner_id:
            raise UserError(_("Set the customer on this request before creating a project."))
        if not sale or (require_purchase and not self.teim_purchase_order_ids):
            raise UserError(_("Create a sales quotation and a vendor quotation first."))
        self._teim_ensure_site_lifts()
        specs = self._teim_unit_specs(sale)
        contract_value = self._teim_job_contract_value(sale)
        created = self.env["teim.elevator.project"]
        project = self.teim_elevator_project_ids.sorted("id")[:1]
        if not project:
            created = self.env["teim.elevator.project"].create(
                self._teim_prepare_job_project_vals(sale, specs, contract_value)
            )
            project = created
        else:
            vals = {}
            if sale and not project.sale_order_id:
                elevator_line = sale.order_line.filtered(
                    lambda line: line.product_id.is_elevator and not line.display_type
                )[:1]
                vals.update({
                    "sale_order_id": sale.id,
                    "sale_order_line_id": project.sale_order_line_id.id or elevator_line.id,
                    "lead_id": self.id,
                })
            if sale and project.state == "installation":
                vals["contract_value"] = contract_value
            if vals:
                project.write(vals)
        project._teim_ensure_units(specs)
        if sale:
            project.unit_ids.filtered(lambda unit: not unit.sale_order_id).write({
                "sale_order_id": sale.id,
            })
        first_project = project
        if first_project:
            self.teim_purchase_order_ids.filtered(
                lambda order: not order.teim_elevator_project_id
            ).write({"teim_elevator_project_id": first_project.id})
        return created

    def _teim_create_elevator_project(self):
        return self._teim_ensure_elevator_projects()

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
