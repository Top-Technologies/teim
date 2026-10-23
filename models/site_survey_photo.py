from odoo import fields, models


class TeimSiteSurveyPhoto(models.Model):
    _name = "teim.site.survey.photo"
    _description = "Site Survey Photo"
    _order = "captured_at desc, id desc"

    survey_id = fields.Many2one(
        comodel_name="teim.site.survey",
        string="Site Survey",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(string="Caption")
    attachment_id = fields.Many2one(
        comodel_name="ir.attachment",
        string="Photo",
        required=True,
        ondelete="cascade",
    )
    image = fields.Binary(related="attachment_id.datas", string="Image")
    latitude = fields.Float(string="Latitude", digits=(10, 7))
    longitude = fields.Float(string="Longitude", digits=(10, 7))
    captured_at = fields.Datetime(
        string="Captured At",
        default=fields.Datetime.now,
        required=True,
    )
    captured_by_id = fields.Many2one(
        comodel_name="res.users",
        string="Captured By",
        default=lambda self: self.env.user,
        readonly=True,
    )
