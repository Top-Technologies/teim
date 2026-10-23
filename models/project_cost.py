from odoo import api, fields, models


class TeimProjectCost(models.Model):
    _name = "teim.project.cost"
    _description = "Elevator Project Cost Line"
    _order = "date desc, id desc"

    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(string="Description", required=True)
    category = fields.Selection(
        selection=[
            ("equipment", "Equipment"),
            ("material_import", "Material (Import)"),
            ("material_local", "Material (Local)"),
            ("labor", "Labor"),
            ("engineer", "Engineer"),
            ("transport", "Transport"),
            ("accommodation", "Accommodation"),
            ("subcontractor", "Subcontractor"),
            ("customs", "Customs"),
            ("other", "Other"),
        ],
        string="Category",
        required=True,
        default="other",
    )
    amount = fields.Monetary(
        string="Amount",
        currency_field="currency_id",
        required=True,
    )
    date = fields.Date(string="Date", default=fields.Date.context_today)
    currency_id = fields.Many2one(
        related="elevator_project_id.currency_id",
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related="elevator_project_id.company_id",
        store=True,
        readonly=True,
    )
    analytic_line_id = fields.Many2one(
        comodel_name="account.analytic.line",
        string="Analytic Line",
        ondelete="set null",
        copy=False,
    )
    service_request_id = fields.Many2one(
        comodel_name="teim.service.request",
        string="Service Request",
        ondelete="set null",
    )
    purchase_order_id = fields.Many2one(
        comodel_name="purchase.order",
        string="Purchase Order",
        ondelete="set null",
    )
    account_move_line_id = fields.Many2one(
        comodel_name="account.move.line",
        string="Journal Item",
        ondelete="set null",
        copy=False,
    )
    is_auto_synced = fields.Boolean(
        string="Auto-Synced",
        default=False,
        help="Created automatically from timesheets or posted accounting entries.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if not self.env.context.get("skip_teim_analytic_sync"):
            records._sync_analytic_lines()
        return records

    def write(self, vals):
        res = super().write(vals)
        if (
            not self.env.context.get("skip_teim_analytic_sync")
            and {"amount", "name", "date", "category", "elevator_project_id"} & set(vals)
        ):
            self._sync_analytic_lines()
        return res

    def _sync_analytic_lines(self):
        """Mirror manual cost lines to analytic accounting when an analytic account exists."""
        AnalyticLine = self.env["account.analytic.line"]
        for cost in self.filtered(
            lambda c: not (c.is_auto_synced and c.analytic_line_id)
        ):
            project = cost.elevator_project_id
            if not project.analytic_account_id:
                continue
            vals = {
                "name": cost.name,
                "date": cost.date,
                "amount": -abs(cost.amount),
                "account_id": project.analytic_account_id.id,
                "company_id": cost.company_id.id,
            }
            if cost.analytic_line_id:
                cost.analytic_line_id.with_context(
                    skip_teim_labor_sync=True,
                ).write(vals)
            else:
                cost.analytic_line_id = AnalyticLine.with_context(
                    skip_teim_labor_sync=True,
                ).create(vals).id
