from odoo import api, fields, models


class TeimChecklistTemplate(models.Model):
    _name = "teim.checklist.template"
    _description = "Checklist Template"
    _order = "name"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    item_ids = fields.One2many(
        comodel_name="teim.checklist.template.item",
        inverse_name="template_id",
        string="Items",
    )


class TeimChecklistTemplateItem(models.Model):
    _name = "teim.checklist.template.item"
    _description = "Checklist Template Item"
    _order = "sequence, id"

    template_id = fields.Many2one(
        comodel_name="teim.checklist.template",
        string="Template",
        ondelete="cascade",
    )
    name = fields.Char(required=True)
    test_stage = fields.Selection(
        selection=[
            ("mechanical_test", "Mechanical test"),
            ("electrical_test", "Electrical test"),
            ("acceptance_test", "Acceptance test"),
        ],
        string="Test Stage",
    )
    area = fields.Char(string="Area")
    pass_value = fields.Char(string="Pass Value")
    is_critical = fields.Boolean(string="Critical")
    schindler_reference = fields.Char(string="Schindler Reference")
    category = fields.Selection(
        selection=[
            ("mechanical", "Mechanical"),
            ("electrical", "Electrical"),
            ("safety", "Safety"),
        ],
        required=True,
        default="mechanical",
    )
    sequence = fields.Integer(default=10)
    installation_template_id = fields.Many2one(
        comodel_name="teim.installation.task.template",
        string="Installation Phase",
        help="Link checklist items to a specific installation task template.",
    )


class TeimChecklistItem(models.Model):
    _name = "teim.checklist.item"
    _description = "Installation Checklist Item"
    _order = "category, sequence, id"

    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="cascade",
        index=True,
    )
    unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        ondelete="cascade",
        index=True,
    )
    task_id = fields.Many2one(
        comodel_name="project.task",
        string="Installation Task",
        ondelete="set null",
        index=True,
    )
    template_item_id = fields.Many2one(
        comodel_name="teim.checklist.template.item",
        ondelete="set null",
    )
    name = fields.Char(required=True)
    test_stage = fields.Selection(
        selection=[
            ("mechanical_test", "Mechanical test"),
            ("electrical_test", "Electrical test"),
            ("acceptance_test", "Acceptance test"),
        ],
        string="Test Stage",
    )
    area = fields.Char(string="Area")
    pass_value = fields.Char(string="Pass Value")
    is_critical = fields.Boolean(string="Critical")
    schindler_reference = fields.Char(string="Schindler Reference")
    result = fields.Selection(
        selection=[
            ("pass", "Pass"),
            ("fail", "Fail"),
            ("na", "N/A"),
        ],
        string="Result",
    )
    photo_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="teim_checklist_item_photo_rel",
        column1="item_id",
        column2="attachment_id",
        string="Photo",
    )
    category = fields.Selection(
        selection=[
            ("mechanical", "Mechanical"),
            ("electrical", "Electrical"),
            ("safety", "Safety"),
        ],
        required=True,
        default="mechanical",
    )
    sequence = fields.Integer(default=10)
    is_checked = fields.Boolean(string="Checked")
    note = fields.Text(string="Note")
    checked_by_id = fields.Many2one("res.users", string="Checked By", readonly=True)
    checked_date = fields.Datetime(string="Checked Date", readonly=True)

    def write(self, vals):
        if vals.get("result") and "is_checked" not in vals:
            vals = dict(vals)
            vals["is_checked"] = vals["result"] in ("pass", "na")
            vals.setdefault("checked_by_id", self.env.user.id)
            vals.setdefault("checked_date", fields.Datetime.now())
        return super().write(vals)

    def action_check(self):
        for item in self:
            item.write({
                "result": "pass",
                "is_checked": True,
                "checked_by_id": self.env.user.id,
                "checked_date": fields.Datetime.now(),
            })
            item._teim_update_task_progress()

    def action_uncheck(self):
        for item in self:
            item.write({
                "result": False,
                "is_checked": False,
                "checked_by_id": False,
                "checked_date": False,
            })
            item._teim_update_task_progress()

    def _teim_update_task_progress(self):
        for item in self:
            task = item.task_id
            projects = item.elevator_project_id.installation_project_ids
            if not task and projects:
                template = item.template_item_id.installation_template_id
                if template:
                    task = projects.task_ids.filtered(
                        lambda t: t.teim_installation_template_id == template
                    )[:1]
                    if task:
                        item.task_id = task.id
            if task:
                items = task.teim_checklist_item_ids or task.teim_elevator_project_id.checklist_item_ids.filtered(
                    lambda i: i.template_item_id.installation_template_id == task.teim_installation_template_id
                )
                if items:
                    task.teim_progress = 100.0 * len(items.filtered("is_checked")) / len(items)
