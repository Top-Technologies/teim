{
    "name": "Tana Elevator Installation Management",
    "version": "19.0.2.75.43",
    "category": "Services/Project",
    "summary": "End-to-end elevator installation lifecycle with per-project profitability",
    "description": """
Tana Elevator Installation Management (TEIM)
============================================

Manages elevator projects from installation through warranty:
- Sales Order → one Elevator Project per job, with lift units selected on the project
- Site survey with two-step approval
- Technical design approval gate
- BOM, procurement, stock pipeline, and site issue tracking
- Installation tasks via Project app with timesheet labor costing
- Mobile-friendly installation checklists linked to tasks
- Commissioning certificates and handover packs with Sign integration
- Warranty and service requests (Helpdesk + FSM + stock + accounting)
- Maintenance equipment with serial, site, location, customer, and a 24-month warranty from the end-of-production date
- Monthly preventive maintenance work orders, repeating every 1 month
- Monthly maintenance visits scheduled by territory, with Field Service clock-in, checklist, and clock-out
- Maintenance agreements create a sales quotation for the full term and stay in quotation until confirmed in Sales
- Month-23 alert: 30 days before warranty expiry, the Sales Team Leader receives a CRM activity, a Month 23 Alert tag, and a draft maintenance sales quotation
- Final milestone invoice must be posted and paid before handover
- A failed SIAS / CPSI audit takes the elevator out of service and raises an urgent spare-parts request
- Per-elevator profitability dashboard and PDF reports
    """,
    "author": "Top Technologies System Solutions PLC",
    "website": "https://www.toptechnologies.com",
    "license": "OPL-1",
    "depends": [
        "sale_management",
        "sale_crm",
        "crm",
        "project",
        "stock",
        "purchase_stock",
        "account",
        "hr",
        "hr_timesheet",
        "industry_fsm",
        "helpdesk",
        "mail",
        "sign",
        "documents",
        "maintenance",
        "sale_subscription",
        "web_map",
        "base_geolocalize",
        "workshop_management",
    ],
    "data": [
        "security/teim_security.xml",
        "security/teim_rules.xml",
        "security/ir.model.access.csv",
        "data/teim_sequence_data.xml",
        "data/product_elevator_attribute_data.xml",
        "data/elevator_type_data.xml",
        "data/crm_tag_data.xml",
        "data/installation_task_template_data.xml",
        "data/checklist_template_data.xml",
        "data/documents_folder_data.xml",
        "data/purchase_document_data.xml",
        "data/maintenance_cron.xml",
        "data/maintenance_subscription_data.xml",
        "data/teim_fsm_group.xml",
        "wizard/bom_purchase_wizard_views.xml",
        "wizard/cost_breakdown_quotation_wizard_views.xml",
        "wizard/task_timer_pause_wizard_views.xml",
        "wizard/quality_fail_rework_wizard_views.xml",
        "wizard/spare_return_wizard_views.xml",
        "wizard/below_5000_convert_wizard_views.xml",
        "views/product_template_views.xml",
        "views/sale_order_views.xml",
        "views/order_document_views.xml",
        "views/elevator_project_views.xml",
        "views/maintenance_equipment_views.xml",
        "views/territory_views.xml",
        "views/elevator_type_views.xml",
        "views/teim_settings_views.xml",
        "views/maintenance_agreement_views.xml",
        "views/contract_extension_views.xml",
        "views/warranty_extension_views.xml",
        "views/site_survey_views.xml",
        "views/technical_design_views.xml",
        "views/elevator_bom_views.xml",
        "views/installation_task_views.xml",
        "views/installation_checklist_views.xml",
        "views/commissioning_certificate_views.xml",
        "views/handover_views.xml",
        "views/service_request_views.xml",
        "views/spare_request_views.xml",
        "views/helpdesk_ticket_views.xml",
        "views/project_cost_views.xml",
        "views/dashboard_views.xml",
        "views/crm_lead_views.xml",
        "views/lift_offer_views.xml",
        "views/cost_breakdown_views.xml",
        "views/crm_activity_views.xml",
        "views/maintenance_report_views.xml",
        "views/menus.xml",
        "reports/commissioning_certificate_report.xml",
        "reports/handover_certificate_report.xml",
        "reports/warranty_profitability_reports.xml",
        "reports/sale_order_maintenance_report.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "teim/static/src/scss/teim_dashboard.scss",
            "teim/static/src/js/teim_dashboard.js",
            "teim/static/src/xml/teim_dashboard.xml",
            "teim/static/src/xml/signature_field.xml",
            "teim/static/src/js/site_map_field.js",
            "teim/static/src/js/unit_task_tab.js",
            "teim/static/src/xml/site_map_field.xml",
            "teim/static/src/scss/site_map_field.scss",
            "teim/static/src/scss/cost_breakdown.scss",
        ],
    },
    "installable": True,
    "application": True,
    "auto_install": False,
}
