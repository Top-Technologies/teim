from odoo import api, fields, models, _


class AccountMove(models.Model):
    _inherit = "account.move"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        index=True,
        ondelete="set null",
    )
    teim_advance_milestone = fields.Integer(
        string="Advance Milestone",
        copy=False,
        help="1 is the mechanical advance. 2 is the electrical advance. 3 is the final invoice.",
    )

    def _post(self, soft=True):
        res = super()._post(soft=soft)
        self._teim_sync_project_costs_from_moves()
        self._teim_sync_revenue_from_invoices()
        return res

    def _invoice_paid_hook(self):
        res = super()._invoice_paid_hook()
        orders = self.invoice_line_ids.sale_line_ids.order_id
        orders.filtered("teim_maintenance_agreement_id")._teim_apply_maintenance_gate()
        return res

    def _teim_sync_project_costs_from_moves(self):
        Cost = self.env["teim.project.cost"]
        for move in self.filtered(lambda m: m.move_type in ("in_invoice", "in_refund", "entry")):
            for line in move.invoice_line_ids:
                project = line._teim_get_elevator_project()
                if not project or not line.price_subtotal:
                    continue
                category = line._teim_cost_category()
                existing = Cost.search([
                    ("account_move_line_id", "=", line.id),
                ], limit=1)
                amount = abs(line.price_subtotal)
                if move.move_type == "in_refund":
                    amount = -amount
                vals = {
                    "elevator_project_id": project.id,
                    "name": line.name or line.product_id.display_name,
                    "category": category,
                    "amount": amount,
                    "date": move.invoice_date or fields.Date.context_today(self),
                    "account_move_line_id": line.id,
                    "is_auto_synced": True,
                }
                if existing:
                    existing.write(vals)
                else:
                    Cost.create(vals)

    def _teim_sync_revenue_from_invoices(self):
        for move in self.filtered(lambda m: m.move_type == "out_invoice" and m.state == "posted"):
            for line in move.invoice_line_ids:
                project = line._teim_get_elevator_project()
                if project:
                    project._teim_recompute_invoiced_revenue()


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _teim_get_elevator_project(self):
        self.ensure_one()
        if self.move_id.teim_elevator_project_id:
            return self.move_id.teim_elevator_project_id
        if self.analytic_distribution:
            account_ids = []
            for key in self.analytic_distribution:
                account_ids.extend([int(x) for x in key.split(",") if x])
            if account_ids:
                project = self.env["teim.elevator.project"].search([
                    ("analytic_account_id", "in", account_ids),
                ], limit=1)
                if project:
                    return project
        if self.purchase_line_id and self.purchase_line_id.order_id.teim_elevator_project_id:
            return self.purchase_line_id.order_id.teim_elevator_project_id
        return self.env["teim.elevator.project"]

    def _teim_cost_category(self):
        self.ensure_one()
        product = self.product_id
        if not product:
            return "other"
        name = (product.categ_id.name or "").lower()
        if "import" in name:
            return "material_import"
        if product.type == "product":
            return "material_local"
        if product.type == "service":
            return "subcontractor"
        return "other"
