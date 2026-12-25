from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools.float_utils import float_compare

WARRANTY_ALERT_MONTHS = 1
NO_AGREEMENT_MONTHS = 25

UNIT_STATE_SELECTION = [
    ("installation", "Installation"),
    ("testing", "Testing & Commissioning"),
    ("handover", "Handover"),
    ("warranty", "Warranty / Maintenance"),
    ("no_agreement", "No Agreement"),
]


class TeimElevatorUnit(models.Model):
    _name = "teim.elevator.unit"
    _description = "Elevator Unit"
    _order = "unit_index, id"
    _rec_name = "unit_ref"

    project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(
        related="project_id.company_id",
        store=True,
        readonly=True,
    )
    unit_index = fields.Integer(
        string="Unit No.",
        default=1,
        required=True,
        index=True,
    )
    unit_ref = fields.Char(
        string="Lift Unit",
        required=True,
        default="L1",
        index=True,
    )
    site_lift_id = fields.Many2one(
        comodel_name="teim.site.lift",
        string="Site Lift",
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
    location = fields.Char(string="Location")
    serial_no = fields.Char(string="Serial Number", copy=False)
    sale_order_id = fields.Many2one(
        comodel_name="sale.order",
        string="Sales Order",
        ondelete="set null",
        copy=False,
    )
    contract_value = fields.Monetary(
        string="Contract Value",
        currency_field="currency_id",
    )
    mechanical_advance_percent = fields.Float(
        string="Mechanical Advance (%)",
        help="Share of this unit invoiced before mechanical installation. Leave empty to use the project value.",
    )
    electrical_advance_percent = fields.Float(
        string="Electrical Advance (%)",
        help="Share of this unit invoiced before electrical installation. Leave empty to use the project value.",
    )
    currency_id = fields.Many2one(
        related="project_id.currency_id",
        readonly=True,
    )
    state = fields.Selection(
        selection=UNIT_STATE_SELECTION,
        string="Status",
        default="installation",
        required=True,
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
    handover_id = fields.Many2one(
        comodel_name="teim.handover",
        string="Handover",
        copy=False,
    )
    maintenance_equipment_id = fields.Many2one(
        comodel_name="maintenance.equipment",
        string="Equipment",
        copy=False,
        ondelete="set null",
    )
    commission_no = fields.Char(string="Commission No", copy=False)
    end_of_production_date = fields.Date(string="End of Production", copy=False)
    warranty_period = fields.Integer(string="Warranty Period (months)", default=12)
    warranty_start_date = fields.Date(string="Warranty Start")
    warranty_end_date = fields.Date(string="Warranty End")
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
    )
    maintenance_interval_months = fields.Integer(
        string="CPSI Interval (months)",
        default=12,
    )
    next_maintenance_date = fields.Date(string="Next CPSI Date", copy=False)
    cpsi_five_year_date = fields.Date(
        string="CPSI 5 Year Date",
        compute="_compute_cpsi_five_year",
        store=True,
    )
    cpsi_five_year_alert_date = fields.Date(
        string="CPSI 5 Year Alert",
        compute="_compute_cpsi_five_year",
        store=True,
    )
    cpsi_five_year_alert_sent = fields.Boolean(string="CPSI 5 Year Alert Sent", copy=False)
    warranty_alert_date = fields.Date(string="Warranty Alert", copy=False, readonly=True)

    _project_unit_index_uniq = models.Constraint(
        "UNIQUE(project_id, unit_index)",
        "Each lift unit number can appear only once on a project.",
    )

    def _teim_handover_start(self):
        self.ensure_one()
        handover = self.handover_id
        if handover and handover.state == "confirmed" and handover.handover_date:
            return handover.handover_date
        return False

    @api.depends(
        "handover_id.handover_date",
        "handover_id.state",
        "warranty_start_date",
    )
    def _compute_cpsi_five_year(self):
        for unit in self:
            start = unit._teim_handover_start()
            if start:
                due = start + relativedelta(years=5)
                unit.cpsi_five_year_date = due
                unit.cpsi_five_year_alert_date = due - relativedelta(months=WARRANTY_ALERT_MONTHS)
            else:
                unit.cpsi_five_year_date = False
                unit.cpsi_five_year_alert_date = False

    def _teim_schedule_next_cpsi(self):
        for unit in self:
            start = unit._teim_handover_start()
            if not start:
                continue
            interval = unit.maintenance_interval_months or 12
            vals = {}
            if not unit.next_maintenance_date:
                vals["next_maintenance_date"] = start + relativedelta(months=interval)
            if unit.cpsi_status == "not_started":
                vals["cpsi_status"] = "valid"
            if vals:
                unit.write(vals)

    def _teim_roll_cpsi_date(self):
        today = fields.Date.context_today(self)
        for unit in self:
            interval = unit.maintenance_interval_months or 12
            date = unit.next_maintenance_date or unit._teim_handover_start() or today
            while date <= today:
                date = date + relativedelta(months=interval)
            unit.next_maintenance_date = date
            if unit.cpsi_status in ("due", "passed", "failed"):
                unit.cpsi_status = "valid"

    def _teim_mark_cpsi_due(self):
        today = fields.Date.context_today(self)
        for unit in self:
            if unit.next_maintenance_date and unit.next_maintenance_date <= today:
                unit.cpsi_status = "due"

    @api.constrains("mechanical_advance_percent", "electrical_advance_percent")
    def _check_advance_percents(self):
        Settings = self.env["teim.settings"]
        for unit in self:
            if (
                float_compare(unit.mechanical_advance_percent, 0.0, precision_digits=2) <= 0
                and float_compare(unit.electrical_advance_percent, 0.0, precision_digits=2) <= 0
            ):
                continue
            Settings._teim_validate_advance_percents(
                unit.mechanical_advance_percent,
                unit.electrical_advance_percent,
            )

    def _teim_resolved_advance_percents(self):
        self.ensure_one()
        mechanical = self.mechanical_advance_percent
        electrical = self.electrical_advance_percent
        project_mechanical, project_electrical = self.project_id._teim_resolved_advance_percents()
        if float_compare(mechanical, 0.0, precision_digits=2) <= 0:
            mechanical = project_mechanical
        if float_compare(electrical, 0.0, precision_digits=2) <= 0:
            electrical = project_electrical
        return mechanical, electrical

    def _teim_advance_percent(self, milestone):
        self.ensure_one()
        mechanical, electrical = self._teim_resolved_advance_percents()
        return mechanical if milestone == 1 else electrical

    def _teim_advance_base(self):
        self.ensure_one()
        if self.contract_value:
            return self.contract_value
        project = self.project_id
        unit_count = len(project.unit_ids) or 1
        if project.contract_value:
            return project.contract_value / unit_count
        if project.sale_order_id:
            return (project.sale_order_id.amount_untaxed or 0.0) / unit_count
        return 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            project = self.env["teim.elevator.project"].browse(vals.get("project_id"))
            if project:
                if "mechanical_advance_percent" not in vals:
                    vals["mechanical_advance_percent"] = project.mechanical_advance_percent
                if "electrical_advance_percent" not in vals:
                    vals["electrical_advance_percent"] = project.electrical_advance_percent
        return super().create(vals_list)

    @api.depends("unit_ref", "project_id.name")
    def _compute_display_name(self):
        for unit in self:
            unit.display_name = unit.unit_ref or unit.project_id.name
