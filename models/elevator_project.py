import base64

from dateutil.relativedelta import relativedelta

from odoo import SUPERUSER_ID, api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare

# Installation projects created from one elevator project, in display order.
INSTALLATION_PROJECT_GROUPS = (
    ("site", "Site preparation"),
    ("mechanical", "Mechanical Installation"),
    ("electrical", "Electrical Installation"),
    ("inspection", "SIAS"),
)
SITE_TEMPLATE_XMLIDS = (
    "teim.teim_install_task_prep_letter",
    "teim.teim_install_task_site_prep",
    "teim.teim_install_task_material_delivery",
)
INSTALLATION_TEMPLATE_GROUP = {
    "teim.teim_install_task_prep_letter": "site",
    "teim.teim_install_task_site_prep": "site",
    "teim.teim_install_task_material_delivery": "site",
    "teim.teim_install_task_guide_rail": "mechanical",
    "teim.teim_install_task_machine": "mechanical",
    "teim.teim_install_task_door": "mechanical",
    "teim.teim_install_task_cabin": "mechanical",
    "teim.teim_install_task_counterweight": "mechanical",
    "teim.teim_install_task_testing": "mechanical",
    "teim.teim_install_task_handover": "mechanical",
    "teim.teim_install_task_controller": "electrical",
    "teim.teim_install_task_electrical": "electrical",
    "teim.teim_install_task_safety": "electrical",
    "teim.teim_install_task_commissioning": "electrical",
    "teim.teim_install_task_customer_training": "inspection",
    "teim.teim_install_task_audit_report": "inspection",
    "teim.teim_install_task_open_item_list": "inspection",
}
SIAS_TEMPLATE_XMLIDS = (
    "teim.teim_install_task_customer_training",
    "teim.teim_install_task_audit_report",
    "teim.teim_install_task_open_item_list",
)
MECHANICAL_WORK_TEMPLATE_XMLIDS = (
    "teim.teim_install_task_guide_rail",
    "teim.teim_install_task_machine",
    "teim.teim_install_task_door",
    "teim.teim_install_task_cabin",
    "teim.teim_install_task_counterweight",
)
FIRST_COMMISSIONING_XMLID = "teim.teim_install_task_testing"
ELECTRICAL_WORK_TEMPLATE_XMLIDS = (
    "teim.teim_install_task_controller",
    "teim.teim_install_task_electrical",
    "teim.teim_install_task_safety",
)
SECOND_COMMISSIONING_XMLID = "teim.teim_install_task_commissioning"
HANDOVER_TEMPLATE_XMLID = "teim.teim_install_task_handover"

# Sales is alerted one month before warranty expiry.
WARRANTY_ALERT_MONTHS = 1
# After 25 months of warranty or maintenance with no agreement, the project moves on.
NO_AGREEMENT_MONTHS = 25
IN_SERVICE_STATES = ("warranty", "no_agreement")

# Ordered lifecycle states — transitions may only advance one step forward.
STATE_ORDER = [
    "installation",
    "testing",
    "handover",
    "warranty",
    "no_agreement",
]

# Project fields that belong to the selected lift unit.
UNIT_SYNC_FIELDS = (
    "unit_index",
    "unit_ref",
    "site_lift_id",
    "location",
    "serial_no",
    "state",
    "survey_id",
    "technical_design_id",
    "handover_id",
    "maintenance_equipment_id",
    "commission_no",
    "end_of_production_date",
    "warranty_period",
    "cpsi_status",
    "maintenance_interval_months",
    "next_maintenance_date",
    "cpsi_five_year_alert_sent",
    "warranty_alert_date",
)


class TeimElevatorProject(models.Model):
    _name = "teim.elevator.project"
    _description = "Elevator Project"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name desc"

    name = fields.Char(
        string="Project / Job No.",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        index=True,
    )
    unit_ids = fields.One2many(
        comodel_name="teim.elevator.unit",
        inverse_name="project_id",
        string="Lift Units",
        copy=False,
    )
    current_unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        copy=False,
        index=True,
        domain="[('project_id', '=', id)]",
        help="Select a lift unit to view that unit on this project.",
    )
    unit_count = fields.Integer(
        string="Units",
        compute="_compute_unit_count",
        store=True,
    )
    unit_summary = fields.Char(
        string="Lift Units",
        compute="_compute_unit_count",
        store=True,
    )
    unit_index = fields.Integer(
        string="Unit No.",
        default=1,
        required=True,
        copy=False,
        index=True,
        help="Lift unit number in the building, starting at 1.",
    )
    unit_ref = fields.Char(
        string="Lift Unit",
        default="L1",
        required=True,
        copy=False,
        index=True,
        tracking=True,
        help="Unit reference such as L1, L2, or L3.",
    )
    site_lift_id = fields.Many2one(
        comodel_name="teim.site.lift",
        string="Site Lift",
        copy=False,
        ondelete="set null",
        index=True,
    )
    vts_number = fields.Char(
        related="site_lift_id.vts_number",
        string="VTS Number",
        store=True,
        readonly=True,
    )
    reference_number = fields.Char(
        related="site_lift_id.reference_number",
        string="VTS Reference number",
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        string="Currency",
        related="company_id.currency_id",
        store=True,
        readonly=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="First Client with Tana",
        required=True,
        tracking=True,
        index=True,
        help="The first client Tana contracted with for this elevator.",
    )
    owner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Tana Final Contact With",
        tracking=True,
        index=True,
        help="The contact Tana deals with now. Maintenance uses this contact once the project is in warranty.",
    )
    product_imported_by_id = fields.Many2one(
        comodel_name="res.partner",
        string="Product Imported By",
        tracking=True,
        index=True,
        help="Company that imported the elevator.",
    )
    subcontractor_id = fields.Many2one(
        comodel_name="res.partner",
        string="Subcontractor",
        tracking=True,
        index=True,
        help="Installation subcontractor assigned to the project tasks.",
    )
    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Client Request",
        ondelete="set null",
        copy=False,
        index=True,
    )
    sale_order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Sales Order",
        ondelete="set null",
        copy=False,
        tracking=True,
    )
    purchase_order_id = fields.Many2one(
        comodel_name="purchase.order",
        string="Purchase Order",
        compute="_compute_purchase_order_id",
        store=True,
        help="Vendor quotation from the client request.",
    )
    sale_order_line_id = fields.Many2one(
        comodel_name="sale.order.line",
        string="Sales Order Line",
        ondelete="set null",
        copy=False,
    )
    site_name = fields.Char(
        string="Project Name",
        tracking=True,
        help="Building or project name, such as AA Library.",
    )
    location = fields.Char(
        string="Location",
        tracking=True,
        help="Floor, wing, block, or other location within the building/site.",
    )
    serial_no = fields.Char(
        string="Serial Number",
        tracking=True,
        copy=False,
        help="Registered on the Maintenance equipment. Leave empty to use the generated TEIM serial.",
    )
    elevator_type = fields.Many2one(
        comodel_name="teim.elevator.type",
        string="Elevator Type",
        tracking=True,
        ondelete="restrict",
    )
    brand = fields.Many2one(
        comodel_name="teim.brand",
        string="Brand",
        tracking=True,
        ondelete="restrict",
    )
    model = fields.Many2one(
        comodel_name="teim.elevator.model",
        string="Model",
        tracking=True,
        ondelete="restrict",
        domain="[('brand_id', '=', brand)]",
    )
    landing_doors = fields.Integer(string="landing doors", tracking=True)
    capacity_kg = fields.Float(string="Capacity (kg)", tracking=True)
    capacity_persons = fields.Integer(string="Capacity (persons)", tracking=True)
    floors = fields.Integer(string="Number of Floors", tracking=True)
    stops = fields.Integer(string="Number of Stops", tracking=True)
    speed_ms = fields.Float(
        string="Speed (m/s)",
        tracking=True,
        help="Rated speed in metres per second.",
    )
    drive_type = fields.Many2one(
        comodel_name="teim.drive.type",
        string="Drive Type",
        tracking=True,
        ondelete="restrict",
    )
    door_type = fields.Selection(
        selection=[
            ("center_open", "Center Opening"),
            ("side_open", "Side Opening"),
            ("telescopic", "Telescopic"),
            ("other", "Other"),
        ],
        string="Door Type",
        tracking=True,
    )
    shaft_width = fields.Float(string="Shaft Width (mm)")
    shaft_depth = fields.Float(string="Shaft Depth (mm)")
    cabin_width = fields.Float(string="Cabin Width (mm)")
    cabin_depth = fields.Float(string="Cabin Depth (mm)")
    cabin_height = fields.Float(string="Cabin Height (mm)")
    contract_value = fields.Monetary(
        string="Contract Value",
        currency_field="currency_id",
        tracking=True,
    )
    mechanical_advance_percent = fields.Float(
        string="Mechanical Advance (%)",
        tracking=True,
        help="Share of this project invoiced before mechanical installation. Units can override this value.",
    )
    electrical_advance_percent = fields.Float(
        string="Electrical Advance (%)",
        tracking=True,
        help="Share of this project invoiced before electrical installation. Units can override this value.",
    )
    install_start_date = fields.Date(string="Install Start Date", tracking=True)
    install_end_date = fields.Date(string="Install End Date", tracking=True)
    ex_work_date = fields.Date(string="Ex-Work Date", tracking=True)
    preparation_letter_notified = fields.Boolean(
        string="Preparation Letter Notified",
        default=False,
        copy=False,
    )
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Project Manager",
        tracking=True,
        default=lambda self: self.env.user,
    )
    installation_team_ids = fields.Many2many(
        comodel_name="hr.employee",
        relation="teim_elevator_project_hr_employee_rel",
        column1="project_id",
        column2="employee_id",
        string="Installation Team",
    )
    end_of_production_date = fields.Date(
        string="End of Production",
        tracking=True,
        copy=False,
        help="Starts the 24-month warranty clock on the Maintenance equipment record.",
    )
    maintenance_equipment_id = fields.Many2one(
        comodel_name="maintenance.equipment",
        string="Equipment",
        copy=False,
        readonly=True,
        ondelete="set null",
    )
    warranty_period = fields.Integer(
        string="Warranty Period (months)",
        default=12,
        tracking=True,
    )
    # Warranty starts from handover date per blueprint; commissioning is secondary.
    warranty_start_date = fields.Date(
        string="Warranty Start",
        compute="_compute_warranty_dates",
        store=True,
    )
    warranty_end_date = fields.Date(
        string="Warranty End",
        compute="_compute_warranty_dates",
        store=True,
    )
    maintenance_interval_months = fields.Integer(
        string="CPSI Interval (months)",
        default=12,
        tracking=True,
    )
    next_maintenance_date = fields.Date(
        string="Next CPSI Date",
        tracking=True,
        copy=False,
    )
    cpsi_status = fields.Selection(
        selection=[
            ("not_started", "Not Started"),
            ("due", "Due"),
            ("passed", "Passed"),
            ("failed", "Failed"),
            ("valid", "Valid"),
        ],
        string="CPSI Status",
        default="not_started",
        tracking=True,
    )
    cpsi_five_year_date = fields.Date(
        string="CPSI 5 Year Date",
        compute="_compute_cpsi_five_year",
        store=True,
        tracking=True,
    )
    cpsi_five_year_alert_date = fields.Date(
        string="CPSI 5 Year Alert",
        compute="_compute_cpsi_five_year",
        store=True,
        tracking=True,
    )
    cpsi_five_year_alert_sent = fields.Boolean(
        string="CPSI 5 Year Alert Sent",
        copy=False,
    )
    maintenance_report_name = fields.Char(
        string="Name",
        compute="_compute_maintenance_report_name",
        store=True,
    )
    maintenance_start_date = fields.Date(
        string="Maintenance Start",
        tracking=True,
    )
    under_maintenance_by_others = fields.Boolean(
        string="Under Maintenance by Others",
        tracking=True,
    )
    under_installation = fields.Boolean(
        string="Under Installation",
        compute="_compute_under_installation",
        store=True,
    )
    under_warranty = fields.Boolean(
        string="Under Warranty",
        compute="_compute_under_warranty",
        store=True,
    )
    under_contract = fields.Boolean(
        string="under contract",
        compute="_compute_maintenance_agreement_report",
        store=True,
    )
    under_maintenance = fields.Boolean(
        string="under maintenance",
        compute="_compute_maintenance_agreement_report",
        store=True,
    )
    maintenance_agreement_end_date = fields.Date(
        string="maintenance contract end date",
        compute="_compute_maintenance_agreement_report",
        store=True,
    )
    maintenance_agreement_price = fields.Monetary(
        string="Contract Value ETB",
        currency_field="currency_id",
        compute="_compute_maintenance_agreement_report",
        store=True,
    )
    maintenance_contract_start_date = fields.Date(
        string="Maintenance Contract Start Date",
        tracking=True,
    )
    maintenance_contract_end_date = fields.Date(
        string="Maintenance Contract End Date",
        tracking=True,
    )
    territory_id = fields.Many2one(
        comodel_name="teim.territory",
        string="Territory",
        tracking=True,
        index=True,
        help="Monthly maintenance visits are assigned to this territory's technician.",
    )
    team_leader_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Team Leader",
        related="territory_id.team_leader_id",
        store=True,
        readonly=True,
        help="Team leader from the project's territory.",
    )
    technician_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Technician",
        related="territory_id.technician_id",
        store=True,
        readonly=True,
        help="Maintenance technician from the project's territory.",
    )
    next_visit_date = fields.Date(
        string="Next Monthly Visit",
        tracking=True,
        copy=False,
    )
    maintenance_agreement_ids = fields.One2many(
        comodel_name="teim.maintenance.agreement",
        inverse_name="elevator_project_id",
        string="Maintenance Agreements",
    )
    maintenance_covering_agreement_ids = fields.Many2many(
        comodel_name="teim.maintenance.agreement",
        relation="teim_maintenance_agreement_unit_rel",
        column1="project_id",
        column2="agreement_id",
        string="Covering Maintenance Agreements",
    )
    maintenance_agreement_id = fields.Many2one(
        comodel_name="teim.maintenance.agreement",
        string="Maintenance Agreement",
        compute="_compute_maintenance_agreement_id",
    )
    maintenance_agreement_open = fields.Boolean(
        compute="_compute_maintenance_agreement_id",
    )
    warranty_alert_date = fields.Date(
        string="Warranty Alert",
        copy=False,
        readonly=True,
        help="Set when Sales is notified one month before the warranty expires.",
    )
    state = fields.Selection(
        selection=[
            ("installation", "Installation"),
            ("testing", "Testing & Commissioning"),
            ("handover", "Handover"),
            ("warranty", "Warranty / Maintenance"),
            ("no_agreement", "No Agreement"),
        ],
        string="Status",
        default="installation",
        required=True,
        tracking=True,
        copy=False,
        index=True,
    )
    survey_id = fields.Many2one(
        comodel_name="teim.site.survey",
        string="Site Survey",
        copy=False,
    )
    technical_design_id = fields.Many2one(
        comodel_name="teim.technical.design",
        string="Technical Design",
        copy=False,
    )
    site_location_id = fields.Many2one(
        comodel_name="stock.location",
        string="Site Stock Location",
        help="Virtual stock location representing materials on the installation site.",
        copy=False,
        domain="[('usage', '=', 'internal')]",
    )
    project_id = fields.Many2one(
        comodel_name="project.project",
        string="Installation Project",
        copy=False,
        ondelete="set null",
        help="Site preparation project. The other installation projects are linked as well.",
    )
    installation_project_ids = fields.One2many(
        comodel_name="project.project",
        inverse_name="teim_elevator_project_id",
        string="Installation Projects",
    )
    installation_task_ids = fields.Many2many(
        comodel_name="project.task",
        string="Installation Tasks",
        compute="_compute_installation_task_ids",
    )
    bom_line_ids = fields.One2many(
        comodel_name="teim.elevator.bom.line",
        inverse_name="elevator_project_id",
        string="BOM Lines",
    )
    checklist_item_ids = fields.One2many(
        comodel_name="teim.checklist.item",
        inverse_name="elevator_project_id",
        string="Checklist Items",
    )
    commissioning_certificate_ids = fields.One2many(
        comodel_name="teim.commissioning.certificate",
        inverse_name="elevator_project_id",
        string="Commissioning Certificates",
    )
    handover_id = fields.Many2one(
        comodel_name="teim.handover",
        string="Handover",
        copy=False,
    )
    handover_ids = fields.One2many(
        comodel_name="teim.handover",
        inverse_name="elevator_project_id",
        string="Handovers",
    )
    service_request_ids = fields.One2many(
        comodel_name="teim.service.request",
        inverse_name="elevator_project_id",
        string="Service Requests",
    )
    below_5000_service_request_ids = fields.One2many(
        comodel_name="teim.service.request",
        inverse_name="elevator_project_id",
        string="Below 5,000 Service Requests",
        domain=[("is_below_5000", "=", True)],
    )
    monthly_service_task_ids = fields.One2many(
        comodel_name="project.task",
        inverse_name="teim_elevator_project_id",
        string="Monthly Service Tasks",
        domain=[("teim_is_monthly_service", "=", True)],
    )
    cost_line_ids = fields.One2many(
        comodel_name="teim.project.cost",
        inverse_name="elevator_project_id",
        string="Cost Lines",
    )
    total_cost = fields.Monetary(
        string="Total Cost",
        currency_field="currency_id",
        compute="_compute_profitability",
        store=True,
        index=True,
    )
    actual_profit = fields.Monetary(
        string="Actual Profit",
        currency_field="currency_id",
        compute="_compute_profitability",
        store=True,
        index=True,
    )
    advance_paid = fields.Boolean(
        string="Advance Paid",
        compute="_compute_advance_paid",
    )
    second_advance_paid = fields.Boolean(
        string="Electrical Advance Paid",
        compute="_compute_advance_paid",
    )
    final_invoiced = fields.Boolean(
        string="Final Invoice Created",
        compute="_compute_advance_paid",
    )
    mechanical_started = fields.Boolean(
        string="Mechanical Started",
        compute="_compute_phase_started",
    )
    electrical_started = fields.Boolean(
        string="Electrical Started",
        compute="_compute_phase_started",
    )
    invoiced_revenue = fields.Monetary(
        string="Invoiced Revenue",
        currency_field="currency_id",
        compute="_compute_profitability",
        store=True,
    )
    gross_margin = fields.Monetary(
        string="Gross Margin",
        currency_field="currency_id",
        compute="_compute_profitability",
        store=True,
    )
    stock_picking_ids = fields.One2many(
        comodel_name="stock.picking",
        inverse_name="teim_elevator_project_id",
        string="Stock Transfers",
    )
    picking_count = fields.Integer(compute="_compute_counts")
    installation_progress = fields.Float(
        string="Installation %",
        compute="_compute_installation_progress",
        store=True,
    )
    commission_no = fields.Char(
        string="Commission No",
        tracking=True,
        copy=False,
    )
    is_delayed = fields.Boolean(
        string="Delayed",
        compute="_compute_is_delayed",
        store=True,
    )
    analytic_account_id = fields.Many2one(
        comodel_name="account.analytic.account",
        string="Analytic Account",
        copy=False,
    )
    purchase_order_ids = fields.One2many(
        comodel_name="purchase.order",
        inverse_name="teim_elevator_project_id",
        string="Purchase Orders",
    )
    purchase_order_count = fields.Integer(compute="_compute_counts")
    invoice_ids = fields.One2many(
        comodel_name="account.move",
        inverse_name="teim_elevator_project_id",
        string="Invoices",
    )
    invoice_count = fields.Integer(compute="_compute_counts")
    task_count = fields.Integer(compute="_compute_counts")
    service_request_count = fields.Integer(compute="_compute_counts")

    _sql_constraints = [
        (
            "name_company_uniq",
            "unique(name, company_id)",
            "Project number must be unique per company.",
        ),
    ]

    @api.depends("unit_ids", "unit_ids.unit_ref")
    def _compute_unit_count(self):
        for project in self:
            project.unit_count = len(project.unit_ids)
            project.unit_summary = ", ".join(project.unit_ids.mapped("unit_ref"))

    @api.depends("name", "unit_summary", "unit_ref")
    def _compute_display_name(self):
        for project in self:
            label = project.unit_summary or project.unit_ref
            if label:
                project.display_name = "%s / %s" % (project.name, label)
            else:
                project.display_name = project.name

    def _teim_unit_sync_vals(self):
        self.ensure_one()
        vals = {}
        for field_name in UNIT_SYNC_FIELDS:
            value = self[field_name]
            field = self._fields[field_name]
            vals[field_name] = value.id if field.type == "many2one" else value
        return vals

    def _teim_store_current_unit(self):
        for project in self:
            unit = project.current_unit_id
            if unit:
                unit.write(project._teim_unit_sync_vals())

    def _teim_load_current_unit(self):
        for project in self:
            unit = project.current_unit_id
            if not unit:
                continue
            vals = {}
            for field_name in UNIT_SYNC_FIELDS:
                value = unit[field_name]
                field = unit._fields[field_name]
                vals[field_name] = value.id if field.type == "many2one" else value
            super(TeimElevatorProject, project.with_context(
                teim_skip_unit_sync=True,
                teim_skip_state_guard=True,
                teim_skip_equipment_sync=True,
            )).write(vals)

    def _teim_default_unit_specs(self):
        self.ensure_one()
        if self.lead_id:
            return self.lead_id._teim_unit_specs(self.sale_order_id)
        return [{
            "unit_index": self.unit_index or 1,
            "unit_ref": self.unit_ref or "L1",
            "site_lift_id": self.site_lift_id.id,
            "floors": self.floors,
        }]

    def _teim_ensure_units(self, specs=None):
        Unit = self.env["teim.elevator.unit"]
        for project in self:
            specs_for_project = specs or project._teim_default_unit_specs()
            existing = {unit.unit_index: unit for unit in project.unit_ids}
            created = Unit
            for spec in specs_for_project:
                unit = existing.get(spec["unit_index"])
                vals = {
                    "unit_ref": spec["unit_ref"],
                    "site_lift_id": spec.get("site_lift_id") or False,
                    "location": spec["unit_ref"],
                    "sale_order_id": project.sale_order_id.id,
                    "mechanical_advance_percent": project.mechanical_advance_percent,
                    "electrical_advance_percent": project.electrical_advance_percent,
                }
                if unit:
                    unit.write({
                        "unit_ref": spec["unit_ref"],
                        "site_lift_id": spec.get("site_lift_id") or unit.site_lift_id.id,
                    })
                    continue
                vals.update({
                    "project_id": project.id,
                    "unit_index": spec["unit_index"],
                    "state": "installation",
                    "warranty_period": project.warranty_period or 12,
                    "maintenance_interval_months": project.maintenance_interval_months or 12,
                })
                created |= Unit.create(vals)
            if not project.current_unit_id and project.unit_ids:
                first = project.unit_ids.sorted("unit_index")[:1]
                super(TeimElevatorProject, project.with_context(teim_skip_unit_sync=True)).write({
                    "current_unit_id": first.id,
                })
                project._teim_load_current_unit()
            elif project.current_unit_id:
                project._teim_store_current_unit()
            if created and project.installation_project_ids:
                project._teim_ensure_unit_installation_tasks(created)
                project._generate_checklist_items()
        return self.mapped("unit_ids")

    @api.onchange("current_unit_id")
    def _onchange_current_unit_id(self):
        unit = self.current_unit_id
        if not unit:
            return
        for field_name in UNIT_SYNC_FIELDS:
            self[field_name] = unit[field_name]

    @api.onchange("brand")
    def _onchange_brand(self):
        if self.model.brand_id and self.model.brand_id != self.brand:
            self.model = False

    @api.onchange("model")
    def _onchange_model(self):
        if self.model.brand_id and self.brand != self.model.brand_id:
            self.brand = self.model.brand_id

    @api.constrains("brand", "model")
    def _check_brand_model(self):
        for project in self:
            if project.model.brand_id and project.brand and project.model.brand_id != project.brand:
                raise ValidationError(_("The model does not belong to the selected brand."))

    @api.constrains("mechanical_advance_percent", "electrical_advance_percent")
    def _check_advance_percents(self):
        Settings = self.env["teim.settings"]
        for project in self:
            if (
                float_compare(project.mechanical_advance_percent, 0.0, precision_digits=2) <= 0
                and float_compare(project.electrical_advance_percent, 0.0, precision_digits=2) <= 0
            ):
                continue
            Settings._teim_validate_advance_percents(
                project.mechanical_advance_percent,
                project.electrical_advance_percent,
            )

    def init(self):
        super().init()
        self.env.cr.execute(
            """
            UPDATE teim_elevator_project
               SET state = 'installation'
             WHERE state IN (
                'quotation', 'confirmed',
                'site_survey', 'technical_design', 'design_approved',
                'procurement', 'delivery', 'installation_planning'
             )
            """
        )

    @api.model_create_multi
    def create(self, vals_list):
        Settings = self.env["teim.settings"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "teim.elevator.project"
                ) or "New"
            if not vals.get("unit_index"):
                vals["unit_index"] = 1
            if not vals.get("unit_ref"):
                vals["unit_ref"] = "L%s" % vals["unit_index"]
            company = self.env["res.company"].browse(vals.get("company_id")) or self.env.company
            mechanical, electrical = Settings._teim_company_advance_percents(company)
            if "mechanical_advance_percent" not in vals:
                vals["mechanical_advance_percent"] = mechanical
            if "electrical_advance_percent" not in vals:
                vals["electrical_advance_percent"] = electrical
        projects = super().create(vals_list)
        for project in projects:
            if not project.analytic_account_id:
                project.analytic_account_id = project._create_analytic_account()
        projects._teim_ensure_units()
        projects._teim_schedule_next_visit()
        projects.filtered(
            lambda project: project.state == "installation"
        )._teim_ensure_installation_project()
        projects._teim_sync_building_maintenance_agreements()
        return projects

    def _create_analytic_account(self):
        self.ensure_one()
        Analytic = self.env["account.analytic.account"]
        vals = {
            "name": "%s - %s" % (
                self.name,
                self.partner_id.name,
            ),
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
        }
        if "plan_id" in Analytic._fields:
            plan = self.env["account.analytic.plan"].search([], limit=1)
            if not plan:
                plan = self.env["account.analytic.plan"].create({"name": "TEIM"})
            vals["plan_id"] = plan.id
        return Analytic.create(vals).id

    def write(self, vals):
        switching_unit = (
            "current_unit_id" in vals
            and not self.env.context.get("teim_skip_unit_sync")
        )
        if switching_unit:
            self._teim_store_current_unit()
        if (
            "state" in vals
            and not switching_unit
            and not self.env.context.get("teim_skip_state_guard")
        ):
            new_state = vals["state"]
            for project in self:
                if project.state == new_state:
                    continue
                if not project._is_valid_state_transition(project.state, new_state):
                    raise UserError(
                        _("Cannot move project %(name)s from '%(from)s' to '%(to)s'. "
                          "Stages must be completed in order.")
                        % {
                            "name": project.name,
                            "from": dict(project._fields["state"].selection).get(project.state),
                            "to": dict(project._fields["state"].selection).get(new_state),
                        }
                    )
                project._teim_validate_stage_gate(new_state)
        previous_advances = {}
        if {"mechanical_advance_percent", "electrical_advance_percent"} & set(vals):
            previous_advances = {
                project.id: (
                    project.mechanical_advance_percent,
                    project.electrical_advance_percent,
                )
                for project in self
            }
        result = super().write(vals)
        if previous_advances:
            self._teim_sync_unit_advance_percents(previous_advances)
        if (
            not self.env.context.get("teim_skip_equipment_sync")
            and {"state", "end_of_production_date", "partner_id", "owner_id", "site_name", "location", "model", "serial_no"} & set(vals)
        ):
            for project in self:
                if project.state in IN_SERVICE_STATES or project.maintenance_equipment_id:
                    project._teim_ensure_maintenance_equipment()
        if not self.env.context.get("teim_skip_visit_schedule") and any(
            key in vals
            for key in (
                "territory_id",
                "state",
                "under_maintenance_by_others",
                "maintenance_start_date",
                "maintenance_contract_start_date",
                "maintenance_contract_end_date",
                "next_visit_date",
            )
        ):
            self._teim_schedule_next_visit()
        if "state" in vals:
            self.filtered(
                lambda project: project.state == "installation"
            )._teim_ensure_installation_project()
        if "lead_id" in vals:
            self._teim_sync_building_maintenance_agreements()
        if "subcontractor_id" in vals:
            for project in self:
                project._teim_assign_subcontractor_to_tasks()
        if "ex_work_date" in vals:
            cleared = self.filtered(lambda project: not project.ex_work_date and project.preparation_letter_notified)
            if cleared:
                super(type(self), cleared).write({"preparation_letter_notified": False})
            self._cron_notify_preparation_letter()
        if switching_unit:
            self._teim_load_current_unit()
        elif (
            not self.env.context.get("teim_skip_unit_sync")
            and set(UNIT_SYNC_FIELDS) & set(vals)
        ):
            self._teim_store_current_unit()
        return result

    def _teim_require_survey_approved(self):
        self.ensure_one()
        if not self.survey_id or self.survey_id.state != "pm_approved":
            raise UserError(
                _("Site survey must be PM-approved before proceeding.")
            )

    def _teim_require_commissioning_approved(self, unit=None):
        self.ensure_one()
        unit = unit or self.current_unit_id
        approved = self.commissioning_certificate_ids.filtered(
            lambda c: c.state == "approved"
            and (
                not unit
                or not c.unit_id
                or c.unit_id == unit
            )
        )
        if not approved:
            raise UserError(
                _("An approved commissioning certificate is required for this lift unit.")
            )

    def _teim_require_final_paid(self):
        self.ensure_one()
        if not self._teim_final_is_paid():
            raise UserError(_(
                "Handover cannot proceed until the final invoice is posted and paid."
            ))

    def _teim_require_handover(self):
        self.ensure_one()
        self._teim_require_commissioning_approved()
        self._teim_require_final_paid()

    def _teim_installation_start_block_message(self):
        self.ensure_one()
        return False

    def _teim_validate_stage_gate(self, target_state):
        self.ensure_one()
        gates = {
            "handover": self._teim_require_handover,
        }
        if target_state in gates:
            gates[target_state]()

    @api.model
    def _is_valid_state_transition(self, from_state, to_state):
        if from_state not in STATE_ORDER or to_state not in STATE_ORDER:
            return False
        from_idx = STATE_ORDER.index(from_state)
        to_idx = STATE_ORDER.index(to_state)
        return to_idx == from_idx or to_idx == from_idx + 1

    def action_advance_state(self):
        if not self.env.user.has_group("teim.teim_group_pm"):
            raise UserError(_("Only project managers can advance project stages."))
        for project in self:
            idx = STATE_ORDER.index(project.state)
            if idx >= len(STATE_ORDER) - 1:
                raise UserError(_("Project is already at the final stage."))
            next_state = STATE_ORDER[idx + 1]
            project._teim_validate_stage_gate(next_state)
            project.with_context(teim_skip_state_guard=True).write({
                "state": next_state,
            })

    @api.depends(
        "commissioning_certificate_ids.state",
        "commissioning_certificate_ids.test_date",
        "warranty_period",
        "handover_id.handover_date",
        "handover_id.state",
        "current_unit_id",
        "current_unit_id.warranty_start_date",
        "current_unit_id.warranty_end_date",
        "unit_ids.warranty_start_date",
        "unit_ids.warranty_end_date",
    )
    def _compute_warranty_dates(self):
        for project in self:
            unit = project.current_unit_id or project.unit_ids[:1]
            start = False
            end = False
            if unit and unit.warranty_start_date:
                start = unit.warranty_start_date
                end = unit.warranty_end_date
            elif project.handover_id and project.handover_id.state == "confirmed":
                start = project.handover_id.handover_date
            project.warranty_start_date = start
            if end:
                project.warranty_end_date = end
            elif start and project.warranty_period:
                project.warranty_end_date = start + relativedelta(
                    months=project.warranty_period
                )
            else:
                project.warranty_end_date = False

    @api.depends(
        "current_unit_id.cpsi_five_year_date",
        "current_unit_id.cpsi_five_year_alert_date",
        "unit_ids.cpsi_five_year_date",
        "unit_ids.cpsi_five_year_alert_date",
    )
    def _compute_cpsi_five_year(self):
        for project in self:
            unit = project.current_unit_id or project.unit_ids[:1]
            project.cpsi_five_year_date = unit.cpsi_five_year_date if unit else False
            project.cpsi_five_year_alert_date = unit.cpsi_five_year_alert_date if unit else False

    @api.depends("site_name", "partner_id.name", "name")
    def _compute_maintenance_report_name(self):
        for project in self:
            site = (project.site_name or project.name or "").strip()
            partner = (project.partner_id.name or "").strip()
            if site and partner:
                project.maintenance_report_name = f"{site} ({partner})"
            else:
                project.maintenance_report_name = site or partner or project.name

    @api.depends("state")
    def _compute_under_installation(self):
        for project in self:
            project.under_installation = project.state == "installation"

    @api.depends("warranty_start_date", "warranty_end_date")
    def _compute_under_warranty(self):
        today = fields.Date.context_today(self)
        for project in self:
            start = project.warranty_start_date
            end = project.warranty_end_date
            project.under_warranty = bool(start and end and start <= today <= end)

    def _teim_related_maintenance_agreements(self):
        self.ensure_one()
        return (self.maintenance_agreement_ids | self.maintenance_covering_agreement_ids).sorted(
            key=lambda item: item.id,
            reverse=True,
        )

    def _teim_sync_building_maintenance_agreements(self):
        leads = self.mapped("lead_id")
        projects = self | leads.mapped("teim_elevator_project_ids")
        if not projects:
            return
        agreements = self.env["teim.maintenance.agreement"].search([
            ("state", "in", ("received", "suspended", "active")),
            "|",
            ("elevator_project_id", "in", projects.ids),
            ("unit_project_ids", "in", projects.ids),
        ])
        agreements._teim_sync_unit_projects()

    @api.depends(
        "maintenance_agreement_ids.state",
        "maintenance_agreement_ids.end_date",
        "maintenance_agreement_ids.fee",
        "maintenance_covering_agreement_ids.state",
        "maintenance_covering_agreement_ids.end_date",
        "maintenance_covering_agreement_ids.fee",
    )
    def _compute_maintenance_agreement_report(self):
        for project in self:
            agreement = project._teim_related_maintenance_agreements()[:1]
            project.under_contract = bool(agreement)
            project.under_maintenance = agreement.state == "active" if agreement else False
            project.maintenance_agreement_end_date = agreement.end_date if agreement else False
            project.maintenance_agreement_price = agreement.fee if agreement else 0.0

    def _teim_sync_project_cpsi_from_units(self):
        for project in self:
            unit = project.current_unit_id or project.unit_ids[:1]
            if not unit:
                continue
            vals = {}
            if project.next_maintenance_date != unit.next_maintenance_date:
                vals["next_maintenance_date"] = unit.next_maintenance_date
            if project.cpsi_status != unit.cpsi_status:
                vals["cpsi_status"] = unit.cpsi_status
            if vals:
                super(TeimElevatorProject, project.with_context(
                    teim_skip_unit_sync=True,
                    teim_skip_state_guard=True,
                    teim_skip_equipment_sync=True,
                )).write(vals)

    def _teim_schedule_next_maintenance(self):
        for project in self:
            project.unit_ids._teim_schedule_next_cpsi()
            project._teim_sync_project_cpsi_from_units()

    def _teim_roll_maintenance_date(self):
        for project in self:
            unit = project.current_unit_id or project.unit_ids[:1]
            if unit:
                unit._teim_roll_cpsi_date()
            project._teim_sync_project_cpsi_from_units()

    @api.model
    def _cron_create_due_maintenance(self):
        today = fields.Date.context_today(self)
        all_projects = self.search([])
        self.env.add_to_compute(self._fields["under_warranty"], all_projects)
        all_projects.mapped("under_warranty")
        units = self.env["teim.elevator.unit"].search([
            ("state", "in", IN_SERVICE_STATES),
            ("project_id.state", "in", IN_SERVICE_STATES),
        ])
        units._teim_schedule_next_cpsi()
        units._teim_mark_cpsi_due()
        due = units.filtered(
            lambda unit: unit.next_maintenance_date and unit.next_maintenance_date <= today
        )
        Request = self.env["teim.service.request"]
        for unit in due:
            open_inspection = Request.search([
                ("elevator_project_id", "=", unit.project_id.id),
                ("unit_id", "=", unit.id),
                ("request_type", "=", "inspection"),
                ("state", "!=", "customer_approved"),
            ], limit=1)
            if open_inspection:
                continue
            request = Request.create({
                "elevator_project_id": unit.project_id.id,
                "unit_id": unit.id,
                "request_type": "inspection",
                "description": _("SIAS / CPSI Inspection for %s") % (unit.unit_ref or unit.display_name),
                "assigned_user_id": unit.project_id.user_id.id,
            })
            request._create_inspection_work_order()
        due.mapped("project_id")._teim_sync_project_cpsi_from_units()

    @api.model
    def _cron_month23_warranty_alert(self):
        """Notify Sales and prepare a maintenance quotation one month before warranty expiry."""
        today = fields.Date.context_today(self)
        horizon = today + relativedelta(months=WARRANTY_ALERT_MONTHS)
        units = self.env["teim.elevator.unit"].search([
            ("state", "in", IN_SERVICE_STATES),
            ("project_id.under_maintenance_by_others", "=", False),
            ("warranty_alert_date", "=", False),
            ("warranty_end_date", "!=", False),
            ("warranty_end_date", ">=", today),
            ("warranty_end_date", "<=", horizon),
        ])
        for unit in units:
            project = unit.project_id
            expiry = unit.warranty_end_date
            if (
                project.maintenance_contract_end_date
                and project.maintenance_contract_end_date >= expiry
            ):
                continue
            if project.maintenance_agreement_id.state == "active":
                continue
            project._teim_send_month23_alert(expiry, unit=unit)

    @api.model
    def _cron_cpsi_five_year_alert(self):
        """Alert when a unit 5-year CPSI inspection is one month away."""
        today = fields.Date.context_today(self)
        units = self.env["teim.elevator.unit"].search([
            ("cpsi_five_year_alert_sent", "=", False),
            ("cpsi_five_year_alert_date", "!=", False),
            ("cpsi_five_year_alert_date", "<=", today),
            ("cpsi_five_year_date", ">=", today),
        ])
        for unit in units:
            project = unit.project_id
            project.message_post(
                body=_(
                    "The 5-year CPSI inspection for %(unit)s on %(project)s is due on %(date)s."
                ) % {
                    "unit": unit.unit_ref or unit.display_name,
                    "project": project.site_name or project.name,
                    "date": fields.Date.to_string(unit.cpsi_five_year_date),
                },
                subtype_xmlid="mail.mt_note",
            )
            project.activity_schedule(
                "mail.mail_activity_data_todo",
                summary=_("CPSI 5-year inspection alert"),
                note=_(
                    "Schedule the 5-year CPSI inspection for %(unit)s due on %(date)s."
                ) % {
                    "unit": unit.unit_ref or unit.display_name,
                    "date": fields.Date.to_string(unit.cpsi_five_year_date),
                },
                user_id=project.user_id.id or self.env.user.id,
            )
            unit.cpsi_five_year_alert_sent = True
            if project.current_unit_id == unit:
                project.cpsi_five_year_alert_sent = True

    @api.model
    def _cron_move_no_agreement(self):
        """Move projects past 25 months of warranty or maintenance with no agreement."""
        today = fields.Date.context_today(self)
        projects = self.search([("state", "=", "warranty")])
        for project in projects:
            starts = [date for date in project.unit_ids.mapped("warranty_start_date") if date]
            start = project.warranty_start_date or (min(starts) if starts else False)
            if not start:
                continue
            if start + relativedelta(months=NO_AGREEMENT_MONTHS) > today:
                continue
            if project.maintenance_agreement_id.state == "active":
                continue
            project.with_context(teim_skip_state_guard=True).write({"state": "no_agreement"})
            project.unit_ids.filtered(lambda unit: unit.state == "warranty").write({
                "state": "no_agreement",
            })
            project.message_post(
                body=_("This elevator has passed 25 months of warranty or maintenance with no agreement."),
                subtype_xmlid="mail.mt_note",
            )

    def _teim_send_month23_alert(self, expiry, unit=None):
        self.ensure_one()
        salesperson = self._teim_warranty_salesperson()
        lead = self._teim_ensure_warranty_lead(salesperson)
        agreement = self.maintenance_agreement_id
        if not agreement:
            agreement = self.env["teim.maintenance.agreement"].create({
                "elevator_project_id": self.id,
            })
        unit = unit or self.current_unit_id or self.unit_ids[:1]
        if not agreement.sale_order_id:
            agreement._teim_create_sale_order(start=expiry)
        order = agreement.sale_order_id
        order_vals = {}
        if lead and not order.opportunity_id:
            order_vals["opportunity_id"] = lead.id
        if salesperson and order.user_id != salesperson:
            order_vals["user_id"] = salesperson.id
        if order_vals:
            order.with_context(teim_skip_subscription_gate=True).write(order_vals)
        note = _(
            "Warranty on %(project)s%(unit)s expires on %(date)s. "
            "VTS Reference number: %(reference)s. Commission No: %(commission)s. "
            "Maintenance agreement %(agreement)s and quotation %(quotation)s are ready. "
            "Set the monthly fee per unit and send the quotation."
        ) % {
            "project": self.site_name or self.name,
            "unit": (" / %s" % unit.unit_ref) if unit else "",
            "date": fields.Date.to_string(expiry),
            "reference": (unit.reference_number if unit else self.reference_number) or "",
            "commission": (unit.commission_no if unit else self.commission_no) or "",
            "agreement": agreement.name,
            "quotation": order.name,
        }
        self._teim_tag_month23_alert(lead)
        activity_user = salesperson or lead.user_id
        if activity_user:
            lead.activity_schedule(
                "mail.mail_activity_data_todo",
                date_deadline=expiry,
                summary=_("Warranty Alert"),
                note=note,
                user_id=activity_user.id,
            )
        today = fields.Date.context_today(self)
        self.warranty_alert_date = today
        if unit:
            unit.warranty_alert_date = today
        self.message_post(
            body=note,
            subtype_xmlid="mail.mt_note",
        )

    def _teim_internal_user(self, user):
        public = self.env.ref("base.public_user", raise_if_not_found=False)
        blocked = {SUPERUSER_ID}
        if public:
            blocked.add(public.id)
        return bool(
            user and user.active and not user.share and user.id not in blocked
        )

    def _teim_sales_team_leader(self):
        """Sales Team Leader for this company, when one is assigned."""
        self.ensure_one()
        group = self.env.ref("teim.teim_group_sales_tl", raise_if_not_found=False)
        if not group:
            return self.env["res.users"]
        return group.user_ids.filtered(
            lambda user: self._teim_internal_user(user)
            and self.company_id in user.company_ids
        )[:1]

    def _teim_warranty_salesperson(self):
        """Sales Team Leader, otherwise the salesperson already on the job."""
        self.ensure_one()
        leader = self._teim_sales_team_leader()
        if leader:
            return leader
        if self._teim_internal_user(self.lead_id.user_id):
            return self.lead_id.user_id
        if self._teim_internal_user(self.sale_order_id.user_id):
            return self.sale_order_id.user_id
        group = self.env.ref("teim.teim_group_sales", raise_if_not_found=False)
        if not group:
            return self.env["res.users"]
        return group.user_ids.filtered(
            lambda user: self._teim_internal_user(user)
            and self.company_id in user.company_ids
        )[:1]

    def _teim_ensure_warranty_lead(self, salesperson):
        self.ensure_one()
        if self.lead_id:
            if salesperson and not self.lead_id.user_id:
                self.lead_id.user_id = salesperson
            return self.lead_id
        lead = self.env["crm.lead"].create({
            "name": _("Maintenance agreement — %s") % (self.site_name or self.name),
            "type": "opportunity",
            "partner_id": self.partner_id.id,
            "user_id": salesperson.id if salesperson else False,
            "company_id": self.company_id.id,
        })
        self.lead_id = lead
        return lead

    def _teim_tag_month23_alert(self, lead):
        self.ensure_one()
        tag = self.env.ref("teim.crm_tag_month23_alert", raise_if_not_found=False)
        if tag and tag not in lead.tag_ids:
            lead.tag_ids = [(4, tag.id)]

    @api.depends(
        "maintenance_agreement_ids.state",
        "maintenance_covering_agreement_ids.state",
    )
    def _compute_maintenance_agreement_id(self):
        open_states = ("received", "suspended", "active")
        for project in self:
            agreement = project._teim_related_maintenance_agreements().filtered(
                lambda item: item.state in open_states
            )[:1]
            project.maintenance_agreement_id = agreement
            project.maintenance_agreement_open = bool(agreement)

    def _teim_subscription_maintenance_blocked(self):
        self.ensure_one()
        agreements = self._teim_related_maintenance_agreements().filtered(
            lambda item: item.state in ("received", "suspended", "active")
        )
        if not agreements:
            return False
        return not any(item.state == "active" for item in agreements)

    def _teim_on_maintenance(self, today=None):
        self.ensure_one()
        today = today or fields.Date.context_today(self)
        if self.under_maintenance_by_others or self._teim_subscription_maintenance_blocked():
            return False
        start = self.maintenance_contract_start_date
        end = self.maintenance_contract_end_date
        if start and end and start <= today <= end:
            return True
        return self.state in IN_SERVICE_STATES

    def _teim_visit_is_due(self, today=None):
        self.ensure_one()
        today = today or fields.Date.context_today(self)
        return bool(
            self.territory_id
            and self.next_visit_date
            and self.next_visit_date <= today
            and self._teim_on_maintenance(today)
        )

    def _teim_schedule_next_visit(self):
        today = fields.Date.context_today(self)
        for project in self:
            if project.next_visit_date or not project.territory_id or project.under_maintenance_by_others:
                continue
            start = project.maintenance_contract_start_date
            if project._teim_on_maintenance(today):
                anchor = today
            elif start and start > today:
                anchor = start
            else:
                continue
            project.with_context(teim_skip_visit_schedule=True).next_visit_date = anchor
        self._teim_create_due_visits()

    def _teim_roll_visit_date(self):
        today = fields.Date.context_today(self)
        for project in self:
            date = project.next_visit_date or today
            while date <= today:
                date = date + relativedelta(months=1)
            project.with_context(teim_skip_visit_schedule=True).next_visit_date = date

    def _teim_monthly_service_term_dates(self):
        self.ensure_one()
        agreement = self.maintenance_agreement_id
        if agreement and agreement.state == "active" and agreement.duration_months:
            start = agreement.start_date or self.maintenance_contract_start_date
            if not start:
                return []
            return [start + relativedelta(months=index) for index in range(agreement.duration_months)]
        return []

    def _teim_monthly_service_project(self):
        self.ensure_one()
        Project = self.env["project.project"]
        project = Project.search([
            ("is_fsm", "=", True),
            ("teim_installation_group", "=", False),
            ("teim_elevator_project_id", "=", False),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if project:
            return project
        return Project.create({
            "name": _("Monthly Service"),
            "is_fsm": True,
            "company_id": self.company_id.id,
        })

    def _teim_create_monthly_service_task(self, visit_date):
        self.ensure_one()
        Task = self.env["project.task"]
        existing = Task.search([
            ("teim_elevator_project_id", "=", self.id),
            ("teim_is_monthly_service", "=", True),
            ("teim_monthly_service_date", "=", visit_date),
        ], limit=1)
        if existing:
            return existing
        territory = self.territory_id
        technician = territory.technician_id if territory else self.env["hr.employee"]
        user = technician.user_id
        fsm_project = self._teim_monthly_service_project()
        task_vals = {
            "name": _("Monthly Service: %(project)s (%(date)s)") % {
                "project": self.site_name or self.name,
                "date": fields.Date.to_string(visit_date),
            },
            "project_id": fsm_project.id,
            "partner_id": (self.owner_id or self.partner_id).id,
            "description": _("Monthly service visit for %s") % (self.site_name or self.name),
            "date_deadline": fields.Datetime.to_datetime(visit_date),
            "teim_elevator_project_id": self.id,
            "teim_is_monthly_service": True,
            "teim_monthly_service_date": visit_date,
            "teim_responsible_employee_id": technician.id,
            "teim_planned_date_start": visit_date,
        }
        if user:
            task_vals["user_ids"] = [(6, 0, [user.id])]
        task = Task.with_context(
            teim_skip_qc_gate=True,
            teim_allow_payment_lock=True,
            teim_territory_assignment=True,
        ).create(task_vals)
        task._teim_create_monthly_service_checklist()
        return task

    def _teim_create_monthly_service_tasks(self):
        today = fields.Date.context_today(self)
        for project in self:
            if project.under_maintenance_by_others:
                continue
            term_dates = project._teim_monthly_service_term_dates()
            if term_dates:
                for visit_date in term_dates:
                    project._teim_create_monthly_service_task(visit_date)
                future = [visit_date for visit_date in term_dates if visit_date >= today]
                project.with_context(teim_skip_visit_schedule=True).next_visit_date = (
                    future[0] if future else False
                )
                continue
            if project._teim_visit_is_due(today):
                project._teim_create_monthly_service_task(project.next_visit_date or today)
                project._teim_roll_visit_date()

    def _teim_create_due_visits(self):
        self._teim_create_monthly_service_tasks()

    @api.model
    def _cron_create_monthly_visits(self):
        projects = self.search([("territory_id", "!=", False)])
        projects._teim_schedule_next_visit()
        projects._teim_create_monthly_service_tasks()

    @api.depends("cost_line_ids.amount", "contract_value", "sale_order_id.invoice_ids")
    def _compute_profitability(self):
        for project in self:
            total = sum(project.cost_line_ids.mapped("amount"))
            project.total_cost = total
            project.invoiced_revenue = project._teim_get_invoiced_revenue()
            revenue = project.invoiced_revenue or project.contract_value or 0.0
            project.actual_profit = revenue - total
            project.gross_margin = project.contract_value - total

    def _teim_sibling_unit_projects(self):
        self.ensure_one()
        return self

    def _teim_unit_share(self, amount):
        self.ensure_one()
        return amount

    def _teim_job_sale_orders(self):
        self.ensure_one()
        orders = self.sale_order_id
        orders |= self.unit_ids.mapped("sale_order_id")
        if self.lead_id:
            orders |= self.lead_id.order_ids.filtered(
                lambda order: order.state != "cancel"
                and not order.teim_service_request_id
                and not order.teim_maintenance_agreement_id
            )
        return orders

    def _teim_get_invoiced_revenue(self):
        self.ensure_one()
        invoices = self._teim_job_sale_orders().mapped("invoice_ids").filtered(
            lambda m: m.state == "posted" and m.move_type == "out_invoice"
        )
        return sum(invoices.mapped("amount_untaxed"))

    @api.depends(
        "contract_value",
        "currency_id",
        "invoice_ids.state",
        "invoice_ids.amount_residual",
        "invoice_ids.payment_state",
        "invoice_ids.teim_advance_milestone",
        "sale_order_id.invoice_ids.amount_residual",
        "sale_order_id.invoice_ids.amount_total",
        "sale_order_id.invoice_ids.amount_untaxed",
        "sale_order_id.invoice_ids.payment_state",
        "sale_order_id.invoice_ids.state",
        "sale_order_id.invoice_ids.teim_advance_milestone",
        "unit_ids.sale_order_id.invoice_ids.state",
        "lead_id.order_ids.invoice_ids.state",
    )
    def _compute_advance_paid(self):
        for project in self:
            project.advance_paid = project._teim_advance_is_paid()
            project.second_advance_paid = project._teim_second_advance_is_paid()
            project.final_invoiced = bool(project._teim_milestone_invoices(3))

    def _teim_templates_by_xmlid(self, xmlids):
        templates = self.env["teim.installation.task.template"]
        for xmlid in xmlids:
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if template:
                templates |= template
        return templates

    def _teim_phase_task_started(self, task):
        """A new task is already In Progress in Project. Use the installation stage or a real start."""
        if task.teim_actual_date_start or task._teim_task_is_done():
            return True
        return bool(task.stage_id and task.stage_id.name in ("In Progress", "Done"))

    @api.depends(
        "installation_project_ids.teim_installation_group",
        "installation_project_ids.task_ids.stage_id",
        "installation_project_ids.task_ids.state",
        "installation_project_ids.task_ids.teim_actual_date_start",
        "installation_project_ids.task_ids.teim_installation_template_id",
    )
    def _compute_phase_started(self):
        """Payment buttons follow the phase that is ready, not the Installation status."""
        site_templates = self._teim_templates_by_xmlid(SITE_TEMPLATE_XMLIDS)
        mechanical_templates = self._teim_templates_by_xmlid(MECHANICAL_WORK_TEMPLATE_XMLIDS)
        electrical_templates = self._teim_templates_by_xmlid(ELECTRICAL_WORK_TEMPLATE_XMLIDS)
        for project in self:
            tasks = project.installation_project_ids.task_ids
            site_tasks = tasks.filtered(
                lambda task: task.teim_installation_template_id in site_templates
            )
            mechanical_tasks = tasks.filtered(
                lambda task: task.teim_installation_template_id in mechanical_templates
            )
            electrical_tasks = tasks.filtered(
                lambda task: task.teim_installation_template_id in electrical_templates
            )
            site_done = not site_tasks or all(task._teim_task_is_done() for task in site_tasks)
            mechanical_done = bool(mechanical_tasks) and all(
                task._teim_task_is_done() for task in mechanical_tasks
            )
            project.mechanical_started = bool(mechanical_tasks) and (
                site_done or any(project._teim_phase_task_started(task) for task in mechanical_tasks)
            )
            project.electrical_started = bool(electrical_tasks) and (
                mechanical_done or any(
                    project._teim_phase_task_started(task) for task in electrical_tasks
                )
            )

    def _teim_paid_untaxed(self):
        self.ensure_one()
        if not self.sale_order_id:
            return 0.0
        paid = 0.0
        invoices = self.sale_order_id.invoice_ids.filtered(
            lambda move: move.state == "posted" and move.move_type in ("out_invoice", "out_refund")
        )
        for invoice in invoices:
            if not invoice.amount_total:
                continue
            paid_ratio = (invoice.amount_total - invoice.amount_residual) / invoice.amount_total
            amount = invoice.amount_untaxed * paid_ratio
            if invoice.move_type == "out_refund":
                amount = -amount
            paid += amount
        return self._teim_unit_share(paid)

    def _teim_contract_base(self):
        self.ensure_one()
        if self.contract_value:
            return self.contract_value
        return self.sale_order_id.amount_untaxed if self.sale_order_id else 0.0

    def _teim_milestone_is_paid(self, ratio):
        self.ensure_one()
        target = self._teim_contract_base() * ratio
        currency = self.currency_id or self.env.company.currency_id
        if currency.is_zero(target):
            return False
        return currency.compare_amounts(self._teim_paid_untaxed(), target) >= 0

    def _teim_customer_invoices(self):
        self.ensure_one()
        return self._teim_related_invoices().filtered(
            lambda move: move.move_type == "out_invoice" and move.state != "cancel"
        ).sorted("id")

    def _teim_milestone_invoices(self, sequence):
        self.ensure_one()
        invoices = self._teim_customer_invoices()
        tagged = invoices.filtered(lambda move: move.teim_advance_milestone == sequence)
        if tagged:
            return tagged
        return invoices[sequence - 1:sequence]

    def _teim_invoice_is_paid(self, invoices):
        for invoice in invoices:
            if invoice.state != "posted":
                continue
            currency = invoice.currency_id or self.env.company.currency_id
            if currency.is_zero(invoice.amount_residual):
                return True
        return False

    def _teim_phase_is_open(self, group):
        self.ensure_one()
        if group == "mechanical":
            return self._teim_advance_is_paid()
        if group == "electrical":
            return self._teim_second_advance_is_paid() and (
                not self._teim_mechanical_work_done() or self._teim_mechanical_revision_passed()
            ) and not self._teim_quality_check_failed("mechanical") and not self._teim_rework_pending("mechanical")
        return True

    def _teim_group_work_tasks(self, group):
        self.ensure_one()
        xmlids = MECHANICAL_WORK_TEMPLATE_XMLIDS if group == "mechanical" else ELECTRICAL_WORK_TEMPLATE_XMLIDS
        templates = self.env["teim.installation.task.template"]
        for xmlid in xmlids:
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if template:
                templates |= template
        return self.installation_project_ids.task_ids.filtered(
            lambda task: task.teim_installation_template_id in templates
        )

    def _teim_group_quality_task(self, group):
        self.ensure_one()
        xmlid = FIRST_COMMISSIONING_XMLID if group == "mechanical" else SECOND_COMMISSIONING_XMLID
        template = self.env.ref(xmlid, raise_if_not_found=False)
        if not template:
            return self.env["project.task"]
        return self.installation_project_ids.task_ids.filtered(
            lambda task: task.teim_installation_template_id == template
        )[:1]

    def _teim_mechanical_work_done(self):
        self.ensure_one()
        work = self._teim_group_work_tasks("mechanical")
        return bool(work) and all(task._teim_task_is_done() for task in work)

    def _teim_electrical_work_done(self):
        self.ensure_one()
        work = self._teim_group_work_tasks("electrical")
        return bool(work) and all(task._teim_task_is_done() for task in work)

    def _teim_mechanical_revision_passed(self):
        self.ensure_one()
        qc = self._teim_group_quality_task("mechanical")
        return bool(qc and qc.teim_preparation_result in ("pass", "pass_minor"))

    def _teim_testing_commissioning_passed(self):
        self.ensure_one()
        qc = self._teim_group_quality_task("electrical")
        return bool(qc and qc.teim_preparation_result in ("pass", "pass_minor"))

    def _teim_quality_check_failed(self, group):
        self.ensure_one()
        qc = self._teim_group_quality_task(group)
        return bool(qc and qc.teim_preparation_result == "fail")

    def _teim_rework_pending(self, group):
        self.ensure_one()
        return bool(self._teim_group_work_tasks(group).filtered("teim_rework_required"))

    def _teim_arm_quality_check(self, qc, project, group, title, ready_note):
        self.ensure_one()
        stage = self._teim_installation_stage(project, "In Progress")
        qc.with_context(
            teim_allow_payment_lock=True,
            teim_skip_qc_gate=True,
        ).write({
            "name": title,
            "stage_id": stage.id,
            "state": "01_in_progress",
            "teim_qc_ready": True,
            "teim_preparation_result": False,
            "teim_progress": 0.0,
            "teim_actual_date_end": False,
            "teim_test_type": "mechanical" if group == "mechanical" else "electrical",
        })
        qc.activity_schedule(
            "mail.mail_activity_data_todo",
            summary=title,
            note=ready_note,
            user_id=self.user_id.id or self.env.uid,
        )
        project.message_post(
            body=_("%s is ready on the work order. Record Pass or Fail.", title),
            subtype_xmlid="mail.mt_note",
        )
        self._teim_insert_commissioning_check(qc, group)

    def _teim_restart_quality_check(self, qc, group, title, ready_note):
        self.ensure_one()
        if self._teim_rework_pending(group):
            return
        project = qc.project_id
        self._teim_arm_quality_check(
            qc,
            project,
            group,
            title,
            _("Rework is done. Record Pass or Fail again."),
        )
        qc.message_post(
            body=_("%s restarted after rework.", title),
            subtype_xmlid="mail.mt_note",
        )

    def _teim_lock_failed_quality(self):
        for elevator in self:
            blocked_groups = []
            if elevator._teim_quality_check_failed("mechanical") or elevator._teim_rework_pending("mechanical"):
                blocked_groups.extend(["electrical", "inspection"])
            if elevator._teim_quality_check_failed("electrical") or elevator._teim_rework_pending("electrical"):
                blocked_groups.append("inspection")
            handover_template = self.env.ref(HANDOVER_TEMPLATE_XMLID, raise_if_not_found=False)
            for project in elevator.installation_project_ids.filtered(
                lambda item: item.teim_installation_group in blocked_groups
                or (
                    elevator._teim_quality_check_failed("electrical")
                    and item.teim_installation_group == "mechanical"
                )
            ):
                stage = elevator._teim_installation_stage(project, "Blocked")
                tasks = project.task_ids.filtered(
                    lambda task: task.state != "1_done"
                    and not task.teim_rework_required
                    and (
                        project.teim_installation_group != "mechanical"
                        or (handover_template and task.teim_installation_template_id == handover_template)
                    )
                )
                if tasks:
                    tasks.with_context(
                        teim_allow_payment_lock=True,
                        teim_skip_qc_gate=True,
                    ).write({"stage_id": stage.id})

    def _teim_unlock_quality_blocked_tasks(self):
        for elevator in self:
            elevator._teim_lock_unpaid_phases()
            for project in elevator.installation_project_ids:
                if not elevator._teim_phase_is_open(project.teim_installation_group):
                    continue
                if project.teim_installation_group == "electrical" and not elevator._teim_mechanical_revision_passed():
                    continue
                stage = elevator._teim_installation_stage(project, "In Progress")
                tasks = project.task_ids.filtered(
                    lambda task: task.state != "1_done" and task.stage_id.name == "Blocked"
                )
                startable = tasks.filtered(
                    lambda task: (
                        not (task.teim_is_mechanical_test or task.teim_is_electrical_test)
                        or task.teim_qc_ready
                    )
                    and not task._teim_quality_block_message()
                    and not task._teim_payment_block_message()
                )
                if startable:
                    startable.with_context(
                        teim_allow_payment_lock=True,
                        teim_skip_qc_gate=True,
                    ).write({
                        "stage_id": stage.id,
                        "state": "01_in_progress",
                    })

    def _teim_lock_unpaid_phases(self):
        handover_template = self.env.ref(HANDOVER_TEMPLATE_XMLID, raise_if_not_found=False)
        for elevator in self:
            final_paid = elevator._teim_final_is_paid()
            for project in elevator.installation_project_ids.filtered(
                lambda item: item.teim_installation_group in ("mechanical", "electrical")
            ):
                stage = elevator._teim_installation_stage(project, "Blocked")
                if not stage:
                    continue
                phase_open = elevator._teim_phase_is_open(project.teim_installation_group)
                tasks = project.task_ids.filtered(
                    lambda task, phase_open=phase_open, final_paid=final_paid: (
                        task.state != "1_done"
                        and task.stage_id != stage
                        and (
                            not phase_open
                            or (
                                not final_paid
                                and handover_template
                                and task.teim_installation_template_id == handover_template
                            )
                        )
                    )
                )
                if tasks:
                    tasks.with_context(teim_allow_payment_lock=True).write({
                        "stage_id": stage.id,
                    })
            elevator._teim_lock_failed_quality()

    def _teim_advance_is_paid(self):
        self.ensure_one()
        return self._teim_invoice_is_paid(self._teim_milestone_invoices(1))

    def _teim_second_advance_is_paid(self):
        self.ensure_one()
        return self._teim_invoice_is_paid(self._teim_milestone_invoices(2))

    def _teim_final_is_paid(self):
        self.ensure_one()
        return self._teim_invoice_is_paid(self._teim_milestone_invoices(3))

    def _teim_sync_unit_advance_percents(self, previous_advances):
        for project in self:
            old_mechanical, old_electrical = previous_advances.get(project.id, (0.0, 0.0))
            for unit in project.unit_ids:
                unit_vals = {}
                if (
                    float_compare(unit.mechanical_advance_percent, old_mechanical, precision_digits=2) == 0
                    or float_compare(unit.mechanical_advance_percent, 0.0, precision_digits=2) <= 0
                ):
                    unit_vals["mechanical_advance_percent"] = project.mechanical_advance_percent
                if (
                    float_compare(unit.electrical_advance_percent, old_electrical, precision_digits=2) == 0
                    or float_compare(unit.electrical_advance_percent, 0.0, precision_digits=2) <= 0
                ):
                    unit_vals["electrical_advance_percent"] = project.electrical_advance_percent
                if unit_vals:
                    unit.write(unit_vals)

    def _teim_resolved_advance_percents(self):
        self.ensure_one()
        mechanical = self.mechanical_advance_percent
        electrical = self.electrical_advance_percent
        if (
            float_compare(mechanical, 0.0, precision_digits=2) <= 0
            or float_compare(electrical, 0.0, precision_digits=2) <= 0
        ):
            company_mechanical, company_electrical = self.env["teim.settings"]._teim_company_advance_percents(
                self.company_id
            )
            if float_compare(mechanical, 0.0, precision_digits=2) <= 0:
                mechanical = company_mechanical
            if float_compare(electrical, 0.0, precision_digits=2) <= 0:
                electrical = company_electrical
        if (
            float_compare(mechanical, 0.0, precision_digits=2) <= 0
            or float_compare(electrical, 0.0, precision_digits=2) <= 0
        ):
            raise UserError(_(
                "Set the mechanical and electrical advance percentages on this project, its units, or in TEIM Configuration."
            ))
        if float_compare(mechanical + electrical, 100.0, precision_digits=2) > 0:
            raise UserError(_(
                "The mechanical and electrical advances cannot add up to more than 100%."
            ))
        return mechanical, electrical

    def _teim_advance_percent(self, milestone):
        self.ensure_one()
        if milestone not in (1, 2):
            raise UserError(_("Only the mechanical and electrical advances use a percentage."))
        mechanical, electrical = self._teim_resolved_advance_percents()
        return mechanical if milestone == 1 else electrical

    def _teim_advance_invoice_percent(self, milestone):
        self.ensure_one()
        units = self.unit_ids
        order = self.sale_order_id
        if not units or not order:
            return self._teim_advance_percent(milestone)
        total_amount = 0.0
        for unit in units:
            total_amount += unit._teim_advance_base() * unit._teim_advance_percent(milestone) / 100.0
        so_amount = order.amount_untaxed or 0.0
        if float_compare(so_amount, 0.0, precision_digits=2) <= 0:
            return self._teim_advance_percent(milestone)
        return total_amount / so_amount * 100.0

    def _teim_create_down_payment(self, milestone):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_("Link a sales order before creating the advance payment."))
        if self.sale_order_id.state not in ("sale", "done"):
            raise UserError(_("Confirm the sales order before creating the advance payment."))
        percent = self._teim_advance_invoice_percent(milestone)
        wizard = self.env["sale.advance.payment.inv"].with_context(
            active_model="sale.order",
            active_ids=self.sale_order_id.ids,
        ).create({
            "advance_payment_method": "percentage",
            "amount": percent,
            "sale_order_ids": [(6, 0, self.sale_order_id.ids)],
        })
        invoices = wizard._create_invoices(self.sale_order_id)
        invoices.write({
            "teim_elevator_project_id": self.id,
            "teim_advance_milestone": milestone,
        })
        if milestone == 2:
            for invoice in invoices:
                invoice.invoice_line_ids.filtered(lambda line: line.display_type == "product").write({
                    "name": _("Down payment of %(percent)s%% (2nd milestone)", percent=percent),
                })
        action = {
            "type": "ir.actions.act_window",
            "name": _("Advance Payment"),
            "res_model": "account.move",
            "target": "current",
        }
        if len(invoices) == 1:
            action.update({"view_mode": "form", "res_id": invoices.id})
        else:
            action.update({
                "view_mode": "list,form",
                "domain": [("id", "in", invoices.ids)],
            })
        return action

    def _teim_open_invoices(self, invoices, title):
        action = {
            "type": "ir.actions.act_window",
            "name": title,
            "res_model": "account.move",
            "target": "current",
        }
        if len(invoices) == 1:
            action.update({"view_mode": "form", "res_id": invoices.id})
        else:
            action.update({
                "view_mode": "list,form",
                "domain": [("id", "in", invoices.ids)],
            })
        return action

    def action_advance_payment(self):
        self.ensure_one()
        existing = self._teim_milestone_invoices(1)
        if existing and not self._teim_advance_is_paid():
            return self._teim_open_invoices(existing, _("Advance Payment"))
        if self._teim_advance_is_paid():
            raise UserError(_("The first advance payment is already paid."))
        return self._teim_create_down_payment(1)

    def action_electrical_advance(self):
        self.ensure_one()
        if not self._teim_advance_is_paid():
            raise UserError(_("Pay the first advance invoice before the electrical milestone."))
        existing = self._teim_milestone_invoices(2)
        if existing and not self._teim_second_advance_is_paid():
            return self._teim_open_invoices(existing, _("Advance Payment"))
        if self._teim_second_advance_is_paid():
            raise UserError(_("The second advance payment is already paid."))
        first = self._teim_customer_invoices().filtered(lambda move: move.teim_advance_milestone == 1)[:1]
        if not first:
            first = self._teim_customer_invoices()[:1]
            if first and not first.teim_advance_milestone:
                first.teim_advance_milestone = 1
        return self._teim_create_down_payment(2)

    def action_final_payment(self):
        self.ensure_one()
        if not self._teim_second_advance_is_paid():
            raise UserError(_("Pay both advance invoices before the final invoice."))
        if self._teim_milestone_invoices(3):
            raise UserError(_("The final invoice already exists."))
        if not self.sale_order_id or self.sale_order_id.state not in ("sale", "done"):
            raise UserError(_("Confirm the sales order before creating the final invoice."))
        order = self.sale_order_id
        invoiced = sum(self._teim_customer_invoices().filtered(lambda move: move.state == "posted").mapped("amount_untaxed"))
        refunds = sum(order.invoice_ids.filtered(
            lambda move: move.state == "posted" and move.move_type == "out_refund"
        ).mapped("amount_untaxed"))
        remaining = (order.amount_untaxed or 0.0) - invoiced + refunds
        currency = order.currency_id or self.env.company.currency_id
        if currency.compare_amounts(remaining, 0.0) > 0 and not currency.is_zero(order.amount_untaxed):
            percent = remaining / order.amount_untaxed * 100.0
            wizard = self.env["sale.advance.payment.inv"].with_context(
                active_model="sale.order",
                active_ids=order.ids,
            ).create({
                "advance_payment_method": "percentage",
                "amount": percent,
                "sale_order_ids": [(6, 0, order.ids)],
            })
            invoices = wizard._create_invoices(order)
        else:
            invoices = order._create_invoices(final=True)
        if not invoices:
            raise UserError(_("The sales order has no remaining amount to invoice."))
        invoices.write({
            "teim_elevator_project_id": self.id,
            "teim_advance_milestone": 3,
        })
        for invoice in invoices:
            invoice.invoice_line_ids.filtered(lambda line: line.display_type == "product").write({
                "name": _("Final milestone"),
            })
        action = {
            "type": "ir.actions.act_window",
            "name": _("Final Payment"),
            "res_model": "account.move",
            "target": "current",
        }
        if len(invoices) == 1:
            action.update({"view_mode": "form", "res_id": invoices.id})
        else:
            action.update({
                "view_mode": "list,form",
                "domain": [("id", "in", invoices.ids)],
            })
        return action

    def _teim_file_on_equipment(self, name, content, res_model, res_id):
        self.ensure_one()
        document = self._teim_store_document(name, content, res_model, res_id)
        if self.maintenance_equipment_id and res_model != "maintenance.equipment":
            self._teim_store_document(
                name,
                content,
                "maintenance.equipment",
                self.maintenance_equipment_id.id,
            )
        return document

    def _teim_store_document(self, name, content, res_model, res_id, mimetype="text/plain"):
        self.ensure_one()
        documents = self.env["documents.document"]
        attachments = self.env["ir.attachment"]
        if res_model == "maintenance.equipment":
            documents = documents.sudo()
            attachments = attachments.sudo()
        existing = documents.search([
            ("res_model", "=", res_model),
            ("res_id", "=", res_id),
            ("name", "=", name),
        ], limit=1)
        if existing:
            return existing
        folder = self.env.ref("teim.document_project_folder", raise_if_not_found=False)
        payload = content.encode() if isinstance(content, str) else content
        attachment = attachments.with_context(no_document=True).create({
            "name": name,
            "datas": base64.b64encode(payload),
            "res_model": res_model,
            "res_id": res_id,
            "mimetype": mimetype or "text/plain",
        })
        return documents.create({
            "name": name,
            "type": "binary",
            "attachment_id": attachment.id,
            "folder_id": folder.id if folder else False,
            "partner_id": self.partner_id.id,
            "owner_id": self.env.user.id,
            "res_model": res_model,
            "res_id": res_id,
            "access_internal": "view",
            "access_via_link": "none",
        })

    def _teim_ensure_maintenance_equipment(self):
        """Create the Maintenance equipment once the elevator enters warranty."""
        self.ensure_one()
        if self.state not in IN_SERVICE_STATES and not self.maintenance_equipment_id:
            return self.env["maintenance.equipment"]
        Equipment = self.env["maintenance.equipment"].sudo()
        equipment = self.maintenance_equipment_id
        start = self.end_of_production_date
        if not equipment:
            equipment = Equipment.create({
                **self._teim_equipment_identity_vals(),
                "company_id": self.company_id.id,
                "teim_elevator_project_id": self.id,
                "teim_unit_id": self.current_unit_id.id,
                "effective_date": start or fields.Date.context_today(self),
                "warranty_start_date": start or False,
            })
            partners = self.env.user.partner_id
            if self.user_id.partner_id:
                partners |= self.user_id.partner_id
            equipment.message_subscribe(partner_ids=partners.ids)
            self.with_context(teim_skip_equipment_sync=True).write({
                "maintenance_equipment_id": equipment.id,
            })
            self._teim_copy_documents_to_equipment()
            if start:
                self.message_post(
                    body=_(
                        "Maintenance equipment %(name)s was created. "
                        "Its warranty runs 24 months from the end-of-production date %(date)s."
                    ) % {"name": equipment.display_name, "date": start},
                    subtype_xmlid="mail.mt_note",
                )
            else:
                self.message_post(
                    body=_(
                        "Maintenance equipment %(name)s was created. "
                        "Set the end-of-production date to start its 24-month warranty."
                    ) % {"name": equipment.display_name},
                    subtype_xmlid="mail.mt_note",
                )
        elif start and equipment.warranty_start_date != start:
            equipment.write({
                "warranty_start_date": start,
                "effective_date": start,
            })
        elif not start and equipment.warranty_start_date:
            equipment.write({"warranty_start_date": False})
        self._teim_sync_equipment_identity(equipment)
        equipment._teim_ensure_preventive_schedule()
        return equipment

    def _teim_equipment_serial(self, equipment=None):
        self.ensure_one()
        serial = (self.serial_no or "").strip()
        if serial:
            return serial
        if equipment and equipment.serial_no:
            return equipment.serial_no
        if self.current_unit_id:
            return "TEIM-%s-%s" % (self.id, self.current_unit_id.unit_index or 1)
        return "TEIM-%s" % self.id

    def _teim_equipment_identity_vals(self, equipment=None):
        self.ensure_one()
        customer = self.owner_id or self.partner_id
        equipment_name = self.site_name or self.name
        if self.unit_ref:
            equipment_name = "%s / %s" % (equipment_name, self.unit_ref)
        return {
            "name": equipment_name,
            "model": self.model.name or False,
            "serial_no": self._teim_equipment_serial(equipment),
            "teim_location": self.location or self.unit_ref or False,
            "teim_customer_id": customer.id,
        }

    def _teim_sync_equipment_identity(self, equipment):
        self.ensure_one()
        if not equipment:
            return
        identity = self._teim_equipment_identity_vals(equipment)
        current = {
            "name": equipment.name,
            "model": equipment.model or False,
            "serial_no": equipment.serial_no,
            "teim_location": equipment.teim_location or False,
            "teim_customer_id": equipment.teim_customer_id.id,
        }
        updates = {
            key: value for key, value in identity.items() if current.get(key) != value
        }
        if updates:
            equipment.write(updates)

    def _teim_copy_documents_to_equipment(self):
        """File the handover pack and SIAS certificate on the equipment record."""
        self.ensure_one()
        equipment = self.maintenance_equipment_id
        if not equipment:
            return
        documents = self.env["documents.document"]
        if self.handover_id:
            documents |= documents.search([
                ("res_model", "=", "teim.handover"),
                ("res_id", "=", self.handover_id.id),
            ])
        certificate_prefix = _("SIAS CPSI Certificate")
        documents |= documents.search([
            ("res_model", "=", "teim.elevator.project"),
            ("res_id", "=", self.id),
            ("name", "=ilike", "%s%%" % certificate_prefix),
        ])
        for document in documents:
            attachment = document.attachment_id
            if not attachment or not attachment.datas:
                continue
            self._teim_store_document(
                document.name,
                base64.b64decode(attachment.datas),
                "maintenance.equipment",
                equipment.id,
                attachment.mimetype,
            )

    def action_view_maintenance_equipment(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Equipment"),
            "res_model": "maintenance.equipment",
            "view_mode": "form",
            "res_id": self.maintenance_equipment_id.id,
            "target": "current",
        }

    def _teim_schedule_after_certificate(self, unit=None):
        for project in self:
            target = unit or project.current_unit_id or project.unit_ids[:1]
            if not target:
                continue
            if not target.next_maintenance_date:
                target._teim_schedule_next_cpsi()
            elif target.next_maintenance_date <= fields.Date.context_today(self):
                target._teim_roll_cpsi_date()
            target.cpsi_status = "passed"
            project._teim_sync_project_cpsi_from_units()

    def _teim_recompute_invoiced_revenue(self):
        self.invalidate_recordset(["invoiced_revenue", "actual_profit", "gross_margin"])

    def _teim_task_matches_unit(self, task, unit):
        if not unit:
            return True
        if task.teim_unit_id == unit:
            return True
        parent = task.parent_id
        return bool(parent and parent.teim_unit_id == unit)

    def _teim_unit_installation_tasks(self):
        self.ensure_one()
        tasks = self.env["project.task"].search([
            ("project_id", "in", self.installation_project_ids.ids),
            ("is_closed", "=", False),
        ])
        unit = self.current_unit_id
        if unit:
            tasks = tasks.filtered(lambda task: self._teim_task_matches_unit(task, unit))
        return tasks

    @api.depends(
        "installation_project_ids.task_ids",
        "installation_project_ids.task_ids.teim_unit_id",
        "installation_project_ids.task_ids.parent_id",
        "installation_project_ids.task_ids.parent_id.teim_unit_id",
        "current_unit_id",
    )
    def _compute_installation_task_ids(self):
        for project in self:
            project.installation_task_ids = project._teim_unit_installation_tasks()

    @api.depends(
        "current_unit_id",
        "installation_project_ids.task_ids.stage_id",
        "installation_project_ids.task_ids.teim_progress",
        "installation_project_ids.task_ids.teim_unit_id",
        "installation_project_ids.task_ids.parent_id",
        "installation_project_ids.task_ids.parent_id.teim_unit_id",
    )
    def _compute_installation_progress(self):
        for project in self:
            tasks = project._teim_unit_installation_tasks()
            if tasks:
                project.installation_progress = sum(tasks.mapped("teim_progress")) / len(tasks)
            else:
                project.installation_progress = 0.0

    @api.depends("install_end_date", "state")
    def _compute_is_delayed(self):
        today = fields.Date.context_today(self)
        install_states = {
            "installation", "testing", "handover",
        }
        for project in self:
            project.is_delayed = bool(
                project.install_end_date
                and project.install_end_date < today
                and project.state in install_states
            )

    def _teim_purchase_orders(self):
        self.ensure_one()
        orders = self.purchase_order_ids
        if self.lead_id:
            orders |= self.lead_id.teim_purchase_order_ids
        return orders.filtered(lambda order: order.state != "cancel")

    @api.depends(
        "purchase_order_ids.teim_lead_id",
        "purchase_order_ids.state",
        "lead_id.teim_purchase_order_ids",
        "lead_id.teim_purchase_order_ids.state",
    )
    def _compute_purchase_order_id(self):
        for project in self:
            orders = project._teim_purchase_orders().filtered(lambda order: order.teim_lead_id)
            project.purchase_order_id = orders.sorted("id")[-1:]

    def _teim_related_invoices(self):
        self.ensure_one()
        invoices = self.invoice_ids.filtered(
            lambda move: move.move_type in ("out_invoice", "out_refund")
        )
        invoices |= self._teim_job_sale_orders().mapped("invoice_ids").filtered(
            lambda move: move.move_type in ("out_invoice", "out_refund")
        )
        invoices |= self.service_request_ids.invoice_id
        return invoices

    @api.depends(
        "purchase_order_ids",
        "lead_id.teim_purchase_order_ids",
        "invoice_ids",
        "sale_order_id.invoice_ids",
        "installation_project_ids.task_ids",
        "service_request_ids",
        "service_request_ids.invoice_id",
        "stock_picking_ids",
    )
    def _compute_counts(self):
        for project in self:
            project.purchase_order_count = len(project._teim_purchase_orders())
            project.invoice_count = len(project._teim_related_invoices())
            project.task_count = len(project.installation_project_ids.task_ids)
            project.service_request_count = len(project.service_request_ids)
            project.picking_count = len(project.stock_picking_ids)

    def action_view_invoices(self):
        self.ensure_one()
        invoices = self._teim_related_invoices()
        missing_link = invoices.filtered(lambda move: not move.teim_elevator_project_id)
        if missing_link:
            missing_link.write({"teim_elevator_project_id": self.id})
        action = self.env["ir.actions.actions"]._for_xml_id(
            "account.action_move_out_invoice_type"
        )
        action["name"] = _("Invoices")
        action["context"] = {
            "default_move_type": "out_invoice",
            "default_partner_id": self.partner_id.id,
            "default_teim_elevator_project_id": self.id,
        }
        if len(invoices) == 1:
            action.update({
                "view_mode": "form",
                "res_id": invoices.id,
                "views": [(False, "form")],
            })
        else:
            action["domain"] = [("id", "in", invoices.ids)]
        return action

    def action_view_purchase_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Purchase Orders"),
            "res_model": "purchase.order",
            "view_mode": "list,form",
            "domain": [("id", "in", self._teim_purchase_orders().ids)],
        }

    def _teim_schedule_preparation_letter(self, project):
        """The preparation letter notice waits until one week after the ex-work date."""
        self.ensure_one()
        return

    @api.model
    def _cron_notify_preparation_letter(self):
        today = fields.Date.context_today(self)
        projects = self.search([
            ("ex_work_date", "!=", False),
            ("preparation_letter_notified", "=", False),
            ("state", "=", "installation"),
        ])
        for project in projects:
            if project.ex_work_date + relativedelta(days=7) > today:
                continue
            project._teim_notify_preparation_letter()

    def _teim_notify_preparation_letter(self):
        for project in self:
            user = project.user_id or self.env.user
            target = project.project_id or project
            target.activity_schedule(
                "mail.mail_activity_data_todo",
                summary=_("Send Preparation Works Letter"),
                note=_(
                    "The ex-work date %(date)s was one week ago. Send the preparation works letter."
                ) % {"date": project.ex_work_date},
                user_id=user.id,
                date_deadline=fields.Date.context_today(project),
            )
            project.preparation_letter_notified = True
            project.message_post(
                body=_(
                    "Preparation works letter reminder: the ex-work date %s was one week ago."
                ) % project.ex_work_date
            )

    def _teim_ensure_preparation_letter_task(self):
        self.ensure_one()
        if not self.project_id:
            return
        template = self.env.ref(
            "teim.teim_install_task_prep_letter", raise_if_not_found=False
        )
        if not template:
            return
        existing = self.project_id.task_ids.filtered(
            lambda task: task.teim_installation_template_id == template
            or task.name == template.name
        )
        if existing:
            return
        self.env["project.task"].create(
            self._teim_prepare_installation_task_vals(template, self.project_id)
        )
        self._teim_schedule_preparation_letter(self.project_id)

    def _teim_add_preparation_work_document(self):
        self.ensure_one()
        project = self.project_id
        if not project:
            return
        document_name = "Client Preparation Work.txt"
        existing = self.env["documents.document"].search([
            ("res_model", "=", "project.project"),
            ("res_id", "=", project.id),
            ("name", "=", document_name),
        ], limit=1)
        if existing:
            return
        lines = [
            _("Client Preparation Work"),
            _("Project: %s") % self.name,
            _("Customer: %s") % self.partner_id.name,
        ]
        if self.owner_id:
            lines.append(_("Owner: %s") % self.owner_id.name)
        if self.site_name:
            lines.append(_("Building / Site: %s") % self.site_name)
        lines.append("")
        lines.append(_("Preparation works required before installation."))
        body = "<br/>".join(lines)
        project.message_post(body=body, subtype_xmlid="mail.mt_note")
        if "documents_folder_id" in project._fields and hasattr(project, "_create_missing_folders"):
            if not project.documents_folder_id:
                project._create_missing_folders()
        folder = project.documents_folder_id if "documents_folder_id" in project._fields else False
        if not folder:
            folder = self.env.ref("teim.document_project_folder", raise_if_not_found=False)
        attachment = self.env["ir.attachment"].with_context(no_document=True).create({
            "name": document_name,
            "datas": base64.b64encode("\n".join(lines).encode()),
            "res_model": "project.project",
            "res_id": project.id,
            "mimetype": "text/plain",
        })
        self.env["documents.document"].create({
            "name": document_name,
            "type": "binary",
            "attachment_id": attachment.id,
            "folder_id": folder.id if folder else False,
            "partner_id": self.partner_id.id,
            "owner_id": self.env.user.id,
            "res_model": "project.project",
            "res_id": project.id,
            "access_internal": "view",
            "access_via_link": "none",
        })

    def action_view_tasks(self):
        self.ensure_one()
        if not self.project_id:
            raise UserError(_("Create the installation project first."))
        self._teim_ensure_missing_installation_projects()
        self._teim_ensure_missing_installation_tasks()
        self._teim_ensure_preparation_letter_task()
        self._teim_assign_subcontractor_to_tasks()
        self._teim_add_preparation_work_document()
        self._teim_lock_unpaid_phases()
        self._teim_trigger_quality_checks()
        self.installation_project_ids.filtered(
            lambda project: project.teim_installation_group in ("mechanical", "electrical") and not project.is_fsm
        ).write({"is_fsm": True})
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "project.open_view_project_all"
        )
        action.update({
            "name": self.name,
            "domain": [("teim_elevator_project_id", "=", self.id)],
            "view_mode": "kanban,list,form",
            "target": "current",
        })
        action.pop("res_id", None)
        return action

    def action_receive_maintenance_agreement(self):
        self.ensure_one()
        agreement = self.maintenance_agreement_id
        if not agreement:
            agreement = self.env["teim.maintenance.agreement"].create({
                "elevator_project_id": self.id,
            })
        return {
            "type": "ir.actions.act_window",
            "name": _("Maintenance Agreement"),
            "res_model": "teim.maintenance.agreement",
            "view_mode": "form",
            "res_id": agreement.id,
            "target": "current",
        }

    def action_view_maintenance_agreements(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Maintenance Agreements"),
            "res_model": "teim.maintenance.agreement",
            "view_mode": "list,form",
            "domain": [
                "|",
                ("elevator_project_id", "=", self.id),
                ("unit_project_ids", "in", self.id),
            ],
            "context": {"default_elevator_project_id": self.id},
        }

    def action_convert_below_5000_to_agreement_so(self):
        self.ensure_one()
        pending = self.below_5000_service_request_ids.filtered(
            lambda req: not req.below_5000_converted
        )
        if not pending:
            raise UserError(_("There are no below-5,000 service requests waiting to convert."))
        agreement = self.maintenance_agreement_id
        if not agreement:
            raise UserError(_("Receive a maintenance agreement before converting below-5,000 service requests."))
        wizard = self.env["teim.below5000.convert.wizard"].create({
            "elevator_project_id": self.id,
            "line_ids": [
                (0, 0, {
                    "service_request_id": req.id,
                    "include": True,
                })
                for req in pending
            ],
        })
        return {
            "type": "ir.actions.act_window",
            "name": _("Convert to Maintenance Agreement Quotation"),
            "res_model": "teim.below5000.convert.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_view_service_requests(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Service Requests"),
            "res_model": "teim.service.request",
            "view_mode": "list,form",
            "domain": [("elevator_project_id", "=", self.id)],
        }

    def action_open_unit_handover(self):
        self.ensure_one()
        unit = self.current_unit_id or self.unit_ids[:1]
        if not unit:
            raise UserError(_("Add a lift unit before creating a handover."))
        handover = unit.handover_id
        if not handover:
            handover = self.env["teim.handover"].create({
                "elevator_project_id": self.id,
                "unit_id": unit.id,
            })
        return {
            "type": "ir.actions.act_window",
            "name": _("Handover"),
            "res_model": "teim.handover",
            "res_id": handover.id,
            "view_mode": "form",
            "target": "current",
        }

    def _teim_ensure_installation_project(self):
        for project in self:
            if project.state != "installation" or project.project_id:
                continue
            project._teim_create_installation_project()

    def _teim_add_installation_project(self, key, label, sequence):
        self.ensure_one()
        unit = self.unit_ref or "L1"
        project = self.env["project.project"].create({
            "name": "%s / %s - %s" % (self.name, unit, label),
            "sequence": sequence,
            "partner_id": (self.subcontractor_id or self.partner_id).id,
            "user_id": self.user_id.id,
            "company_id": self.company_id.id,
            "teim_elevator_project_id": self.id,
            "teim_installation_group": key,
            "is_fsm": key in ("mechanical", "electrical"),
        })
        self._teim_ensure_installation_stages(project)
        return project

    def _teim_ensure_missing_installation_projects(self):
        """Add any installation project that an existing elevator does not have yet."""
        for elevator in self:
            if not elevator.installation_project_ids:
                continue
            existing = set(elevator.installation_project_ids.mapped("teim_installation_group"))
            for sequence, (key, label) in enumerate(INSTALLATION_PROJECT_GROUPS, start=1):
                if key in existing:
                    continue
                elevator._teim_add_installation_project(key, label, sequence)

    def action_create_installation_project(self):
        self.ensure_one()
        if self.state != "installation":
            raise UserError(_("Project must be in the Installation stage."))
        self._teim_ensure_installation_project()
        return self.action_view_tasks()

    def _teim_create_installation_project(self):
        self.ensure_one()
        if self.project_id or self.state != "installation":
            return
        if not self.site_location_id:
            self.site_location_id = self._teim_get_or_create_site_location()
        templates = self.env["teim.installation.task.template"].search([], order="sequence")
        projects = {}
        for sequence, (key, label) in enumerate(INSTALLATION_PROJECT_GROUPS, start=1):
            projects[key] = self._teim_add_installation_project(key, label, sequence)
        self.project_id = projects["site"]
        Task = self.env["project.task"]
        units = self.unit_ids or self.env["teim.elevator.unit"]
        if not units:
            self._teim_ensure_units()
            units = self.unit_ids
        for unit in units:
            for tmpl in templates:
                group = self._teim_template_project_group(tmpl)
                Task.create(self._teim_prepare_installation_task_vals(tmpl, projects[group], unit))
        self._generate_checklist_items()
        self._teim_schedule_preparation_letter(projects["site"])

    def _teim_installation_project_units(self, installation):
        """Units that belong on this installation project, including merged unit projects."""
        self.ensure_one()
        name = installation.name or ""
        named = self.unit_ids.filtered(lambda unit: unit.unit_ref and unit.unit_ref in name)
        if named:
            return named
        tasked = installation.task_ids.mapped("teim_unit_id")
        if tasked:
            return tasked
        same_group = self.installation_project_ids.filtered(
            lambda project: project.teim_installation_group == installation.teim_installation_group
        )
        if len(same_group) <= 1:
            return self.unit_ids
        return self.current_unit_id or self.unit_ids[:1]

    def _teim_ensure_missing_installation_tasks(self):
        """Add installation tasks for templates that existing projects do not have yet."""
        Task = self.env["project.task"]
        templates = self.env["teim.installation.task.template"].search([], order="sequence")
        for elevator in self:
            for installation in elevator.installation_project_ids:
                group = installation.teim_installation_group
                if not group:
                    continue
                group_templates = templates.filtered(
                    lambda template, group=group, elevator=elevator: (
                        elevator._teim_template_project_group(template) == group
                    )
                )
                units = elevator._teim_installation_project_units(installation) or [False]
                for unit in units:
                    for template in group_templates:
                        existing = installation.task_ids.filtered(
                            lambda task, template=template, unit=unit: (
                                task.teim_installation_template_id == template
                                and (not unit or not task.teim_unit_id or task.teim_unit_id == unit)
                            )
                        )
                        if existing:
                            continue
                        Task.create(
                            elevator._teim_prepare_installation_task_vals(
                                template, installation, unit or None
                            )
                        )

    def _teim_ensure_unit_installation_tasks(self, units):
        self.ensure_one()
        if not self.installation_project_ids:
            return
        templates = self.env["teim.installation.task.template"].search([], order="sequence")
        projects = {
            project.teim_installation_group: project
            for project in self.installation_project_ids
        }
        Task = self.env["project.task"]
        for unit in units:
            existing = self.installation_project_ids.task_ids.filtered(
                lambda task: task.teim_unit_id == unit
            )
            if existing:
                continue
            for tmpl in templates:
                group = self._teim_template_project_group(tmpl)
                installation = projects.get(group)
                if installation:
                    Task.create(self._teim_prepare_installation_task_vals(tmpl, installation, unit))

    def _teim_template_project_group(self, template):
        self.ensure_one()
        for xmlid, group in INSTALLATION_TEMPLATE_GROUP.items():
            found = self.env.ref(xmlid, raise_if_not_found=False)
            if found and found == template:
                return group
        return "mechanical"

    def _teim_task_assignees(self):
        self.ensure_one()
        users = self.subcontractor_id.user_ids
        return users or self.user_id

    def _teim_ensure_installation_stages(self, project):
        self.ensure_one()
        Stage = self.env["project.task.type"]
        for name, sequence, fold in (
            ("In Progress", 10, False),
            ("Done", 20, True),
            ("Blocked", 30, False),
        ):
            if Stage.search_count([
                ("name", "=", name),
                ("project_ids", "in", project.id),
            ]):
                continue
            Stage.create({
                "name": name,
                "sequence": sequence,
                "fold": fold,
                "project_ids": [(4, project.id)],
            })

    def _teim_installation_stage(self, project, name):
        self.ensure_one()
        self._teim_ensure_installation_stages(project)
        return self.env["project.task.type"].search([
            ("name", "=", name),
            ("project_ids", "in", project.id),
        ], limit=1)

    def _teim_prepare_installation_task_vals(self, template, project, unit=None):
        self.ensure_one()
        unit = unit or self.current_unit_id
        assignees = self._teim_task_assignees()
        testing = self.env.ref(FIRST_COMMISSIONING_XMLID, raise_if_not_found=False)
        commissioning = self.env.ref(SECOND_COMMISSIONING_XMLID, raise_if_not_found=False)
        is_quality_point = template in (testing, commissioning) and template
        handover = self.env.ref(HANDOVER_TEMPLATE_XMLID, raise_if_not_found=False)
        handover_locked = bool(handover and template == handover and not self._teim_final_is_paid())
        if template == testing:
            task_name = _("Mechanical Revision")
        elif template == commissioning:
            task_name = _("Testing & Commissioning")
        else:
            task_name = template.name
        unit_ref = unit.unit_ref if unit else self.unit_ref
        if unit_ref:
            task_name = _("%(task)s — %(unit)s") % {
                "task": task_name,
                "unit": unit_ref,
            }
        if (
            is_quality_point
            or handover_locked
            or self._teim_installation_start_block_message()
            or not self._teim_phase_is_open(project.teim_installation_group)
        ):
            stage_name = "Blocked"
        else:
            stage_name = "In Progress"
        stage = self._teim_installation_stage(project, stage_name)
        vals = {
            "name": task_name,
            "project_id": project.id,
            "sequence": template.sequence,
            "user_ids": [(6, 0, assignees.ids)] if assignees else False,
            "partner_id": (self.subcontractor_id or self.partner_id).id,
            "stage_id": stage.id,
            "teim_elevator_project_id": self.id,
            "teim_unit_id": unit.id if unit else False,
            "teim_installation_template_id": template.id,
            "teim_qc_ready": False,
        }
        if stage_name == "In Progress":
            vals["state"] = "01_in_progress"
        return vals

    def _teim_trigger_quality_checks(self):
        self._teim_trigger_commissioning(
            "mechanical",
            MECHANICAL_WORK_TEMPLATE_XMLIDS,
            FIRST_COMMISSIONING_XMLID,
            _("Mechanical Revision"),
            _("Mechanical Installation is done. Record Pass or Fail."),
        )
        self._teim_trigger_commissioning(
            "electrical",
            ELECTRICAL_WORK_TEMPLATE_XMLIDS,
            SECOND_COMMISSIONING_XMLID,
            _("Testing & Commissioning"),
            _("Electrical Installation is done. Record Pass or Fail."),
        )

    def _teim_trigger_commissioning(self, group, work_xmlids, qc_xmlid, title, ready_note):
        quality_template = self.env.ref(qc_xmlid, raise_if_not_found=False)
        work_templates = self.env["teim.installation.task.template"]
        for xmlid in work_xmlids:
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if template:
                work_templates |= template
        if not quality_template or not work_templates:
            return
        for elevator in self:
            if not elevator._teim_phase_is_open(group):
                continue
            project = elevator.installation_project_ids.filtered(
                lambda item: item.teim_installation_group == group
            )[:1]
            if not project:
                continue
            units = elevator.unit_ids or [False]
            for unit in units:
                work = project.task_ids.filtered(
                    lambda task: task.teim_installation_template_id in work_templates
                    and (not unit or not task.teim_unit_id or task.teim_unit_id == unit)
                )
                if not work or any(not task._teim_task_is_done() for task in work):
                    continue
                qc = project.task_ids.filtered(
                    lambda task: task.teim_installation_template_id == quality_template
                    and (not unit or not task.teim_unit_id or task.teim_unit_id == unit)
                )[:1]
                if qc and qc.teim_preparation_result == "fail":
                    elevator._teim_restart_quality_check(qc, group, title, ready_note)
                    continue
                if qc and (qc.teim_qc_ready or (qc._teim_task_is_done() and qc.teim_preparation_result)):
                    elevator._teim_insert_commissioning_check(qc, group)
                    continue
                if not qc:
                    qc = self.env["project.task"].with_context(teim_skip_qc_gate=True).create(
                        elevator._teim_prepare_installation_task_vals(quality_template, project, unit)
                    )
                elevator._teim_arm_quality_check(qc, project, group, title, ready_note)

    def _teim_insert_commissioning_check(self, task, group):
        self.ensure_one()
        round_key = "first" if group == "mechanical" else "second"
        existing = self.commissioning_certificate_ids.filtered(
            lambda cert: cert.task_id == task or (
                cert.round == round_key
                and (not task.teim_unit_id or not cert.unit_id or cert.unit_id == task.teim_unit_id)
            )
        )[:1]
        if existing:
            if not existing.task_id:
                existing.task_id = task.id
            if task.teim_preparation_result in ("pass", "pass_minor"):
                existing.write({
                    "state": "passed",
                    "test_results_summary": task.teim_preparation_result,
                })
            elif task.teim_preparation_result == "fail":
                existing.write({
                    "state": "failed",
                    "test_results_summary": "fail",
                })
            elif existing.state in ("failed", "re_test") and task.teim_qc_ready:
                existing.write({
                    "state": "re_test",
                    "test_results_summary": False,
                    "iteration": (existing.iteration or 1) + (0 if existing.state == "re_test" else 1),
                })
            return existing
        state = "testing"
        summary = False
        if task.teim_preparation_result in ("pass", "pass_minor"):
            state = "passed"
            summary = task.teim_preparation_result
        elif task.teim_preparation_result == "fail":
            state = "failed"
            summary = "fail"
        return self.env["teim.commissioning.certificate"].sudo().create({
            "elevator_project_id": self.id,
            "round": round_key,
            "task_id": task.id,
            "state": state,
            "test_results_summary": summary,
            "test_date": fields.Date.context_today(self),
            "lift_unit": task.teim_unit_id.unit_ref or self.unit_ref,
            "unit_id": task.teim_unit_id.id,
        })

    def _teim_assign_subcontractor_to_tasks(self):
        self.ensure_one()
        if not self.installation_project_ids or not self.subcontractor_id:
            return
        tasks = self.installation_project_ids.task_ids.filtered(
            lambda task: task.partner_id != self.subcontractor_id
        )
        if not tasks:
            return
        assignees = self._teim_task_assignees()
        tasks.write({
            "partner_id": self.subcontractor_id.id,
            "user_ids": [(6, 0, assignees.ids)] if assignees else False,
        })

    def _teim_get_or_create_site_location(self):
        self.ensure_one()
        Location = self.env["stock.location"]
        loc_name = f"TEIM Site: {self.name}"
        existing = Location.search([
            ("name", "=", loc_name),
            ("company_id", "in", [self.company_id.id, False]),
        ], limit=1)
        if existing:
            return existing.id
        warehouse = self.env["stock.warehouse"].search([
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        parent = warehouse.lot_stock_id
        if not parent:
            parent = Location.search([
                ("usage", "=", "view"),
                ("company_id", "in", [self.company_id.id, False]),
            ], limit=1)
        return Location.create({
            "name": loc_name,
            "usage": "internal",
            "company_id": self.company_id.id,
            "location_id": parent.id if parent else False,
        }).id

    def action_view_pickings(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Stock Transfers"),
            "res_model": "stock.picking",
            "view_mode": "list,form,kanban",
            "domain": [("teim_elevator_project_id", "=", self.id)],
        }

    def action_issue_all_materials_to_site(self):
        self.ensure_one()
        message = self._teim_installation_start_block_message()
        if message:
            raise UserError(message)
        for line in self.bom_line_ids.filtered(lambda l: l.qty_remaining > 0):
            line.action_issue_to_site()
        return self.action_view_pickings()

    def _generate_checklist_items(self):
        self.ensure_one()
        templates = self.env["teim.checklist.template.item"].search([], order="sequence")
        Item = self.env["teim.checklist.item"]
        units = self.unit_ids or [False]
        for unit in units:
            existing = self.checklist_item_ids.filtered(
                lambda item: not unit or not item.unit_id or item.unit_id == unit
            )
            if existing:
                continue
            for tmpl in templates:
                task = self.env["project.task"]
                if tmpl.installation_template_id and self.installation_project_ids:
                    task = self.installation_project_ids.task_ids.filtered(
                        lambda t: t.teim_installation_template_id == tmpl.installation_template_id
                        and (not unit or not t.teim_unit_id or t.teim_unit_id == unit)
                    )[:1]
                Item.create({
                    "elevator_project_id": self.id,
                    "unit_id": unit.id if unit else False,
                    "template_item_id": tmpl.id,
                    "name": tmpl.name,
                    "category": tmpl.category,
                    "sequence": tmpl.sequence,
                    "task_id": task.id if task else False,
                    "test_stage": tmpl.test_stage,
                    "area": tmpl.area,
                    "pass_value": tmpl.pass_value,
                    "is_critical": tmpl.is_critical,
                    "schindler_reference": tmpl.schindler_reference,
                })
