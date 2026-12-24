from odoo import api, fields, models


class TeimSiteOfferDate(models.Model):
    _name = "teim.site.offer.date"
    _description = "Site Offer Submit Date"
    _order = "offer_date, id"

    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Client Request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    offer_date = fields.Date(string="Offer Submit Date", required=True)
    note = fields.Char(string="Note")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.lead_id._teim_sync_offer_dates()
        return records

    def write(self, vals):
        leads = self.lead_id
        result = super().write(vals)
        (leads | self.lead_id)._teim_sync_offer_dates()
        return result

    def unlink(self):
        leads = self.lead_id
        result = super().unlink()
        leads._teim_sync_offer_dates()
        return result
