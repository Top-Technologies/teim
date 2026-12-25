from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class TeimSettings(models.Model):
    _name = "teim.settings"
    _description = "TEIM Configuration"
    _rec_name = "company_id"

    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    mechanical_advance_percent = fields.Float(
        string="Mechanical Advance (%)",
        help="Share of the sales order invoiced before mechanical installation.",
    )
    electrical_advance_percent = fields.Float(
        string="Electrical Advance (%)",
        help="Share of the sales order invoiced before electrical installation. The final invoice is the remainder.",
    )
    callback_rate_normal = fields.Float(string="Call Back Normal Day Rate")
    callback_rate_holiday = fields.Float(string="Call Back Holiday Rate")
    callback_rate_weekend = fields.Float(string="Call Back Weekend Rate")
    project_ids = fields.One2many(
        comodel_name="teim.elevator.project",
        compute="_compute_advance_records",
        readonly=False,
        string="Projects",
    )
    unit_ids = fields.One2many(
        comodel_name="teim.elevator.unit",
        compute="_compute_advance_records",
        readonly=False,
        string="Units",
    )
    cost_eb_exchange_rate = fields.Float(string="Elevator Exchange Rate", default=180.0)
    cost_eb_cost_20ft_usd = fields.Float(string="20' Container USD", default=5500.0)
    cost_eb_transport_20ft_etb = fields.Float(string="20' Inland Transport ETB", default=350000.0)
    cost_eb_cost_40ft_usd = fields.Float(string="40' Container USD", default=8000.0)
    cost_eb_transport_40ft_etb = fields.Float(string="40' Inland Transport ETB", default=550000.0)
    cost_eb_cost_40hc_usd = fields.Float(string="40HC Container USD", default=8000.0)
    cost_eb_transport_40hc_etb = fields.Float(string="40HC Inland Transport ETB", default=550000.0)
    cost_eb_tana_profit_rate = fields.Float(string="Tana Profit (%)", default=5.0)
    cost_eb_basic_profit_rate = fields.Float(string="Profit on Basic Price (%)", default=10.0)
    cost_eb_insurance_markup_rate = fields.Float(string="Insurance Markup (%)", default=10.0)
    cost_eb_insurance_rate = fields.Float(string="Insurance Rate (%)", default=0.3)
    cost_eb_insurance_loading_rate = fields.Float(string="Insurance Loading (%)", default=5.0)
    cost_eb_banking_rate = fields.Float(string="Banking Charge (%)", default=7.0)
    cost_eb_customs_rate = fields.Float(string="Custom Duties (%)", default=8.0)
    cost_eb_surtax_rate = fields.Float(string="Elevator Surtax (%)", default=0.0)
    cost_eb_install_rate_per_stop = fields.Float(string="Installation Rate / Stop", default=59000.0)
    cost_eb_others_rate = fields.Float(string="Others (%)", default=20.0)
    cost_eb_contingency_rate = fields.Float(string="Elevator Contingency (%)", default=0.0)
    cost_eb_vat_rate = fields.Float(string="Elevator VAT (%)", default=15.0)
    cost_eb_install_schedule_1 = fields.Float(string="Installation Schedule 1 (%)", default=50.0)
    cost_eb_install_schedule_2 = fields.Float(string="Installation Schedule 2 (%)", default=30.0)
    cost_eb_install_schedule_3 = fields.Float(string="Installation Schedule 3 (%)", default=20.0)
    cost_sp_exchange_rate = fields.Float(string="Spare Parts Exchange Rate", default=250.0)
    cost_sp_insurance_rate = fields.Float(string="Spare Insurance (%)", default=0.22)
    cost_sp_banking_rate = fields.Float(string="Spare Banking (%)", default=20.0)
    cost_sp_transit_rate = fields.Float(string="Transit Charge (%)", default=5.0)
    cost_sp_customs_rate = fields.Float(string="Spare Custom Duty (%)", default=30.0)
    cost_sp_surtax_rate = fields.Float(string="Spare Surtax (%)", default=20.0)
    cost_sp_storage_rate = fields.Float(string="Storage (%)", default=10.0)
    cost_sp_local_transport_rate = fields.Float(string="Local Transport (%)", default=0.5)
    cost_sp_admin_contingency_rate = fields.Float(string="Admin and Contingency (%)", default=10.0)
    cost_sp_profit_rate = fields.Float(string="Profit from Dealer Net (%)", default=100.0)
    cost_sp_labour_etb = fields.Float(string="Default Labour Charge", default=10000.0)
    cost_sp_air_freight_usd = fields.Float(string="Default Air Freight", default=790.0)
    cost_sp_vat_rate = fields.Float(string="Spare VAT (%)", default=15.0)

    _sql_constraints = [
        (
            "company_uniq",
            "unique(company_id)",
            "Advance payment percentages are already configured for this company.",
        ),
    ]

    @api.depends("company_id")
    def _compute_advance_records(self):
        Project = self.env["teim.elevator.project"]
        Unit = self.env["teim.elevator.unit"]
        for settings in self:
            company = settings.company_id
            settings.project_ids = Project.search([("company_id", "=", company.id)]) if company else Project
            settings.unit_ids = Unit.search([("company_id", "=", company.id)]) if company else Unit

    @api.constrains("mechanical_advance_percent", "electrical_advance_percent")
    def _check_advance_percents(self):
        if self.env.context.get("teim_settings_open"):
            return
        for settings in self:
            settings._teim_check_advance_percents()

    def _teim_check_advance_percents(self):
        self.ensure_one()
        self._teim_validate_advance_percents(
            self.mechanical_advance_percent,
            self.electrical_advance_percent,
        )

    @api.model
    def _teim_validate_advance_percents(self, mechanical, electrical):
        if (
            float_compare(mechanical, 0.0, precision_digits=2) <= 0
            or float_compare(electrical, 0.0, precision_digits=2) <= 0
        ):
            raise ValidationError(_("Each advance percentage must be greater than 0."))
        if float_compare(mechanical + electrical, 100.0, precision_digits=2) > 0:
            raise ValidationError(_(
                "The mechanical and electrical advances cannot add up to more than 100%."
            ))

    @api.model
    def _teim_company_advance_percents(self, company=None):
        company = company or self.env.company
        settings = self.sudo().search([("company_id", "=", company.id)], limit=1)
        return (
            settings.mechanical_advance_percent if settings else 0.0,
            settings.electrical_advance_percent if settings else 0.0,
        )

    @api.model
    def action_open(self):
        settings = self.search([("company_id", "=", self.env.company.id)], limit=1)
        if not settings:
            settings = self.with_context(teim_settings_open=True).create({
                "company_id": self.env.company.id,
            })
        view = self.env.context.get("teim_settings_view")
        if view == "cost":
            view_xmlid = "teim.teim_cost_settings_form"
            action_name = _("Cost Breakdown Defaults")
        elif view == "callback":
            view_xmlid = "teim.teim_callback_settings_form"
            action_name = _("Call Back Rates")
        else:
            view_xmlid = "teim.teim_settings_form"
            action_name = _("Advance Payments")
        view_id = self.env.ref(view_xmlid).id
        return {
            "type": "ir.actions.act_window",
            "name": action_name,
            "res_model": "teim.settings",
            "view_mode": "form",
            "views": [(view_id, "form")],
            "view_id": view_id,
            "res_id": settings.id,
            "target": "current",
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company_id = vals.get("company_id") or self.env.company.id
            existing = self.search([("company_id", "=", company_id)], limit=1)
            if existing:
                raise UserError(_("Advance payment percentages are already configured for this company."))
        return super().create(vals_list)
