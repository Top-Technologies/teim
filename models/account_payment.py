from odoo import api, models
from odoo.exceptions import UserError


class AccountPayment(models.Model):
    _inherit = "account.payment"

    def init(self):
        super().init()
        open_payments = self.search([
            ("move_id", "=", False),
            ("state", "in", ("in_process", "paid")),
        ])
        open_payments._teim_settle_payment()

    @api.model_create_multi
    def create(self, vals_list):
        payments = super().create(vals_list)
        payments._teim_assign_outstanding_account()
        payments.filtered(
            lambda pay: not pay.move_id and pay.state in ("in_process", "paid")
        )._teim_settle_payment()
        return payments

    def action_post(self):
        self._teim_assign_outstanding_account()
        return super().action_post()

    def _teim_assign_outstanding_account(self):
        for payment in self.filtered(lambda pay: not pay.outstanding_account_id):
            account = payment.journal_id.default_account_id
            if not account:
                try:
                    account = payment._get_outstanding_account(payment.payment_type)
                except UserError:
                    account = self.env["account.account"]
            if account:
                payment.outstanding_account_id = account

    def _teim_settle_payment(self):
        for payment in self.filtered(lambda pay: not pay.move_id and pay.state in ("in_process", "paid")):
            payment._teim_assign_outstanding_account()
            if not payment.outstanding_account_id:
                continue
            payment._generate_journal_entry()
            payment.move_id.filtered(lambda move: move.state == "draft").action_post()
            payment._teim_reconcile_linked_invoices()

    def _teim_reconcile_linked_invoices(self):
        domain = [
            ("parent_state", "=", "posted"),
            ("account_type", "in", ("asset_receivable", "liability_payable")),
            ("reconciled", "=", False),
        ]
        for payment in self:
            payment_lines = payment.move_id.line_ids.filtered_domain(domain)
            invoice_lines = payment.invoice_ids.line_ids.filtered_domain(domain)
            for account in payment_lines.account_id:
                (payment_lines + invoice_lines).filtered_domain([
                    ("account_id", "=", account.id),
                    ("reconciled", "=", False),
                ]).reconcile()
