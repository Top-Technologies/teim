from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare

from odoo.addons.teim.models.spare_request import SPARE_RETURN_REASONS


class TeimSpareReturnWizard(models.TransientModel):
    _name = "teim.spare.return.wizard"
    _description = "Flag Elevator Spare Parts for Return"

    spare_request_id = fields.Many2one("teim.spare.request", required=True, ondelete="cascade")
    return_mode = fields.Selection(
        [("flag", "Flag for store"), ("unused", "Return unused")],
        default="flag",
        required=True,
    )
    line_ids = fields.One2many("teim.spare.return.wizard.line", "wizard_id")

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        request = self.env["teim.spare.request"].browse(
            res.get("spare_request_id") or self.env.context.get("default_spare_request_id")
        )
        return_mode = self.env.context.get("default_return_mode") or res.get("return_mode") or "flag"
        res["return_mode"] = return_mode
        if request:
            res["spare_request_id"] = request.id
            commands = []
            for line in request.line_ids:
                remaining = line._qty_remaining()
                if float_compare(remaining, 0.0, precision_digits=2) <= 0:
                    continue
                commands.append((0, 0, {
                    "spare_line_id": line.id,
                    "qty_remaining": remaining,
                    "qty": remaining if return_mode == "unused" else 0.0,
                    "reason": "unused" if return_mode == "unused" else "wrong_fit",
                    "request_replacement": return_mode != "unused",
                }))
            res["line_ids"] = commands
        return res

    def _return_vals_list(self):
        self.ensure_one()
        vals_list = []
        for line in self.line_ids:
            if float_compare(line.qty, 0.0, precision_digits=2) <= 0:
                continue
            vals = {
                "spare_line_id": line.spare_line_id.id,
                "qty": line.qty,
                "reason": line.reason,
                "request_replacement": line.request_replacement,
                "notes": line.notes,
            }
            if self.return_mode == "unused":
                vals.update({
                    "reason": "unused",
                    "disposition": "restock",
                    "request_replacement": False,
                })
            vals_list.append(vals)
        return vals_list

    def action_flag(self):
        self.ensure_one()
        vals_list = self._return_vals_list()
        if not vals_list:
            raise UserError(_("Enter a quantity on at least one part."))
        self.spare_request_id.action_flag_returns(vals_list)
        return {"type": "ir.actions.act_window_close"}

    def action_confirm_unused(self):
        self.ensure_one()
        vals_list = self._return_vals_list()
        if not vals_list:
            raise UserError(_("Enter a quantity on at least one part to return."))
        created = self.spare_request_id.action_flag_returns(vals_list)
        self.spare_request_id._process_returns(created)
        return {"type": "ir.actions.act_window_close"}


class TeimSpareReturnWizardLine(models.TransientModel):
    _name = "teim.spare.return.wizard.line"
    _description = "Flag Elevator Spare Parts Line"

    wizard_id = fields.Many2one("teim.spare.return.wizard", required=True, ondelete="cascade")
    spare_line_id = fields.Many2one("teim.spare.request.line", required=True, ondelete="cascade")
    product_id = fields.Many2one(related="spare_line_id.product_id", readonly=True)
    qty_remaining = fields.Float(readonly=True)
    qty = fields.Float(string="Qty to Flag")
    reason = fields.Selection(SPARE_RETURN_REASONS, required=True, default="wrong_fit")
    request_replacement = fields.Boolean(default=True)
    notes = fields.Char()
