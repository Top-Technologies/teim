from odoo import api, fields, models


class TeimCrmActivity(models.Model):
    _name = "teim.crm.activity"
    _description = "CRM Opportunity Activity"
    _order = "activity_date desc, id desc"

    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Opportunity",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    activity_date = fields.Date(
        string="Activity Date",
        required=True,
        default=fields.Date.context_today,
    )
    activity_type_id = fields.Many2one(
        comodel_name="mail.activity.type",
        string="Activity Type",
        required=True,
        default=lambda self: self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False),
    )
    summary = fields.Char(string="Summary", required=True)
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Salesperson",
        required=True,
        default=lambda self: self.env.user,
    )
    note = fields.Text(string="Activity Information")
    state = fields.Selection(
        selection=[
            ("planned", "Planned"),
            ("done", "Done"),
        ],
        string="Status",
        default="planned",
        required=True,
    )
    partner_id = fields.Many2one(
        related="lead_id.partner_id",
        store=True,
        string="Customer",
    )
    opportunity_salesperson_id = fields.Many2one(
        related="lead_id.user_id",
        store=True,
        string="Opportunity Salesperson",
    )
    mail_activity_id = fields.Many2one(
        comodel_name="mail.activity",
        string="Scheduled Activity",
        copy=False,
        ondelete="set null",
    )
    company_id = fields.Many2one(
        related="lead_id.company_id",
        store=True,
    )

    @api.onchange("lead_id")
    def _onchange_lead_id(self):
        if self.lead_id.user_id:
            self.user_id = self.lead_id.user_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("user_id") and vals.get("lead_id"):
                lead = self.env["crm.lead"].browse(vals["lead_id"])
                vals["user_id"] = lead.user_id.id or self.env.uid
        records = super().create(vals_list)
        records._teim_schedule_mail_activity()
        return records

    def write(self, vals):
        result = super().write(vals)
        if vals.get("state") == "done":
            self._teim_close_mail_activity()
        elif {"activity_date", "activity_type_id", "summary", "user_id", "note", "state"} & set(vals):
            planned = self.filtered(lambda activity: activity.state == "planned")
            planned._teim_schedule_mail_activity()
        return result

    def unlink(self):
        activities = self.mail_activity_id
        result = super().unlink()
        activities.exists().unlink()
        return result

    def action_mark_done(self):
        self.write({"state": "done"})
        return True

    def _teim_schedule_mail_activity(self):
        Activity = self.env["mail.activity"]
        model_id = self.env["ir.model"]._get_id("crm.lead")
        for activity in self.filtered(lambda item: item.state == "planned" and item.lead_id):
            values = {
                "res_model_id": model_id,
                "res_id": activity.lead_id.id,
                "activity_type_id": activity.activity_type_id.id,
                "summary": activity.summary,
                "note": activity.note or "",
                "date_deadline": activity.activity_date,
                "user_id": activity.user_id.id,
            }
            if activity.mail_activity_id:
                activity.mail_activity_id.write(values)
            else:
                activity.mail_activity_id = Activity.create(values)

    def _teim_close_mail_activity(self):
        for activity in self:
            mail_activity = activity.mail_activity_id
            if mail_activity:
                mail_activity.action_feedback(feedback=activity.note or activity.summary)
                activity.mail_activity_id = False
