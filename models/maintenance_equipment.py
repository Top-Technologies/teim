from dateutil.relativedelta import relativedelta
from markupsafe import Markup, escape

from odoo import api, fields, models, _

EQUIPMENT_WARRANTY_MONTHS = 24
PREVENTIVE_INTERVAL_MONTHS = 1


class MaintenanceEquipment(models.Model):
    _inherit = "maintenance.equipment"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        ondelete="set null",
        index=True,
        copy=False,
    )
    teim_unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        ondelete="set null",
        index=True,
        copy=False,
    )
    teim_end_of_production_date = fields.Date(
        related="teim_elevator_project_id.end_of_production_date",
        string="End of Production",
        readonly=True,
    )
    warranty_start_date = fields.Date(
        string="Warranty Start Date",
        tracking=True,
        copy=False,
    )
    teim_location = fields.Char(
        string="Floor / Location",
        tracking=True,
        help="Floor, wing, or other location of this elevator within the site.",
    )
    teim_customer_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        tracking=True,
        help="Customer maintained for this elevator. The building owner is used when the project has one.",
    )
    teim_next_preventive_date = fields.Date(
        string="Next Preventive Date",
        copy=False,
        help="Date the next monthly preventive work order is generated.",
    )
    teim_service_status = fields.Selection(
        selection=[
            ("in_service", "In Service"),
            ("out_of_service", "Out of Service"),
        ],
        string="Equipment Status",
        default="in_service",
        required=True,
        tracking=True,
        copy=False,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "warranty_start_date" in vals:
                vals["warranty_date"] = self._teim_warranty_expiration(
                    vals.get("warranty_start_date")
                )
        return super().create(vals_list)

    def write(self, vals):
        if "warranty_start_date" in vals and "warranty_date" not in vals:
            vals = dict(vals)
            vals["warranty_date"] = self._teim_warranty_expiration(
                vals.get("warranty_start_date")
            )
        return super().write(vals)

    @api.model
    def _teim_warranty_expiration(self, start):
        start = fields.Date.to_date(start) if start else False
        if not start:
            return False
        return start + relativedelta(months=EQUIPMENT_WARRANTY_MONTHS)

    def _teim_preventive_allowed(self):
        """Preventive work waits until a maintenance agreement is signed and paid."""
        self.ensure_one()
        project = self.teim_elevator_project_id
        if not project:
            return True
        agreements = project._teim_related_maintenance_agreements().filtered(
            lambda item: item.state in ("received", "suspended", "active")
        )
        if not agreements:
            return True
        return any(item.state == "active" for item in agreements)

    def _teim_ensure_preventive_schedule(self):
        """Open the first monthly preventive work order for new equipment."""
        today = fields.Date.context_today(self)
        for equipment in self.filtered(
            lambda item: item.teim_elevator_project_id
            and not item.teim_next_preventive_date
            and item._teim_preventive_allowed()
        ):
            equipment._teim_create_preventive_request(today)
            equipment.teim_next_preventive_date = today + relativedelta(
                months=PREVENTIVE_INTERVAL_MONTHS
            )

    def _teim_preventive_exists(self, due):
        self.ensure_one()
        due = fields.Date.to_date(due)
        window_end = due + relativedelta(months=PREVENTIVE_INTERVAL_MONTHS)
        schedule_start = fields.Datetime.to_datetime(due)
        schedule_end = fields.Datetime.to_datetime(window_end)
        return bool(self.env["maintenance.request"].sudo().search_count([
            ("equipment_id", "=", self.id),
            ("maintenance_type", "=", "preventive"),
            "|",
            "&", ("request_date", ">=", due), ("request_date", "<", window_end),
            "&", ("schedule_date", ">=", schedule_start), ("schedule_date", "<", schedule_end),
        ]))

    def _teim_maintenance_team(self):
        self.ensure_one()
        Team = self.env["maintenance.team"].sudo()
        team = self.maintenance_team_id
        if team and (not team.company_id or team.company_id == self.company_id):
            return team
        team = self.env.ref("maintenance.equipment_team_maintenance", raise_if_not_found=False)
        if team and (not team.company_id or team.company_id == self.company_id):
            return team
        team = Team.search([
            "|", ("company_id", "=", False), ("company_id", "=", self.company_id.id),
        ], limit=1)
        if team:
            return team
        return Team.create({
            "name": _("Internal Maintenance"),
            "company_id": self.company_id.id,
        })

    def _teim_create_preventive_request(self, due):
        self.ensure_one()
        due = fields.Date.to_date(due)
        project = self.teim_elevator_project_id
        lines = [
            _("Customer: %s") % (self.teim_customer_id.name or ""),
            _("Site: %s") % (self.name or ""),
            _("Location: %s") % (self.teim_location or ""),
            _("Serial Number: %s") % (self.serial_no or ""),
        ]
        team = self._teim_maintenance_team()
        description = Markup("<p>%s</p>") % Markup("<br/>").join(escape(line) for line in lines)
        return self.env["maintenance.request"].sudo().create({
            "name": _("Preventive Maintenance: %s") % (self.display_name or self.name),
            "company_id": self.company_id.id,
            "equipment_id": self.id,
            "maintenance_team_id": team.id,
            "user_id": project.user_id.id if project.user_id else False,
            "maintenance_type": "preventive",
            "recurring_maintenance": True,
            "repeat_interval": PREVENTIVE_INTERVAL_MONTHS,
            "repeat_unit": "month",
            "repeat_type": "forever",
            "request_date": due,
            "schedule_date": fields.Datetime.to_datetime(due),
            "description": description,
        })

    @api.model
    def _cron_create_monthly_preventive(self):
        """Generate one preventive work order per month for each elevator."""
        today = fields.Date.context_today(self)
        equipment = self.sudo().search([
            ("teim_elevator_project_id", "!=", False),
        ]).filtered(lambda item: item._teim_preventive_allowed())
        equipment.filtered(lambda item: not item.teim_next_preventive_date)._teim_ensure_preventive_schedule()
        due_equipment = equipment.filtered(
            lambda item: item.teim_next_preventive_date and item.teim_next_preventive_date <= today
        )
        for item in due_equipment:
            cursor = item.teim_next_preventive_date
            while cursor <= today:
                if not item._teim_preventive_exists(cursor):
                    item._teim_create_preventive_request(cursor)
                cursor = cursor + relativedelta(months=PREVENTIVE_INTERVAL_MONTHS)
            item.teim_next_preventive_date = cursor


class MaintenanceRequest(models.Model):
    _inherit = "maintenance.request"

    def write(self, vals):
        # TEIM creates the next month from the cron. Completing a request must
        # not also clone it, or the same month gets two work orders.
        if (
            self.env.context.get("teim_preventive_write")
            or "stage_id" not in vals
            or "recurring_maintenance" in vals
        ):
            return super().write(vals)
        stage = self.env["maintenance.stage"].browse(vals["stage_id"])
        if not stage.done:
            return super().write(vals)
        cleared = self.filtered(
            lambda request: request.equipment_id.teim_elevator_project_id
            and request.recurring_maintenance
        )
        if not cleared:
            return super().write(vals)
        cleared.with_context(teim_preventive_write=True).write({"recurring_maintenance": False})
        result = super().write(vals)
        cleared.with_context(teim_preventive_write=True).write({"recurring_maintenance": True})
        return result
