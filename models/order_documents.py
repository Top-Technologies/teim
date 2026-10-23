from odoo import fields, models


class TeimOrderDocumentsMixin(models.AbstractModel):
    _name = "teim.order.documents.mixin"
    _description = "Copy order attachments into Documents"

    teim_document_count = fields.Integer(compute="_compute_teim_document_count")

    def _compute_teim_document_count(self):
        grouped = self.env["documents.document"]._read_group(
            [
                ("res_model", "=", self._name),
                ("res_id", "in", self.ids),
                ("type", "!=", "folder"),
            ],
            groupby=["res_id"],
            aggregates=["__count"],
        )
        counts = dict(grouped)
        for record in self:
            record.teim_document_count = counts.get(record.id, 0)

    def _get_document_partner(self):
        return self.partner_id

    def _get_document_owner(self):
        return self.env.user

    def _get_document_vals_access_rights(self):
        return {
            "access_internal": "view",
            "access_via_link": "none",
        }

    def action_view_teim_documents(self):
        self.ensure_one()
        folder = self._get_document_folder()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "documents.document_action_preference"
        )
        action["domain"] = [
            ("res_model", "=", self._name),
            ("res_id", "=", self.id),
        ]
        action["context"] = {
            "default_res_model": self._name,
            "default_res_id": self.id,
            "default_partner_id": self.partner_id.id,
            "default_folder_id": folder.id if folder else False,
            "searchpanel_default_user_folder_id": str(folder.id) if folder else False,
        }
        return action
