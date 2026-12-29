from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = "project.project"

    teim_elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        ondelete="set null",
        index=True,
    )
    teim_unit_ref = fields.Char(
        related="teim_elevator_project_id.unit_summary",
        string="Lift Units",
        store=True,
    )
    teim_current_unit_id = fields.Many2one(
        related="teim_elevator_project_id.current_unit_id",
        string="Lift Unit",
    )
    teim_installation_group = fields.Selection(
        selection=[
            ("site", "Site preparation"),
            ("mechanical", "Mechanical Installation"),
            ("electrical", "Electrical Installation"),
            ("inspection", "SIAS"),
        ],
        string="Installation Phase",
    )
    teim_document_count = fields.Integer(compute="_compute_teim_document_count")

    @api.depends("documents_folder_id")
    def _compute_teim_document_count(self):
        Document = self.env["documents.document"]
        for project in self:
            if "documents_folder_id" in project._fields and project.documents_folder_id:
                project.teim_document_count = Document.search_count([
                    ("folder_id", "child_of", project.documents_folder_id.id),
                    ("type", "!=", "folder"),
                ])
            else:
                project.teim_document_count = Document.search_count([
                    ("res_model", "=", "project.project"),
                    ("res_id", "=", project.id),
                    ("type", "!=", "folder"),
                ])

    def action_view_tasks(self):
        elevators = self.mapped("teim_elevator_project_id")
        elevators._teim_ensure_missing_installation_tasks()
        elevators._teim_lock_unpaid_phases()
        return super().action_view_tasks()

    def action_view_teim_documents(self):
        self.ensure_one()
        if (
            "documents_folder_id" in self._fields
            and hasattr(self, "action_view_documents_project")
        ):
            if not self.documents_folder_id and hasattr(self, "_create_missing_folders"):
                self._create_missing_folders()
            if self.documents_folder_id:
                return self.action_view_documents_project()
        folder = self.env.ref("teim.document_project_folder", raise_if_not_found=False)
        action = self.env["ir.actions.actions"]._for_xml_id(
            "documents.document_action_preference"
        )
        action["domain"] = [
            ("res_model", "=", "project.project"),
            ("res_id", "=", self.id),
        ]
        action["context"] = {
            "default_res_model": "project.project",
            "default_res_id": self.id,
            "default_partner_id": self.partner_id.id,
            "default_folder_id": folder.id if folder else False,
        }
        return action
