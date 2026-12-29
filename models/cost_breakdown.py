from odoo import _, api, fields, models
from odoo.exceptions import UserError


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


class CrmLead(models.Model):
    _inherit = "crm.lead"

    cost_breakdown_date = fields.Date(
        string="Date",
        default=fields.Date.context_today,
    )
    eb_building_type = fields.Selection(
        selection=[
            ("residential", "Residential"),
            ("commercial", "Commercial"),
            ("mixed", "Mixed"),
            ("hospital", "Hospital"),
            ("industrial", "Industrial"),
            ("hotel", "Hotel"),
            ("public", "Public"),
            ("others", "Others"),
        ],
        string="Type of Building",
        default="hotel",
    )
    eb_site_location = fields.Many2one(
        comodel_name="res.country.state",
        string="Site Location",
        domain="[('country_id.code', '=', 'ET')]",
        default=lambda self: self._teim_default_site_state(),
        ondelete="restrict",
    )
    eb_unit_line_ids = fields.One2many(
        comodel_name="teim.elevator.breakdown.unit",
        inverse_name="lead_id",
        string="Units",
    )
    eb_unit_count = fields.Integer(
        string="Total N. of Units",
        compute="_compute_eb_unit_totals",
        store=True,
    )
    eb_total_stops = fields.Integer(
        string="Total N. of Stops",
        compute="_compute_eb_unit_totals",
        store=True,
    )
    eb_model = fields.Many2one(
        comodel_name="teim.elevator.model",
        string="Models",
        default=lambda self: self._teim_default_elevator_model(),
        ondelete="restrict",
    )
    eb_capacity = fields.Char(string="Capacity", default="800KG")
    eb_exchange_rate = fields.Float(string="Exchange Rate (Birr/USD)", default=180.0)
    eb_qty_20ft = fields.Integer(string="N. of Containers 20'", default=1)
    eb_cost_20ft_usd = fields.Float(string="Cost of 20' Container USD", default=5500.0)
    eb_transport_20ft_etb = fields.Float(string="Transportation 20' MDP to AA", default=350000.0)
    eb_qty_40ft = fields.Integer(string="N. of Containers 40'", default=2)
    eb_cost_40ft_usd = fields.Float(string="Cost of 40' Container USD", default=8000.0)
    eb_transport_40ft_etb = fields.Float(string="Transportation 40' MDP to AA", default=550000.0)
    eb_qty_40hc = fields.Integer(string="N. of Containers 40HC", default=0)
    eb_cost_40hc_usd = fields.Float(string="Cost of 40HC Container USD", default=8000.0)
    eb_transport_40hc_etb = fields.Float(string="Transportation 40HC MDP to AA", default=550000.0)
    eb_exwork_usd = fields.Float(string="Ex-work Price USD", default=70520.0)
    eb_tana_profit_rate = fields.Float(string="Tana Profit Rate (%)", default=5.0)
    eb_schindler_shipping_usd = fields.Float(string="Schindler Shipping Cost USD", default=1200.0)
    eb_handling_usd = fields.Float(string="Handling Cost USD", default=5500.0)
    eb_basic_profit_rate = fields.Float(string="Profit on Basic Price (%)", default=10.0)
    eb_insurance_markup_rate = fields.Float(string="Insurance Markup (%)", default=10.0)
    eb_insurance_rate = fields.Float(string="Insurance Rate (%)", default=0.3)
    eb_insurance_loading_rate = fields.Float(string="Insurance Loading (%)", default=5.0)
    eb_banking_rate = fields.Float(string="Banking Charge (%)", default=7.0)
    eb_customs_rate = fields.Float(string="Custom Duties (%)", default=8.0)
    eb_surtax_rate = fields.Float(string="Surtax (%)", default=0.0)
    eb_install_rate_per_stop = fields.Float(string="Installation Rate / Stop (ETB)", default=59000.0)
    eb_tranking_etb = fields.Float(string="Tranking (ETB)", default=200000.0)
    eb_dismantling_etb = fields.Float(string="Dismantling (ETB)", default=70.0)
    eb_civil_work_etb = fields.Float(string="Civil Work (ETB)", default=80.0)
    eb_access_control_etb = fields.Float(string="Access Control (ETB)", default=80.0)
    eb_others_rate = fields.Float(string="Others (%)", default=20.0)
    eb_contingency_rate = fields.Float(string="Contingency (%)", default=0.0)
    eb_vat_rate = fields.Float(string="VAT (%)", default=15.0)
    eb_install_schedule_1 = fields.Float(string="Installation Schedule 1 (%)", default=50.0)
    eb_install_schedule_2 = fields.Float(string="Installation Schedule 2 (%)", default=30.0)
    eb_install_schedule_3 = fields.Float(string="Installation Schedule 3 (%)", default=20.0)

    eb_exwork_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_tana_profit_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_tana_profit_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_schindler_shipping_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_basic_fob_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_basic_fob_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_handling_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_basic_profit_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_basic_profit_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_fob_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_fob_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_insurance_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_insurance_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_banking_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_banking_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_sea_freight_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_sea_freight_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_cif_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_cif_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_customs_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_customs_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_surtax_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_surtax_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_inland_transport_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_inland_transport_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_material_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_material_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_install_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_install_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_tranking_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_dismantling_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_civil_work_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_access_control_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_others_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_others_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_install_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_total_install_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_contingency_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_contingency_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_vat_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_vat_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_grand_total_usd = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_grand_total_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)

    eb_pay_material_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_material_vat_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_material_total_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_freight_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_freight_vat_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_freight_total_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_material_site_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_1_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_1_vat_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_2_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_2_vat_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_3_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_3_vat_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_install_total_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)
    eb_pay_grand_total_etb = fields.Float(compute="_compute_elevator_breakdown", store=True)

    spare_part_line_ids = fields.One2many(
        comodel_name="teim.spare.part.breakdown.line",
        inverse_name="lead_id",
        string="Spare Parts",
    )
    sp_building_type = fields.Selection(
        selection=[
            ("commercial", "Commercial"),
            ("residential", "Residential"),
            ("hospital", "Hospital"),
            ("others", "Others"),
        ],
        string="Type of Building",
        default="residential",
    )
    sp_site_location = fields.Many2one(
        comodel_name="res.country.state",
        string="Site Location",
        domain="[('country_id.code', '=', 'ET')]",
        default=lambda self: self._teim_default_site_state(),
        ondelete="restrict",
    )
    sp_country_of_origin = fields.Char(string="Country of Origin", default="Berlin")
    sp_currency_label = fields.Many2one(
        comodel_name="res.currency",
        string="Currency",
        default=lambda self: self._teim_default_spare_currency(),
        ondelete="restrict",
    )
    sp_currency_name = fields.Char(
        related="sp_currency_label.name",
        string="Currency Name",
    )
    sp_exchange_rate = fields.Float(string="Exchange Rate (Birr)", default=250.0)
    sp_include_air_freight_in_duty = fields.Boolean(
        string="Include Air Freight in Duty",
        default=False,
        help="When enabled, air freight is added to the custom duty and surtax bases, matching a filled G50 cell.",
    )
    sp_insurance_rate = fields.Float(string="Insurance Charge (%)", default=0.22)
    sp_banking_rate = fields.Float(string="Banking Charge (%)", default=20.0)
    sp_transit_rate = fields.Float(string="Transit Charge (%)", default=5.0)
    sp_customs_rate = fields.Float(string="Custom Duty (%)", default=30.0)
    sp_surtax_rate = fields.Float(string="Surtax (%)", default=20.0)
    sp_storage_rate = fields.Float(string="Storage (%)", default=10.0)
    sp_local_transport_rate = fields.Float(string="Local Transport (%)", default=0.5)
    sp_admin_contingency_rate = fields.Float(string="Admin and Contingency (%)", default=10.0)
    sp_profit_rate = fields.Float(string="Profit from Dealer Net (%)", default=100.0)
    sp_labour_etb = fields.Float(string="Labour Charge (ETB)", default=10000.0)
    sp_air_freight_usd = fields.Float(string="Air Freight", default=790.0)
    sp_vat_rate = fields.Float(string="VAT (%)", default=15.0)

    sp_material_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_material_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_insurance_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_insurance_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_banking_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_banking_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_transit_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_transit_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_customs_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_customs_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_surtax_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_surtax_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_storage_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_storage_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_local_transport_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_local_transport_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_admin_contingency_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_admin_contingency_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_profit_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_profit_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_labour_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_air_freight_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_total_cost_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_total_cost_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_vat_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_vat_etb = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_grand_total_usd = fields.Float(compute="_compute_spare_breakdown", store=True)
    sp_grand_total_etb = fields.Float(compute="_compute_spare_breakdown", store=True)

    def _teim_cost_settings(self):
        company = self.company_id or self.env.company
        return self.env["teim.settings"].sudo().search([("company_id", "=", company.id)], limit=1)

    @api.model
    def _teim_default_site_state(self):
        return self.env["res.country.state"].search(
            [("country_id.code", "=", "ET"), ("code", "=", "AA")],
            limit=1,
        )

    @api.model
    def _teim_default_elevator_model(self):
        if "teim.elevator.model" not in self.env:
            return False
        self.env.cr.execute("SELECT to_regclass('teim_elevator_model')")
        if not self.env.cr.fetchone()[0]:
            return self.env["teim.elevator.model"]
        Model = self.env["teim.elevator.model"]
        model = Model.search(
            [("name", "=", "3000AP"), ("brand_id.name", "=", "Schindler")],
            limit=1,
        )
        return model or Model.search([("name", "=", "3000AP")], limit=1)

    @api.model
    def _teim_default_spare_currency(self):
        usd = self.env.ref("base.USD", raise_if_not_found=False)
        if usd:
            return usd
        return self.env["res.currency"].search([("name", "=", "USD")], limit=1)

    def _teim_cost_default_values(self):
        settings = self._teim_cost_settings()
        values = {
            "eb_exchange_rate": 180.0,
            "eb_cost_20ft_usd": 5500.0,
            "eb_transport_20ft_etb": 350000.0,
            "eb_cost_40ft_usd": 8000.0,
            "eb_transport_40ft_etb": 550000.0,
            "eb_cost_40hc_usd": 8000.0,
            "eb_transport_40hc_etb": 550000.0,
            "eb_tana_profit_rate": 5.0,
            "eb_basic_profit_rate": 10.0,
            "eb_insurance_markup_rate": 10.0,
            "eb_insurance_rate": 0.3,
            "eb_insurance_loading_rate": 5.0,
            "eb_banking_rate": 7.0,
            "eb_customs_rate": 8.0,
            "eb_surtax_rate": 0.0,
            "eb_install_rate_per_stop": 59000.0,
            "eb_others_rate": 20.0,
            "eb_contingency_rate": 0.0,
            "eb_vat_rate": 15.0,
            "eb_install_schedule_1": 50.0,
            "eb_install_schedule_2": 30.0,
            "eb_install_schedule_3": 20.0,
            "sp_exchange_rate": 250.0,
            "sp_insurance_rate": 0.22,
            "sp_banking_rate": 20.0,
            "sp_transit_rate": 5.0,
            "sp_customs_rate": 30.0,
            "sp_surtax_rate": 20.0,
            "sp_storage_rate": 10.0,
            "sp_local_transport_rate": 0.5,
            "sp_admin_contingency_rate": 10.0,
            "sp_profit_rate": 100.0,
            "sp_labour_etb": 10000.0,
            "sp_air_freight_usd": 790.0,
            "sp_vat_rate": 15.0,
            "cost_breakdown_date": fields.Date.context_today(self),
        }
        site_state = self._teim_default_site_state()
        if site_state:
            values["eb_site_location"] = site_state.id
            values["sp_site_location"] = site_state.id
        elevator_model = self._teim_default_elevator_model()
        if elevator_model:
            values["eb_model"] = elevator_model.id
        spare_currency = self._teim_default_spare_currency()
        if spare_currency:
            values["sp_currency_label"] = spare_currency.id
        if settings:
            mapping = {
                "eb_exchange_rate": "cost_eb_exchange_rate",
                "eb_cost_20ft_usd": "cost_eb_cost_20ft_usd",
                "eb_transport_20ft_etb": "cost_eb_transport_20ft_etb",
                "eb_cost_40ft_usd": "cost_eb_cost_40ft_usd",
                "eb_transport_40ft_etb": "cost_eb_transport_40ft_etb",
                "eb_cost_40hc_usd": "cost_eb_cost_40hc_usd",
                "eb_transport_40hc_etb": "cost_eb_transport_40hc_etb",
                "eb_tana_profit_rate": "cost_eb_tana_profit_rate",
                "eb_basic_profit_rate": "cost_eb_basic_profit_rate",
                "eb_insurance_markup_rate": "cost_eb_insurance_markup_rate",
                "eb_insurance_rate": "cost_eb_insurance_rate",
                "eb_insurance_loading_rate": "cost_eb_insurance_loading_rate",
                "eb_banking_rate": "cost_eb_banking_rate",
                "eb_customs_rate": "cost_eb_customs_rate",
                "eb_surtax_rate": "cost_eb_surtax_rate",
                "eb_install_rate_per_stop": "cost_eb_install_rate_per_stop",
                "eb_others_rate": "cost_eb_others_rate",
                "eb_contingency_rate": "cost_eb_contingency_rate",
                "eb_vat_rate": "cost_eb_vat_rate",
                "eb_install_schedule_1": "cost_eb_install_schedule_1",
                "eb_install_schedule_2": "cost_eb_install_schedule_2",
                "eb_install_schedule_3": "cost_eb_install_schedule_3",
                "sp_exchange_rate": "cost_sp_exchange_rate",
                "sp_insurance_rate": "cost_sp_insurance_rate",
                "sp_banking_rate": "cost_sp_banking_rate",
                "sp_transit_rate": "cost_sp_transit_rate",
                "sp_customs_rate": "cost_sp_customs_rate",
                "sp_surtax_rate": "cost_sp_surtax_rate",
                "sp_storage_rate": "cost_sp_storage_rate",
                "sp_local_transport_rate": "cost_sp_local_transport_rate",
                "sp_admin_contingency_rate": "cost_sp_admin_contingency_rate",
                "sp_profit_rate": "cost_sp_profit_rate",
                "sp_labour_etb": "cost_sp_labour_etb",
                "sp_air_freight_usd": "cost_sp_air_freight_usd",
                "sp_vat_rate": "cost_sp_vat_rate",
            }
            for field_name, setting_name in mapping.items():
                value = settings[setting_name]
                if value not in (False, None):
                    values[field_name] = value
        return values

    @api.depends("eb_unit_line_ids", "eb_unit_line_ids.floors")
    def _compute_eb_unit_totals(self):
        for lead in self:
            lead.eb_unit_count = len(lead.eb_unit_line_ids)
            lead.eb_total_stops = sum(lead.eb_unit_line_ids.mapped("floors"))

    def _teim_default_unit_capacity(self, lift=None):
        self.ensure_one()
        if lift and lift.tech_capacity_kg:
            return "%sKG" % int(lift.tech_capacity_kg)
        if self.tech_capacity_kg:
            return "%sKG" % int(self.tech_capacity_kg)
        return self.eb_capacity or "800KG"

    def _teim_default_unit_commands(self, unit_count=None, floors=None, capacity=None):
        count = unit_count or 3
        floor_count = floors or 12
        unit_capacity = capacity or "800KG"
        return [
            (0, 0, {
                "sequence": (index + 1) * 10,
                "name": "Unit %s" % (index + 1),
                "floors": floor_count,
                "capacity": unit_capacity,
            })
            for index in range(count)
        ]

    def _teim_seed_unit_lines(self):
        Unit = self.env["teim.elevator.breakdown.unit"]
        for lead in self:
            if lead.eb_unit_line_ids:
                missing_capacity = lead.eb_unit_line_ids.filtered(lambda unit: not unit.capacity)
                if missing_capacity:
                    missing_capacity.write({"capacity": lead._teim_default_unit_capacity()})
                continue
            lifts = lead.site_lift_ids.sorted("id")
            count = len(lifts) or lead.site_elevator_count or 3
            floors = lead.tech_floors or 12
            values_list = []
            for index in range(count):
                lift = lifts[index] if index < len(lifts) else self.env["teim.site.lift"]
                values_list.append({
                    "lead_id": lead.id,
                    "sequence": (index + 1) * 10,
                    "name": "Unit %s" % (index + 1),
                    "floors": (len(lift.landing_ids) or lift.tech_floors or floors) if lift else floors,
                    "capacity": lead._teim_default_unit_capacity(lift if lift else None),
                })
            Unit.create(values_list)

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if self.env.context.get("default_is_elevator_crm") or values.get("is_elevator_crm"):
            for field_name, value in self._teim_cost_default_values().items():
                if field_name in fields_list and field_name not in values:
                    values[field_name] = value
            if "eb_unit_line_ids" in fields_list and not values.get("eb_unit_line_ids"):
                values["eb_unit_line_ids"] = self._teim_default_unit_commands(
                    values.get("site_elevator_count") or self.env.context.get("default_site_elevator_count"),
                    values.get("tech_floors") or self.env.context.get("default_tech_floors"),
                    values.get("eb_capacity") or self.env.context.get("default_eb_capacity") or "800KG",
                )
        return values

    def _teim_apply_cost_defaults(self, vals):
        defaults = self._teim_cost_default_values()
        for field_name, value in defaults.items():
            vals.setdefault(field_name, value)
        if not vals.get("eb_unit_line_ids"):
            vals["eb_unit_line_ids"] = self._teim_default_unit_commands(
                vals.get("site_elevator_count"),
                vals.get("tech_floors"),
                vals.get("eb_capacity") or "800KG",
            )
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        context_elevator = self.env.context.get("default_is_elevator_crm")
        for vals in vals_list:
            elevator = vals["is_elevator_crm"] if "is_elevator_crm" in vals else context_elevator
            if elevator:
                self._teim_apply_cost_defaults(vals)
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if vals.get("is_elevator_crm"):
            defaults = self._teim_cost_default_values()
            elevator_leads = self.filtered("is_elevator_crm")
            for lead in elevator_leads:
                missing = {
                    field_name: value
                    for field_name, value in defaults.items()
                    if not lead[field_name]
                }
                if missing:
                    super(CrmLead, lead).write(missing)
            elevator_leads._teim_seed_unit_lines()
        return res

    @api.depends(
        "eb_exchange_rate",
        "eb_unit_line_ids",
        "eb_unit_line_ids.floors",
        "eb_total_stops",
        "eb_qty_20ft",
        "eb_cost_20ft_usd",
        "eb_transport_20ft_etb",
        "eb_qty_40ft",
        "eb_cost_40ft_usd",
        "eb_transport_40ft_etb",
        "eb_qty_40hc",
        "eb_cost_40hc_usd",
        "eb_transport_40hc_etb",
        "eb_exwork_usd",
        "eb_tana_profit_rate",
        "eb_schindler_shipping_usd",
        "eb_handling_usd",
        "eb_basic_profit_rate",
        "eb_insurance_markup_rate",
        "eb_insurance_rate",
        "eb_insurance_loading_rate",
        "eb_banking_rate",
        "eb_customs_rate",
        "eb_surtax_rate",
        "eb_install_rate_per_stop",
        "eb_tranking_etb",
        "eb_dismantling_etb",
        "eb_civil_work_etb",
        "eb_access_control_etb",
        "eb_others_rate",
        "eb_contingency_rate",
        "eb_vat_rate",
        "eb_install_schedule_1",
        "eb_install_schedule_2",
        "eb_install_schedule_3",
    )
    def _compute_elevator_breakdown(self):
        for lead in self:
            rate = lead.eb_exchange_rate or 0.0
            exwork_usd = lead.eb_exwork_usd or 0.0
            tana_profit_usd = exwork_usd * ((lead.eb_tana_profit_rate or 0.0) / 100.0)
            shipping_usd = lead.eb_schindler_shipping_usd or 0.0
            basic_fob_usd = exwork_usd + tana_profit_usd + shipping_usd
            handling_usd = lead.eb_handling_usd or 0.0
            basic_profit_usd = basic_fob_usd * ((lead.eb_basic_profit_rate or 0.0) / 100.0)
            total_fob_usd = basic_fob_usd + handling_usd
            insurance_usd = (
                (basic_fob_usd * (1.0 + (lead.eb_insurance_markup_rate or 0.0) / 100.0))
                * ((lead.eb_insurance_rate or 0.0) / 100.0)
                * (1.0 + (lead.eb_insurance_loading_rate or 0.0) / 100.0)
            )
            banking_usd = total_fob_usd * ((lead.eb_banking_rate or 0.0) / 100.0)
            sea_freight_usd = (
                (lead.eb_qty_20ft or 0) * (lead.eb_cost_20ft_usd or 0.0)
                + (lead.eb_qty_40ft or 0) * (lead.eb_cost_40ft_usd or 0.0)
                + (lead.eb_qty_40hc or 0) * (lead.eb_cost_40hc_usd or 0.0)
            )
            total_cif_usd = total_fob_usd + insurance_usd + banking_usd + sea_freight_usd
            customs_usd = (total_fob_usd + insurance_usd + sea_freight_usd) * ((lead.eb_customs_rate or 0.0) / 100.0)
            surtax_usd = (total_fob_usd + insurance_usd + sea_freight_usd + customs_usd) * ((lead.eb_surtax_rate or 0.0) / 100.0)
            inland_etb = (
                (lead.eb_qty_20ft or 0) * (lead.eb_transport_20ft_etb or 0.0)
                + (lead.eb_qty_40ft or 0) * (lead.eb_transport_40ft_etb or 0.0)
                + (lead.eb_qty_40hc or 0) * (lead.eb_transport_40hc_etb or 0.0)
            )
            inland_usd = _safe_div(inland_etb, rate)
            total_cif_etb = total_cif_usd * rate
            customs_etb = customs_usd * rate
            surtax_etb = surtax_usd * rate
            total_material_etb = total_cif_etb + customs_etb + surtax_etb + inland_etb
            total_material_usd = _safe_div(total_material_etb, rate)
            install_etb = (lead.eb_total_stops or 0) * (lead.eb_install_rate_per_stop or 0.0)
            install_usd = _safe_div(install_etb, rate)
            tranking_etb = lead.eb_tranking_etb or 0.0
            dismantling_etb = lead.eb_dismantling_etb or 0.0
            civil_etb = lead.eb_civil_work_etb or 0.0
            access_etb = lead.eb_access_control_etb or 0.0
            tranking_usd = _safe_div(tranking_etb, rate)
            dismantling_usd = _safe_div(dismantling_etb, rate)
            civil_usd = _safe_div(civil_etb, rate)
            access_usd = _safe_div(access_etb, rate)
            others_usd = (install_usd + tranking_usd) * ((lead.eb_others_rate or 0.0) / 100.0)
            others_etb = others_usd * rate
            # Excel D48 omits dismantling, civil work, and access control from the USD total.
            total_install_usd = basic_profit_usd + install_usd + tranking_usd + others_usd
            total_install_etb = (
                (basic_profit_usd * rate)
                + install_etb
                + tranking_etb
                + dismantling_etb
                + civil_etb
                + access_etb
                + others_etb
            )
            contingency_usd = (total_material_usd + total_install_usd) * ((lead.eb_contingency_rate or 0.0) / 100.0)
            vat_usd = (total_material_usd + total_install_usd + contingency_usd) * ((lead.eb_vat_rate or 0.0) / 100.0)
            grand_usd = total_material_usd + total_install_usd + contingency_usd + vat_usd
            grand_etb = grand_usd * rate

            pay_material = (total_fob_usd + insurance_usd + banking_usd) * rate
            pay_material_vat = pay_material * ((lead.eb_vat_rate or 0.0) / 100.0)
            pay_freight = (sea_freight_usd + customs_usd + surtax_usd) * rate + inland_etb + (contingency_usd * rate)
            pay_freight_vat = pay_freight * ((lead.eb_vat_rate or 0.0) / 100.0)
            install_base = install_etb + tranking_etb + others_etb + (basic_profit_usd * rate)
            pay_install_1 = install_base * ((lead.eb_install_schedule_1 or 0.0) / 100.0)
            pay_install_2 = install_base * ((lead.eb_install_schedule_2 or 0.0) / 100.0)
            pay_install_3 = install_base * ((lead.eb_install_schedule_3 or 0.0) / 100.0)
            pay_install_1_vat = pay_install_1 * ((lead.eb_vat_rate or 0.0) / 100.0)
            pay_install_2_vat = pay_install_2 * ((lead.eb_vat_rate or 0.0) / 100.0)
            pay_install_3_vat = pay_install_3 * ((lead.eb_vat_rate or 0.0) / 100.0)
            pay_install_total = (
                pay_install_1 + pay_install_1_vat
                + pay_install_2 + pay_install_2_vat
                + pay_install_3 + pay_install_3_vat
            )

            lead.eb_exwork_etb = exwork_usd * rate
            lead.eb_tana_profit_usd = tana_profit_usd
            lead.eb_tana_profit_etb = tana_profit_usd * rate
            lead.eb_schindler_shipping_etb = shipping_usd * rate
            lead.eb_basic_fob_usd = basic_fob_usd
            lead.eb_basic_fob_etb = basic_fob_usd * rate
            lead.eb_handling_etb = handling_usd * rate
            lead.eb_basic_profit_usd = basic_profit_usd
            lead.eb_basic_profit_etb = basic_profit_usd * rate
            lead.eb_total_fob_usd = total_fob_usd
            lead.eb_total_fob_etb = total_fob_usd * rate
            lead.eb_insurance_usd = insurance_usd
            lead.eb_insurance_etb = insurance_usd * rate
            lead.eb_banking_usd = banking_usd
            lead.eb_banking_etb = banking_usd * rate
            lead.eb_sea_freight_usd = sea_freight_usd
            lead.eb_sea_freight_etb = sea_freight_usd * rate
            lead.eb_total_cif_usd = total_cif_usd
            lead.eb_total_cif_etb = total_cif_etb
            lead.eb_customs_usd = customs_usd
            lead.eb_customs_etb = customs_etb
            lead.eb_surtax_usd = surtax_usd
            lead.eb_surtax_etb = surtax_etb
            lead.eb_inland_transport_usd = inland_usd
            lead.eb_inland_transport_etb = inland_etb
            lead.eb_total_material_usd = total_material_usd
            lead.eb_total_material_etb = total_material_etb
            lead.eb_install_usd = install_usd
            lead.eb_install_etb = install_etb
            lead.eb_tranking_usd = tranking_usd
            lead.eb_dismantling_usd = dismantling_usd
            lead.eb_civil_work_usd = civil_usd
            lead.eb_access_control_usd = access_usd
            lead.eb_others_usd = others_usd
            lead.eb_others_etb = others_etb
            lead.eb_total_install_usd = total_install_usd
            lead.eb_total_install_etb = total_install_etb
            lead.eb_contingency_usd = contingency_usd
            lead.eb_contingency_etb = contingency_usd * rate
            lead.eb_vat_usd = vat_usd
            lead.eb_vat_etb = vat_usd * rate
            lead.eb_grand_total_usd = grand_usd
            lead.eb_grand_total_etb = grand_etb
            lead.eb_pay_material_etb = pay_material
            lead.eb_pay_material_vat_etb = pay_material_vat
            lead.eb_pay_material_total_etb = pay_material + pay_material_vat
            lead.eb_pay_freight_etb = pay_freight
            lead.eb_pay_freight_vat_etb = pay_freight_vat
            lead.eb_pay_freight_total_etb = pay_freight + pay_freight_vat
            lead.eb_pay_material_site_etb = pay_material + pay_material_vat + pay_freight + pay_freight_vat
            lead.eb_pay_install_1_etb = pay_install_1
            lead.eb_pay_install_1_vat_etb = pay_install_1_vat
            lead.eb_pay_install_2_etb = pay_install_2
            lead.eb_pay_install_2_vat_etb = pay_install_2_vat
            lead.eb_pay_install_3_etb = pay_install_3
            lead.eb_pay_install_3_vat_etb = pay_install_3_vat
            lead.eb_pay_install_total_etb = pay_install_total
            lead.eb_pay_grand_total_etb = pay_material + pay_material_vat + pay_freight + pay_freight_vat + pay_install_total

    @api.depends(
        "spare_part_line_ids.total_schindler_price",
        "sp_exchange_rate",
        "sp_include_air_freight_in_duty",
        "sp_insurance_rate",
        "sp_banking_rate",
        "sp_transit_rate",
        "sp_customs_rate",
        "sp_surtax_rate",
        "sp_storage_rate",
        "sp_local_transport_rate",
        "sp_admin_contingency_rate",
        "sp_profit_rate",
        "sp_labour_etb",
        "sp_air_freight_usd",
        "sp_vat_rate",
    )
    def _compute_spare_breakdown(self):
        for lead in self:
            rate = lead.sp_exchange_rate or 0.0
            material_usd = sum(lead.spare_part_line_ids.mapped("total_schindler_price"))
            insurance_usd = material_usd * ((lead.sp_insurance_rate or 0.0) / 100.0)
            air_freight_usd = lead.sp_air_freight_usd or 0.0
            banking_usd = (material_usd + air_freight_usd) * ((lead.sp_banking_rate or 0.0) / 100.0)
            transit_usd = material_usd * ((lead.sp_transit_rate or 0.0) / 100.0)
            duty_freight = air_freight_usd if lead.sp_include_air_freight_in_duty else 0.0
            customs_usd = (material_usd + insurance_usd + duty_freight) * ((lead.sp_customs_rate or 0.0) / 100.0)
            surtax_usd = (material_usd + insurance_usd + customs_usd + duty_freight) * ((lead.sp_surtax_rate or 0.0) / 100.0)
            storage_usd = material_usd * ((lead.sp_storage_rate or 0.0) / 100.0)
            local_usd = material_usd * ((lead.sp_local_transport_rate or 0.0) / 100.0)
            admin_usd = material_usd * ((lead.sp_admin_contingency_rate or 0.0) / 100.0)
            profit_usd = material_usd * ((lead.sp_profit_rate or 0.0) / 100.0)
            labour_etb = lead.sp_labour_etb or 0.0
            labour_usd = _safe_div(labour_etb, rate)
            total_usd = (
                material_usd + insurance_usd + banking_usd + transit_usd + customs_usd
                + surtax_usd + storage_usd + local_usd + admin_usd + profit_usd
                + labour_usd + air_freight_usd
            )
            total_etb = (
                material_usd * rate + insurance_usd * rate + banking_usd * rate + transit_usd * rate
                + customs_usd * rate + surtax_usd * rate + storage_usd * rate + local_usd * rate
                + admin_usd * rate + profit_usd * rate + labour_etb + air_freight_usd * rate
            )
            vat_usd = total_usd * ((lead.sp_vat_rate or 0.0) / 100.0)
            vat_etb = total_etb * ((lead.sp_vat_rate or 0.0) / 100.0)
            lead.sp_material_usd = material_usd
            lead.sp_material_etb = material_usd * rate
            lead.sp_insurance_usd = insurance_usd
            lead.sp_insurance_etb = insurance_usd * rate
            lead.sp_banking_usd = banking_usd
            lead.sp_banking_etb = banking_usd * rate
            lead.sp_transit_usd = transit_usd
            lead.sp_transit_etb = transit_usd * rate
            lead.sp_customs_usd = customs_usd
            lead.sp_customs_etb = customs_usd * rate
            lead.sp_surtax_usd = surtax_usd
            lead.sp_surtax_etb = surtax_usd * rate
            lead.sp_storage_usd = storage_usd
            lead.sp_storage_etb = storage_usd * rate
            lead.sp_local_transport_usd = local_usd
            lead.sp_local_transport_etb = local_usd * rate
            lead.sp_admin_contingency_usd = admin_usd
            lead.sp_admin_contingency_etb = admin_usd * rate
            lead.sp_profit_usd = profit_usd
            lead.sp_profit_etb = profit_usd * rate
            lead.sp_labour_usd = labour_usd
            lead.sp_air_freight_etb = air_freight_usd * rate
            lead.sp_total_cost_usd = total_usd
            lead.sp_total_cost_etb = total_etb
            lead.sp_vat_usd = vat_usd
            lead.sp_vat_etb = vat_etb
            lead.sp_grand_total_usd = total_usd + vat_usd
            lead.sp_grand_total_etb = total_etb + vat_etb

    def action_apply_spare_parts_to_order_lines(self):
        self.ensure_one()
        orders = self.order_ids.filtered(lambda order: order.state in ("draft", "sent"))
        if not orders:
            raise UserError(_("Create a draft quotation on this opportunity before applying spare-part prices."))
        order = orders.sorted("id")[-1]
        missing = self.spare_part_line_ids.filtered(lambda line: not line.product_id)
        if missing:
            raise UserError(_("Set a product on every spare-part line before applying prices to the quotation."))
        SaleLine = self.env["sale.order.line"]
        for line in self.spare_part_line_ids:
            order_line = order.order_line.filtered(
                lambda item: item.product_id == line.product_id and not item.display_type
            )[:1]
            values = {
                "product_uom_qty": line.quantity or 0.0,
                "price_unit": line.tana_unit_price_roundup or 0.0,
                "name": line.name or line.product_id.display_name,
            }
            if order_line:
                order_line.write(values)
            else:
                SaleLine.create({
                    "order_id": order.id,
                    "product_id": line.product_id.id,
                    **values,
                })
        return {
            "type": "ir.actions.act_window",
            "name": _("Quotation"),
            "res_model": "sale.order",
            "view_mode": "form",
            "res_id": order.id,
        }
