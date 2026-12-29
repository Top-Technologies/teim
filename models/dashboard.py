from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

LIFECYCLE = (
    ("installation", "Installation"),
    ("testing", "Testing"),
    ("handover", "Handover"),
    ("warranty", "Warranty"),
    ("no_agreement", "No Agreement"),
)
IN_SERVICE_STATES = ("warranty", "no_agreement")
CLOSED_SERVICE = ("completed", "customer_approved")
OPEN_CERT = ("draft", "testing", "failed", "re_test")
OPEN_PO = ("draft", "sent", "to approve", "purchase")
LABOR_CATEGORIES = ("labor", "engineer")
MATERIAL_CATEGORIES = ("equipment", "material_import", "material_local")
PROJECT_ORDERS = {
    "name": "name asc",
    "name desc": "name desc",
    "customer": "partner_id asc",
    "customer desc": "partner_id desc",
    "state": "state asc",
    "state desc": "state desc",
    "manager": "user_id asc",
    "manager desc": "user_id desc",
    "progress": "installation_progress asc",
    "progress desc": "installation_progress desc",
    "end": "install_end_date asc",
    "end desc": "install_end_date desc",
    "site": "site_name asc",
    "site desc": "site_name desc",
    "warranty_end": "warranty_end_date asc",
    "warranty_end desc": "warranty_end_date desc",
    "cpsi": "next_maintenance_date asc",
    "cpsi desc": "next_maintenance_date desc",
    "contract_end": "maintenance_contract_end_date asc",
    "contract_end desc": "maintenance_contract_end_date desc",
    "units": "unit_count asc",
    "units desc": "unit_count desc",
    "create_date desc": "create_date desc",
}


class TeimElevatorProjectDashboard(models.Model):
    _inherit = "teim.elevator.project"

    @api.model
    def get_teim_dashboard_data(self, date_from=False, date_to=False, company_id=False):
        """Current portfolio plus period trends for the operations dashboard.

        Portfolio counts are the records the user can read right now. The date
        range applies to project creation, warranty start, and service requests
        created in that range. Profitability is returned only for TEIM Management.
        """
        self.check_access("read")
        company_ids, company, date_from, date_to = self._teim_dash_filters(
            date_from, date_to, company_id
        )
        project_domain = [("company_id", "in", company_ids)]
        return {
            "meta": self._teim_dash_meta(company, company_ids, date_from, date_to),
            "kpis": self._teim_dash_kpis(project_domain, company_ids),
            "lifecycle": self._teim_dash_lifecycle(project_domain),
            "units": self._teim_dash_units(project_domain),
            "trends": self._teim_dash_trends(project_domain, date_from, date_to),
            "installation": self._teim_dash_installation(project_domain, company_ids),
            "schedule": self._teim_dash_schedule(project_domain),
            "service": self._teim_dash_service(company_ids, date_from, date_to),
            "maintenance": self._teim_dash_maintenance(project_domain, company_ids, company),
            "finance": self._teim_dash_finance(project_domain, company, date_from, date_to),
            "attention": self._teim_dash_attention(project_domain, company_ids),
        }

    @api.model
    def get_teim_dashboard_projects(
        self, search="", order="create_date desc", offset=0, limit=8, company_id=False,
        stage=False,
    ):
        """Paginated recent projects. Record rules still apply."""
        self.check_access("read")
        company_ids, _company, _date_from, _date_to = self._teim_dash_filters(
            False, False, company_id
        )
        domain = [("company_id", "in", company_ids)]
        if stage in dict(LIFECYCLE):
            domain.append(("unit_ids.state", "=", stage))
        query = (search or "").strip()
        if query:
            domain = [
                "|", "|", "|", "|",
                ("name", "ilike", query),
                ("partner_id.name", "ilike", query),
                ("site_name", "ilike", query),
                ("unit_summary", "ilike", query),
                ("unit_ids.unit_ref", "ilike", query),
            ] + domain
        order = PROJECT_ORDERS.get(order, "create_date desc")
        offset = max(int(offset or 0), 0)
        limit = min(max(int(limit or 8), 1), 50)
        Project = self.env["teim.elevator.project"]
        total = Project.search_count(domain)
        projects = Project.search(domain, order=order, offset=offset, limit=limit)
        labels = dict(LIFECYCLE)
        records = []
        for project in projects:
            units = []
            for unit in project.unit_ids.sorted("unit_index"):
                units.append({
                    "id": unit.id,
                    "ref": unit.unit_ref or "",
                    "state": unit.state,
                    "state_label": labels.get(unit.state, unit.state),
                })
            records.append({
                "id": project.id,
                "name": project.name,
                "customer": project.partner_id.name or "",
                "site": project.site_name or "",
                "state": project.state,
                "state_label": labels.get(project.state, project.state),
                "manager": project.user_id.name or "",
                "progress": round(project.installation_progress or 0.0, 1),
                "end_date": fields.Date.to_string(project.install_end_date) if project.install_end_date else "",
                "warranty_end": fields.Date.to_string(project.warranty_end_date) if project.warranty_end_date else "",
                "next_cpsi": fields.Date.to_string(project.next_maintenance_date) if project.next_maintenance_date else "",
                "maintenance_contract_end": (
                    fields.Date.to_string(project.maintenance_contract_end_date)
                    if project.maintenance_contract_end_date else ""
                ),
                "delayed": bool(project.is_delayed),
                "unit_count": project.unit_count or len(units),
                "unit_summary": project.unit_summary or project.unit_ref or "",
                "units": units,
            })
        return {"records": records, "total": total, "offset": offset, "limit": limit}

    def _teim_dash_filters(self, date_from, date_to, company_id):
        companies = self.env.companies
        if company_id:
            company = companies.filtered(lambda item: item.id == int(company_id))[:1]
            if not company:
                raise AccessError(_("You cannot view that company on the dashboard."))
            company_ids = [company.id]
        else:
            company = self.env.company
            company_ids = companies.ids
        today = fields.Date.context_today(self)
        date_to = fields.Date.to_date(date_to) if date_to else today
        date_from = fields.Date.to_date(date_from) if date_from else date_to - relativedelta(months=6)
        if not date_from or not date_to:
            raise UserError(_("Enter a valid date range."))
        if date_from > date_to:
            date_from, date_to = date_to, date_from
        return company_ids, company, date_from, date_to

    def _teim_dash_meta(self, company, company_ids, date_from, date_to):
        user = self.env.user
        role = "user"
        if user.has_group("teim.teim_group_manager"):
            role = "management"
        elif user.has_group("teim.teim_group_pm"):
            role = "project_manager"
        elif user.has_group("teim.teim_group_senior_inspector"):
            role = "inspector"
        elif user.has_group("teim.teim_group_engineer"):
            role = "engineer"
        elif user.has_group("teim.teim_group_technician"):
            role = "technician"
        elif user.has_group("teim.teim_group_sales"):
            role = "sales"
        return {
            "today": fields.Date.to_string(fields.Date.context_today(self)),
            "date_from": fields.Date.to_string(date_from),
            "date_to": fields.Date.to_string(date_to),
            "company_id": company.id if len(company_ids) == 1 else False,
            "companies": [{"id": item.id, "name": item.name} for item in self.env.companies],
            "user_name": user.name,
            "role": role,
            "can_finance": role == "management",
            "currency": company.currency_id.name,
            "project_list_view_id": self.env.ref(
                "teim.teim_elevator_project_list_dashboard"
            ).id,
            "project_form_view_id": self.env.ref(
                "teim.teim_elevator_project_form_dashboard"
            ).id,
        }

    def _teim_readable(self, model_name):
        try:
            model = self.env[model_name]
        except KeyError:
            return False
        return model.has_access("read")

    def _teim_dash_kpis(self, project_domain, company_ids):
        Project = self.env["teim.elevator.project"]
        today = fields.Date.context_today(self)
        month_start = today.replace(day=1)
        created_month = Project.search_count(project_domain + [
            ("create_date", ">=", fields.Datetime.to_datetime(month_start)),
        ])
        unit_count = 0
        multi_unit = Project.search_count(project_domain + [("unit_count", ">", 1)])
        if self._teim_readable("teim.elevator.unit"):
            unit_count = self.env["teim.elevator.unit"].search_count([
                ("project_id.company_id", "in", self._teim_company_ids(project_domain)),
            ])
        kpis = [{
            "key": "projects",
            "label": "Elevator Projects",
            "value": Project.search_count(project_domain),
            "hint": _("%s created this month", created_month),
            "icon": "fa-building-o",
            "accent": "teal",
            "model": "teim.elevator.project",
            "domain": project_domain,
            "title": _("Elevator Projects"),
        }, {
            "key": "units",
            "label": "Lift Units",
            "value": unit_count,
            "hint": _("%s multi-unit projects", multi_unit),
            "icon": "fa-clone",
            "accent": "blue",
            "model": "teim.elevator.project",
            "domain": project_domain,
            "title": _("Elevator Projects"),
        }, {
            "key": "installation",
            "label": "Active Installations",
            "value": self._teim_unit_stage_count(project_domain, "installation"),
            "hint": _("Units in installation"),
            "icon": "fa-wrench",
            "accent": "blue",
            "model": "teim.elevator.project",
            "domain": project_domain + [("unit_ids.state", "=", "installation")],
            "title": _("Active Installations"),
        }]

        survey_count = design_count = 0
        survey_domain = design_domain = []
        if self._teim_readable("teim.site.survey"):
            survey_domain = [
                ("company_id", "in", company_ids),
                ("state", "=", "submitted"),
            ]
            survey_count = self.env["teim.site.survey"].search_count(survey_domain)
        if self._teim_readable("teim.technical.design"):
            design_domain = [
                ("company_id", "in", company_ids),
                ("state", "=", "submitted"),
            ]
            design_count = self.env["teim.technical.design"].search_count(design_domain)
        if survey_domain or design_domain:
            if design_domain and (not survey_domain or design_count > survey_count):
                model, domain, title = (
                    "teim.technical.design", design_domain, _("Designs Awaiting Approval")
                )
            else:
                model, domain, title = (
                    "teim.site.survey", survey_domain, _("Surveys Awaiting Approval")
                )
            kpis.append({
                "key": "approvals",
                "label": "Pending Approvals",
                "value": survey_count + design_count,
                "hint": _("%s surveys, %s designs", survey_count, design_count),
                "icon": "fa-check-square-o",
                "accent": "amber",
                "model": model,
                "domain": domain,
                "title": title,
            })

        procurement = self._teim_dash_procurement(company_ids)
        if procurement:
            kpis.append(procurement)

        if self._teim_readable("teim.commissioning.certificate"):
            cert_domain = [
                ("company_id", "in", company_ids),
                ("state", "in", list(OPEN_CERT)),
            ]
            kpis.append({
                "key": "commissioning",
                "label": "Pending Commissioning",
                "value": self.env["teim.commissioning.certificate"].search_count(cert_domain),
                "hint": _("Draft, testing, failed, or re-test"),
                "icon": "fa-clipboard",
                "accent": "blue",
                "model": "teim.commissioning.certificate",
                "domain": cert_domain,
                "title": _("Pending Commissioning"),
            })
        else:
            testing_domain = project_domain + [("state", "=", "testing")]
            kpis.append({
                "key": "commissioning",
                "label": "Pending Commissioning",
                "value": Project.search_count(testing_domain),
                "hint": _("Projects in testing"),
                "icon": "fa-clipboard",
                "accent": "blue",
                "model": "teim.elevator.project",
                "domain": testing_domain,
                "title": _("Pending Commissioning"),
            })

        if self._teim_readable("teim.handover"):
            handover_domain = [("company_id", "in", company_ids), ("state", "=", "draft")]
            kpis.append({
                "key": "handover",
                "label": "Handover Pending",
                "value": self.env["teim.handover"].search_count(handover_domain),
                "hint": _("Draft handover records"),
                "icon": "fa-handshake-o",
                "accent": "teal",
                "model": "teim.handover",
                "domain": handover_domain,
                "title": _("Handover Pending"),
            })
        else:
            handover_domain = project_domain + [("state", "=", "handover")]
            kpis.append({
                "key": "handover",
                "label": "Handover Pending",
                "value": Project.search_count(handover_domain),
                "hint": _("Projects in handover"),
                "icon": "fa-handshake-o",
                "accent": "teal",
                "model": "teim.elevator.project",
                "domain": handover_domain,
                "title": _("Handover Pending"),
            })

        if self._teim_readable("teim.service.request"):
            service_domain = [
                ("company_id", "in", company_ids),
                ("state", "not in", list(CLOSED_SERVICE)),
            ]
            kpis.append({
                "key": "service",
                "label": "Active Service Requests",
                "value": self.env["teim.service.request"].search_count(service_domain),
                "hint": _("Not completed or customer approved"),
                "icon": "fa-life-ring",
                "accent": "amber",
                "model": "teim.service.request",
                "domain": service_domain,
                "title": _("Active Service Requests"),
            })

        warranty_domain = project_domain + [("unit_ids.state", "=", "warranty")]
        kpis.append({
            "key": "warranty",
            "label": "Warranty Units",
            "value": self._teim_unit_stage_count(project_domain, "warranty"),
            "hint": _("Units currently in warranty"),
            "icon": "fa-shield",
            "accent": "teal",
            "model": "teim.elevator.project",
            "domain": warranty_domain,
            "title": _("Warranty Units"),
        })
        return kpis

    def _teim_unit_stage_count(self, project_domain, state):
        if not self._teim_readable("teim.elevator.unit"):
            return self.env["teim.elevator.project"].search_count(
                project_domain + [("state", "=", state)]
            )
        return self.env["teim.elevator.unit"].search_count([
            ("project_id.company_id", "in", self._teim_company_ids(project_domain)),
            ("state", "=", state),
        ])

    def _teim_dash_units(self, project_domain):
        labels = dict(LIFECYCLE)
        company_ids = self._teim_company_ids(project_domain)
        stages = []
        total = 0
        counts = {}
        if self._teim_readable("teim.elevator.unit"):
            counts = {
                state: count
                for state, count in self.env["teim.elevator.unit"]._read_group(
                    [("project_id.company_id", "in", company_ids)],
                    ["state"],
                    ["__count"],
                )
            }
            total = sum(counts.values())
        for key, label in LIFECYCLE:
            count = counts.get(key, 0)
            stages.append({
                "key": key,
                "label": labels.get(key, label),
                "count": count,
                "percent": round(100.0 * count / total, 1) if total else 0.0,
                "domain": project_domain + [("unit_ids.state", "=", key)],
            })
        return {
            "total": total,
            "multi_unit_projects": self.env["teim.elevator.project"].search_count(
                project_domain + [("unit_count", ">", 1)]
            ),
            "stages": stages,
        }

    def _teim_dash_procurement(self, company_ids):
        if self._teim_readable("purchase.order"):
            domain = [
                ("company_id", "in", company_ids),
                ("teim_elevator_project_id", "!=", False),
                ("state", "in", list(OPEN_PO)),
            ]
            hint = _("Purchase orders not done or cancelled")
            deliveries = 0
            if self._teim_readable("stock.picking"):
                deliveries = self.env["stock.picking"].search_count([
                    ("company_id", "in", company_ids),
                    ("teim_elevator_project_id", "!=", False),
                    ("state", "not in", ("done", "cancel")),
                ])
                if deliveries:
                    hint = _("%s open deliveries", deliveries)
            return {
                "key": "procurement",
                "label": "Procurement",
                "value": self.env["purchase.order"].search_count(domain),
                "hint": hint,
                "icon": "fa-truck",
                "accent": "slate",
                "model": "purchase.order",
                "domain": domain,
                "title": _("Open Purchase Orders"),
            }
        if self._teim_readable("teim.elevator.bom.line"):
            domain = [
                ("elevator_project_id.company_id", "in", company_ids),
                ("pipeline_stage", "!=", "complete"),
            ]
            return {
                "key": "procurement",
                "label": "Materials",
                "value": self.env["teim.elevator.bom.line"].search_count(domain),
                "hint": _("BOM lines not fully installed"),
                "icon": "fa-cubes",
                "accent": "slate",
                "model": "teim.elevator.bom.line",
                "domain": domain,
                "title": _("Open Materials"),
            }
        return None

    def _teim_dash_lifecycle(self, project_domain):
        Project = self.env["teim.elevator.project"]
        unit_counts = {}
        if self._teim_readable("teim.elevator.unit"):
            unit_counts = {
                state: count
                for state, count in self.env["teim.elevator.unit"]._read_group(
                    [("project_id.company_id", "in", self._teim_company_ids(project_domain))],
                    ["state"],
                    ["__count"],
                )
            }
        delayed = {
            state: count
            for state, count in Project._read_group(
                project_domain + [("is_delayed", "=", True)], ["state"], ["__count"]
            )
        }
        total = sum(unit_counts.values())
        stages = []
        for key, label in LIFECYCLE:
            count = unit_counts.get(key, 0)
            stages.append({
                "key": key,
                "label": label,
                "count": count,
                "delayed": delayed.get(key, 0),
                "percent": round(100.0 * count / total, 1) if total else 0.0,
                "domain": project_domain + [("unit_ids.state", "=", key)],
            })
        return stages

    def _teim_dash_schedule(self, project_domain):
        """One slice per project: delayed, then maintenance coverage, then work in progress."""
        today = fields.Date.context_today(self)
        projects = self.env["teim.elevator.project"].search(project_domain)
        buckets = {key: self.env["teim.elevator.project"] for key in (
            "delayed", "others", "contract", "warranty", "on_time",
        )}
        for project in projects:
            on_contract = bool(
                project.maintenance_contract_start_date
                and project.maintenance_contract_end_date
                and project.maintenance_contract_start_date <= today <= project.maintenance_contract_end_date
            )
            if project.is_delayed:
                buckets["delayed"] |= project
            elif project.under_maintenance_by_others:
                buckets["others"] |= project
            elif on_contract:
                buckets["contract"] |= project
            elif project.state in IN_SERVICE_STATES:
                buckets["warranty"] |= project
            elif project.state in ("installation", "testing", "handover"):
                buckets["on_time"] |= project
        labels = {
            "delayed": _("Delayed"),
            "on_time": _("On time"),
            "contract": _("Active maintenance contract"),
            "others": _("Maintained by others"),
            "warranty": _("In warranty"),
        }
        return [{
            "key": key,
            "label": labels[key],
            "count": len(buckets[key]),
            "model": "teim.elevator.project",
            "domain": [("id", "in", buckets[key].ids)],
        } for key in ("delayed", "on_time", "contract", "others", "warranty")]

    def _teim_expiring_windows(self, project_domain, date_field, title):
        Project = self.env["teim.elevator.project"]
        today = fields.Date.context_today(self)
        windows = []
        for days, previous in ((30, 0), (60, 30), (90, 60)):
            start = today + relativedelta(days=previous)
            end = today + relativedelta(days=days)
            domain = project_domain + [
                (date_field, "!=", False),
                (date_field, "<=", end),
            ]
            if previous:
                domain.append((date_field, ">", start))
                label = _("%s in %s–%s days", title, previous, days)
            else:
                domain.append((date_field, ">=", today))
                label = _("%s in %s days", title, days)
            windows.append({
                "key": str(days),
                "label": label,
                "count": Project.search_count(domain),
                "domain": domain,
                "title": label,
                "model": "teim.elevator.project",
            })
        return windows

    def _teim_month_key(self, value):
        if not value:
            return None
        if isinstance(value, str):
            try:
                value = fields.Date.to_date(value[:10])
            except ValueError:
                return None
        if hasattr(value, "strftime"):
            return value.strftime("%Y-%m")
        return None

    def _teim_month_labels(self, date_from, date_to):
        start = date_from.replace(day=1)
        end = date_to.replace(day=1)
        if (end.year - start.year) * 12 + end.month - start.month > 35:
            start = end - relativedelta(months=35)
        labels = []
        cursor = start
        while cursor <= end:
            labels.append((cursor.strftime("%Y-%m"), cursor.strftime("%b %Y")))
            cursor += relativedelta(months=1)
        return labels

    def _teim_dash_trends(self, project_domain, date_from, date_to):
        Project = self.env["teim.elevator.project"]
        created_start = fields.Datetime.to_datetime(date_from)
        created_end = fields.Datetime.to_datetime(date_to) + relativedelta(days=1)
        created_rows = Project._read_group(
            project_domain + [
                ("create_date", ">=", created_start),
                ("create_date", "<", created_end),
            ],
            ["create_date:month"],
            ["__count"],
        )
        created_map = {self._teim_month_key(period): count for period, count in created_rows}
        completed_map = {}
        completion_available = True
        completed_rows = Project._read_group(
            project_domain + [
                ("warranty_start_date", ">=", date_from),
                ("warranty_start_date", "<=", date_to),
            ],
            ["warranty_start_date:month"],
            ["__count"],
        )
        completed_map = {
            self._teim_month_key(period): count for period, count in completed_rows
        }
        labels = []
        created = []
        completed = []
        for key, label in self._teim_month_labels(date_from, date_to):
            labels.append(label)
            created.append(created_map.get(key, 0))
            completed.append(completed_map.get(key, 0))
        return {
            "labels": labels,
            "created": created,
            "completed": completed,
            "completion_available": completion_available,
            "completion_label": _("Warranty started"),
        }

    def _teim_task_counts(self, domain):
        Task = self.env["project.task"]
        total = Task.search_count(domain)
        completed = Task.search_count(domain + [
            "|", ("state", "=", "1_done"), ("stage_id.name", "=", "Done"),
        ])
        canceled = Task.search_count(domain + [
            ("state", "=", "1_canceled"),
            ("stage_id.name", "!=", "Done"),
        ])
        attention = Task.search_count(domain + [
            ("stage_id.name", "=", "Blocked"),
            ("state", "!=", "1_done"),
        ])
        pending = max(total - completed - canceled, 0)
        active = completed + pending
        return {
            "total": active,
            "completed": completed,
            "pending": pending,
            "attention": attention,
            "percent": round(100.0 * completed / active, 1) if active else 0.0,
        }

    def _teim_dash_installation(self, project_domain, company_ids):
        progress_rows = self.env["teim.elevator.project"]._read_group(
            project_domain, [], ["installation_progress:avg"]
        )
        average = progress_rows[0][0] if progress_rows else 0.0
        material = None
        if self._teim_readable("teim.elevator.bom.line"):
            required, remaining = self.env["teim.elevator.bom.line"]._read_group(
                [("elevator_project_id.company_id", "in", company_ids)],
                [],
                ["qty_required:sum", "qty_remaining:sum"],
            )[0]
            required = required or 0.0
            remaining = remaining or 0.0
            material = round(100.0 * (required - remaining) / required, 1) if required else 0.0
        groups = []
        if self._teim_readable("project.task"):
            company_domain = [("project_id.teim_elevator_project_id.company_id", "in", company_ids)]
            qc_ids = []
            for xmlid in (
                "teim.teim_install_task_testing",
                "teim.teim_install_task_commissioning",
            ):
                template = self.env.ref(xmlid, raise_if_not_found=False)
                if template:
                    qc_ids.append(template.id)
            phases = (
                ("site", _("Site Preparation"), "site"),
                ("mechanical", _("Mechanical Installation"), "mechanical"),
                ("electrical", _("Electrical Installation"), "electrical"),
                ("inspection", _("SIAS"), "inspection"),
            )
            for key, label, group in phases:
                domain = company_domain + [("project_id.teim_installation_group", "=", group)]
                if qc_ids:
                    domain.append(("teim_installation_template_id", "not in", qc_ids))
                groups.append(self._teim_group_payload(key, label, "project.task", domain))
            for key, label, xmlid in (
                ("testing", _("Mechanical Revision"), "teim.teim_install_task_testing"),
                ("commissioning", _("Testing & Commissioning"), "teim.teim_install_task_commissioning"),
            ):
                template = self.env.ref(xmlid, raise_if_not_found=False)
                if not template:
                    continue
                domain = company_domain + [("teim_installation_template_id", "=", template.id)]
                groups.append(self._teim_group_payload(key, label, "project.task", domain))
        if self._teim_readable("teim.handover"):
            domain = [("company_id", "in", company_ids)]
            Handover = self.env["teim.handover"]
            total = Handover.search_count(domain)
            completed = Handover.search_count(domain + [("state", "=", "confirmed")])
            pending = Handover.search_count(domain + [("state", "=", "draft")])
            groups.append({
                "key": "handover",
                "label": _("Handover"),
                "total": total,
                "completed": completed,
                "pending": pending,
                "attention": pending,
                "percent": round(100.0 * completed / total, 1) if total else 0.0,
                "model": "teim.handover",
                "domain": domain,
            })
        return {
            "average_progress": round(average or 0.0, 1),
            "material_availability": material,
            "groups": groups,
        }

    def _teim_group_payload(self, key, label, model, domain):
        counts = self._teim_task_counts(domain)
        counts.update({
            "key": key,
            "label": label,
            "model": model,
            "domain": domain,
        })
        return counts

    def _teim_dash_service(self, company_ids, date_from, date_to):
        if not self._teim_readable("teim.service.request"):
            return None
        Service = self.env["teim.service.request"]
        start = fields.Datetime.to_datetime(date_from)
        end = fields.Datetime.to_datetime(date_to) + relativedelta(days=1)
        domain = [
            ("company_id", "in", company_ids),
            ("create_date", ">=", start),
            ("create_date", "<", end),
        ]
        labels = dict(Service._fields["state"]._description_selection(Service.env))
        type_labels = dict(Service._fields["request_type"]._description_selection(Service.env))
        by_state = [{
            "key": state or "unset",
            "label": labels.get(state, _("Unset")),
            "count": count,
            "model": "teim.service.request",
            "domain": domain + [("state", "=", state)],
        } for state, count in Service._read_group(domain, ["state"], ["__count"])]
        by_type = [{
            "key": request_type or "unset",
            "label": type_labels.get(request_type, _("Unset")),
            "count": count,
            "model": "teim.service.request",
            "domain": domain + [("request_type", "=", request_type)],
        } for request_type, count in Service._read_group(domain, ["request_type"], ["__count"])]
        open_requests = Service.search([
            ("company_id", "in", company_ids),
            ("state", "not in", list(CLOSED_SERVICE)),
        ], order="create_date desc", limit=30)
        requests = []
        for req in open_requests:
            requested = fields.Datetime.context_timestamp(self, req.create_date)
            urgent = bool(req.source_inspection_id) or req.cpsi_result == "fail"
            requests.append({
                "id": req.id,
                "name": req.name,
                "project": req.elevator_project_id.name or "",
                "type": type_labels.get(req.request_type, req.request_type or ""),
                "status": labels.get(req.state, req.state or ""),
                "requested": fields.Date.to_string(requested.date()),
                "requester": req.create_uid.name or "",
                "urgent": urgent,
            })
        requests.sort(key=lambda row: 0 if row["urgent"] else 1)
        return {"by_state": by_state, "by_type": by_type, "requests": requests[:12]}

    def _teim_active_contract_domain(self, project_domain):
        today = fields.Date.context_today(self)
        return project_domain + [
            ("maintenance_contract_start_date", "!=", False),
            ("maintenance_contract_end_date", "!=", False),
            ("maintenance_contract_start_date", "<=", today),
            ("maintenance_contract_end_date", ">=", today),
        ]

    def _teim_dash_maintenance(self, project_domain, company_ids, company):
        Project = self.env["teim.elevator.project"]
        today = fields.Date.context_today(self)
        expiring = self._teim_expiring_windows(
            project_domain, "warranty_end_date", _("Warranty ending")
        )
        contract_expiring = self._teim_expiring_windows(
            project_domain, "maintenance_contract_end_date", _("Contract ending")
        )
        active_domain = self._teim_active_contract_domain(project_domain)
        others_domain = project_domain + [("under_maintenance_by_others", "=", True)]
        contract_value = 0.0
        for currency, amount in Project._read_group(
            active_domain, ["currency_id"], ["contract_value:sum"]
        ):
            contract_value += self._teim_convert(amount, currency, company, today)
        report_view = self.env.ref("teim.teim_maintenance_report_list", raise_if_not_found=False)
        cards = []
        if self._teim_readable("teim.service.request"):
            Service = self.env["teim.service.request"]
            base = [("company_id", "in", company_ids)]
            open_domain = base + [("state", "not in", list(CLOSED_SERVICE))]
            definitions = (
                ("new", _("New"), base + [("state", "=", "new")]),
                ("assigned", _("Assigned"), base + [("state", "=", "assigned")]),
                ("scheduled", _("Visits Scheduled"), base + [("state", "=", "visit_scheduled")]),
                ("repair", _("Open Repairs"), open_domain + [("request_type", "in", ("repair", "callback")), ("source_inspection_id", "=", False)]),
                ("inspection", _("Open Inspections"), open_domain + [("request_type", "=", "inspection")]),
                ("forced", _("Forced Repairs"), open_domain + [("source_inspection_id", "!=", False)]),
            )
            for key, label, domain in definitions:
                cards.append({
                    "key": key,
                    "label": label,
                    "value": Service.search_count(domain),
                    "model": "teim.service.request",
                    "domain": domain,
                    "title": label,
                })
        if self._teim_readable("project.task"):
            monthly_domain = [
                ("teim_is_monthly_service", "=", True),
                ("state", "not in", ("1_done", "1_canceled")),
            ]
            cards.append({
                "key": "monthly",
                "label": _("Monthly Service"),
                "value": self.env["project.task"].search_count(monthly_domain),
                "model": "project.task",
                "domain": monthly_domain,
                "title": _("Monthly Service"),
            })
        cpsi_domain = project_domain + [
            ("state", "in", list(IN_SERVICE_STATES)),
            ("next_maintenance_date", "!=", False),
            ("next_maintenance_date", "<=", today),
        ]
        return {
            "warranty_projects": self._teim_unit_stage_count(project_domain, "warranty"),
            "warranty_expiring": expiring,
            "cpsi_due": Project.search_count(cpsi_domain),
            "cpsi_domain": cpsi_domain,
            "active_contracts": Project.search_count(active_domain),
            "active_contract_domain": active_domain,
            "active_contract_value": self._teim_money(contract_value, company),
            "contract_expiring": contract_expiring,
            "maintained_by_others": Project.search_count(others_domain),
            "others_domain": others_domain,
            "view_id": report_view.id if report_view else False,
            "cards": cards,
        }

    def _teim_convert(self, amount, currency, company, on_date):
        amount = amount or 0.0
        target = company.currency_id
        if not currency or currency == target:
            return amount
        return currency._convert(amount, target, company, on_date)

    def _teim_money(self, amount, company):
        return formatLang(self.env, amount or 0.0, currency_obj=company.currency_id)

    def _teim_dash_finance(self, project_domain, company, date_from, date_to):
        if not self.env.user.has_group("teim.teim_group_manager"):
            return None
        if not self._teim_readable("teim.project.cost"):
            return None
        Project = self.env["teim.elevator.project"]
        today = fields.Date.context_today(self)
        portfolio = {
            "contract": 0.0,
            "invoiced": 0.0,
            "cost": 0.0,
            "profit": 0.0,
        }
        for currency, contract, invoiced, cost, profit in Project._read_group(
            project_domain,
            ["currency_id"],
            ["contract_value:sum", "invoiced_revenue:sum", "total_cost:sum", "actual_profit:sum"],
        ):
            portfolio["contract"] += self._teim_convert(contract, currency, company, today)
            portfolio["invoiced"] += self._teim_convert(invoiced, currency, company, today)
            portfolio["cost"] += self._teim_convert(cost, currency, company, today)
            portfolio["profit"] += self._teim_convert(profit, currency, company, today)
        revenue = portfolio["invoiced"] or portfolio["contract"]
        margin = round(100.0 * portfolio["profit"] / revenue, 1) if revenue else 0.0

        Cost = self.env["teim.project.cost"]
        labor = material = other = period_cost = 0.0
        company_ids = self._teim_company_ids(project_domain)
        for currency, category, amount in Cost._read_group(
            [("company_id", "in", company_ids)],
            ["currency_id", "category"],
            ["amount:sum"],
        ):
            value = self._teim_convert(amount, currency, company, today)
            if category in LABOR_CATEGORIES:
                labor += value
            elif category in MATERIAL_CATEGORIES:
                material += value
            else:
                other += value
        for currency, amount in Cost._read_group(
            [
                ("company_id", "in", company_ids),
                ("date", ">=", date_from),
                ("date", "<=", date_to),
            ],
            ["currency_id"],
            ["amount:sum"],
        ):
            period_cost += self._teim_convert(amount, currency, company, today)

        managers = []
        stats = {}
        for user, state, delayed, currency, count, profit in Project._read_group(
            project_domain + [("user_id", "!=", False)],
            ["user_id", "state", "is_delayed", "currency_id"],
            ["__count", "actual_profit:sum"],
        ):
            if not user:
                continue
            bucket = stats.setdefault(user.id, {
                "name": user.name,
                "projects": 0,
                "on_time": 0,
                "profit": 0.0,
            })
            bucket["projects"] += count
            bucket["profit"] += self._teim_convert(profit, currency, company, today)
            if state in ("handover", "warranty") and not delayed:
                bucket["on_time"] += count
        for bucket in stats.values():
            managers.append({
                "name": bucket["name"],
                "projects": bucket["projects"],
                "on_time_rate": round(
                    100.0 * bucket["on_time"] / bucket["projects"], 1
                ) if bucket["projects"] else 0.0,
                "profit": self._teim_money(bucket["profit"], company),
                "profit_raw": bucket["profit"],
            })
        managers.sort(key=lambda item: item["profit_raw"], reverse=True)
        for row in managers:
            row.pop("profit_raw", None)
        return {
            "currency": company.currency_id.name,
            "contract": self._teim_money(portfolio["contract"], company),
            "invoiced": self._teim_money(portfolio["invoiced"], company),
            "cost": self._teim_money(portfolio["cost"], company),
            "profit": self._teim_money(portfolio["profit"], company),
            "labor": self._teim_money(labor, company),
            "material": self._teim_money(material, company),
            "other": self._teim_money(other, company),
            "period_cost": self._teim_money(period_cost, company),
            "margin": margin,
            "contract_raw": portfolio["contract"],
            "invoiced_raw": portfolio["invoiced"],
            "cost_raw": portfolio["cost"],
            "profit_raw": portfolio["profit"],
            "labor_raw": labor,
            "material_raw": material,
            "period_cost_raw": period_cost,
            "managers": managers[:5],
        }

    def _teim_company_ids(self, project_domain):
        for leaf in project_domain:
            if isinstance(leaf, (list, tuple)) and leaf[0] == "company_id" and leaf[1] == "in":
                return list(leaf[2])
        return self.env.companies.ids

    def _teim_dash_attention(self, project_domain, company_ids):
        items = []
        Project = self.env["teim.elevator.project"]
        labels = dict(LIFECYCLE)
        delayed = Project.search(
            project_domain + [("is_delayed", "=", True)],
            order="install_end_date asc",
            limit=6,
        )
        for project in delayed:
            items.append(self._teim_attention_item(
                key=f"project-{project.id}",
                title=_("Installation past the planned end date"),
                reference=project.name,
                project=project.site_name or project.partner_id.name or "",
                status=labels.get(project.state, project.state),
                owner=project.user_id.name or "",
                deadline=project.install_end_date,
                overdue=True,
                urgency=0,
                model="teim.elevator.project",
                res_id=project.id,
            ))
        today = fields.Date.context_today(self)
        ended = Project.search(project_domain + [
            ("state", "in", list(IN_SERVICE_STATES)),
            ("warranty_end_date", "!=", False),
            ("warranty_end_date", "<", today),
        ], order="warranty_end_date asc", limit=4)
        for project in ended:
            items.append(self._teim_attention_item(
                key=f"warranty-{project.id}",
                title=_("Warranty end date has passed"),
                reference=project.name,
                project=project.partner_id.name or "",
                status=_("Warranty"),
                owner=project.user_id.name or "",
                deadline=project.warranty_end_date,
                overdue=True,
                urgency=1,
                model="teim.elevator.project",
                res_id=project.id,
            ))
        due = Project.search(project_domain + [
            ("state", "in", list(IN_SERVICE_STATES)),
            ("next_maintenance_date", "!=", False),
            ("next_maintenance_date", "<=", today),
        ], order="next_maintenance_date asc", limit=4)
        for project in due:
            items.append(self._teim_attention_item(
                key=f"cpsi-{project.id}",
                title=_("CPSI inspection date is due"),
                reference=project.name,
                project=project.partner_id.name or "",
                status=_("Warranty"),
                owner=project.user_id.name or "",
                deadline=project.next_maintenance_date,
                overdue=True,
                urgency=1,
                model="teim.elevator.project",
                res_id=project.id,
            ))
        contracts_ended = Project.search(project_domain + [
            ("maintenance_contract_end_date", "!=", False),
            ("maintenance_contract_end_date", "<", today),
            ("under_maintenance_by_others", "=", False),
        ], order="maintenance_contract_end_date asc", limit=4)
        for project in contracts_ended:
            items.append(self._teim_attention_item(
                key=f"contract-{project.id}",
                title=_("Maintenance contract has ended"),
                reference=project.name,
                project=project.site_name or project.partner_id.name or "",
                status=_("Maintenance"),
                owner=project.user_id.name or "",
                deadline=project.maintenance_contract_end_date,
                overdue=True,
                urgency=1,
                model="teim.elevator.project",
                res_id=project.id,
            ))
        missing_contract = Project.search(project_domain + [
            ("state", "in", list(IN_SERVICE_STATES)),
            "|",
            ("maintenance_contract_start_date", "=", False),
            ("maintenance_contract_end_date", "=", False),
        ], limit=4)
        for project in missing_contract:
            items.append(self._teim_attention_item(
                key=f"contract-missing-{project.id}",
                title=_("Warranty project has no maintenance contract dates"),
                reference=project.name,
                project=project.site_name or project.partner_id.name or "",
                status=_("Warranty"),
                owner=project.user_id.name or "",
                deadline=False,
                overdue=False,
                urgency=2,
                model="teim.elevator.project",
                res_id=project.id,
            ))
        if self._teim_readable("teim.site.survey"):
            surveys = self.env["teim.site.survey"].search([
                ("company_id", "in", company_ids),
                ("state", "=", "submitted"),
            ], limit=4)
            Survey = self.env["teim.site.survey"]
            survey_labels = dict(Survey._fields["state"]._description_selection(Survey.env))
            for survey in surveys:
                items.append(self._teim_attention_item(
                    key=f"survey-{survey.id}",
                    title=_("Site survey awaiting approval"),
                    reference=survey.name,
                    project=survey.elevator_project_id.name or "",
                    status=survey_labels.get(survey.state, survey.state),
                    owner=survey.pm_approver_id.name or "",
                    deadline=False,
                    overdue=False,
                    urgency=2,
                    model="teim.site.survey",
                    res_id=survey.id,
                ))
        if self._teim_readable("teim.technical.design"):
            designs = self.env["teim.technical.design"].search([
                ("company_id", "in", company_ids),
                ("state", "=", "submitted"),
            ], limit=4)
            for design in designs:
                items.append(self._teim_attention_item(
                    key=f"design-{design.id}",
                    title=_("Technical design awaiting approval"),
                    reference=design.name,
                    project=design.elevator_project_id.name or "",
                    status=_("Submitted"),
                    owner=design.engineer_id.name or "",
                    deadline=False,
                    overdue=False,
                    urgency=2,
                    model="teim.technical.design",
                    res_id=design.id,
                ))
        if self._teim_readable("teim.commissioning.certificate"):
            certificates = self.env["teim.commissioning.certificate"].search([
                ("company_id", "in", company_ids),
                ("state", "in", ("failed", "re_test", "testing")),
            ], order="state asc, id desc", limit=4)
            Certificate = self.env["teim.commissioning.certificate"]
            cert_labels = dict(Certificate._fields["state"]._description_selection(Certificate.env))
            for certificate in certificates:
                items.append(self._teim_attention_item(
                    key=f"cert-{certificate.id}",
                    title=_("Commissioning needs a result"),
                    reference=certificate.name,
                    project=certificate.elevator_project_id.name or "",
                    status=cert_labels.get(certificate.state, certificate.state),
                    owner=certificate.engineer_id.name or "",
                    deadline=certificate.test_date,
                    overdue=certificate.state == "failed",
                    urgency=1 if certificate.state == "failed" else 3,
                    model="teim.commissioning.certificate",
                    res_id=certificate.id,
                ))
        if self._teim_readable("teim.handover"):
            handovers = self.env["teim.handover"].search([
                ("company_id", "in", company_ids),
                ("state", "=", "draft"),
            ], limit=4)
            for handover in handovers:
                items.append(self._teim_attention_item(
                    key=f"handover-{handover.id}",
                    title=_("Handover is still a draft"),
                    reference=handover.name,
                    project=handover.elevator_project_id.name or "",
                    status=_("Draft"),
                    owner=handover.elevator_project_id.user_id.name or "",
                    deadline=handover.handover_date,
                    overdue=False,
                    urgency=3,
                    model="teim.handover",
                    res_id=handover.id,
                ))
        if self._teim_readable("teim.service.request"):
            forced = self.env["teim.service.request"].search([
                ("company_id", "in", company_ids),
                ("source_inspection_id", "!=", False),
                ("state", "not in", list(CLOSED_SERVICE)),
            ], limit=4)
            for request in forced:
                items.append(self._teim_attention_item(
                    key=f"repair-{request.id}",
                    title=_("Forced repair after a failed inspection"),
                    reference=request.name,
                    project=request.elevator_project_id.name or "",
                    status=dict(request._fields["state"]._description_selection(request.env)).get(request.state, request.state),
                    owner=request.assigned_user_id.name or "",
                    deadline=False,
                    overdue=False,
                    urgency=1,
                    model="teim.service.request",
                    res_id=request.id,
                ))
        items.sort(key=lambda item: (
            0 if item["overdue"] else 1,
            item["urgency"],
            item["deadline"] or "9999-99-99",
        ))
        return items[:12]

    def _teim_attention_item(self, key, title, reference, project, status, owner, deadline, overdue, urgency, model, res_id, domain=None):
        return {
            "key": key,
            "title": title,
            "reference": reference,
            "project": project,
            "status": status,
            "owner": owner,
            "deadline": fields.Date.to_string(deadline) if deadline else "",
            "overdue": bool(overdue),
            "urgency": urgency,
            "model": model,
            "res_id": res_id or False,
            "domain": domain or [],
        }
