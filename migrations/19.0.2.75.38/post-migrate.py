from odoo import SUPERUSER_ID, api


LEAD_TO_LIFT = (
    ("site_shaft_width", "shaft_width"),
    ("site_shaft_depth", "shaft_depth"),
    ("site_pit_depth", "pit_depth"),
    ("site_overhead_height", "overhead_height"),
    ("site_machine_room_available", "machine_room_available"),
    ("site_power_supply", "power_supply"),
    ("site_door_opening_width", "door_opening_width"),
    ("site_door_opening_height", "door_opening_height"),
    ("site_floor_levels", "floor_levels"),
    ("site_structural_requirements", "structural_requirements"),
    ("site_customer_requirements", "customer_requirements"),
    ("site_problems_constraints", "problems_constraints"),
    ("site_required_modifications", "required_modifications"),
    ("site_elevator_category", "elevator_category"),
    ("site_arrangement", "arrangement"),
    ("site_shaft_construction", "shaft_construction"),
    ("site_shaft_front", "shaft_front"),
    ("site_shaft_divider", "shaft_divider"),
    ("site_door_side", "door_side"),
    ("tech_elevator_type", "tech_elevator_type"),
    ("tech_brand", "tech_brand"),
    ("tech_model", "tech_model"),
    ("tech_capacity_kg", "tech_capacity_kg"),
    ("tech_capacity_persons", "tech_capacity_persons"),
    ("tech_floors", "tech_floors"),
    ("tech_stops", "tech_stops"),
    ("tech_speed_ms", "tech_speed_ms"),
    ("tech_drive_type", "tech_drive_type"),
    ("tech_door_type", "tech_door_type"),
    ("tech_landing_doors", "tech_landing_doors"),
    ("tech_shaft_width", "tech_shaft_width"),
    ("tech_shaft_depth", "tech_shaft_depth"),
    ("tech_cabin_width", "tech_cabin_width"),
    ("tech_cabin_depth", "tech_cabin_depth"),
    ("tech_cabin_height", "tech_cabin_height"),
)


def _column_exists(cr, table, column):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = %s
           AND column_name = %s
        """,
        (table, column),
    )
    return bool(cr.fetchone())


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Lead = env["crm.lead"]
    leads = Lead.search([("is_elevator_crm", "=", True)])
    leads._teim_ensure_site_lifts()
    leads._teim_ensure_current_site_lift()

    lead_columns = [
        column for column, _lift in LEAD_TO_LIFT
        if _column_exists(cr, "teim_lead_unit_backup", column)
    ]
    if lead_columns:
        cr.execute(
            "SELECT id, %s FROM teim_lead_unit_backup" % ", ".join(lead_columns)
        )
        rows = cr.dictfetchall()
        lifts_by_lead = {}
        for lift in env["teim.site.lift"].search([]):
            lifts_by_lead.setdefault(lift.lead_id.id, env["teim.site.lift"])
            lifts_by_lead[lift.lead_id.id] |= lift
        mapping = dict(LEAD_TO_LIFT)
        for row in rows:
            for lift in lifts_by_lead.get(row["id"], env["teim.site.lift"]):
                write_vals = {}
                for lead_column in lead_columns:
                    lift_field = mapping[lead_column]
                    if lift_field not in lift._fields:
                        continue
                    value = row.get(lead_column)
                    if lift[lift_field] or value in (False, None, ""):
                        continue
                    write_vals[lift_field] = value
                if write_vals:
                    lift.write(write_vals)

    Certificate = env["teim.commissioning.certificate"]
    for cert in Certificate.search([("unit_id", "=", False)]):
        unit = cert.elevator_project_id.unit_ids.filtered(
            lambda item: item.unit_ref and item.unit_ref == cert.lift_unit
        )[:1] or cert.elevator_project_id.unit_ids[:1]
        if unit:
            cert.unit_id = unit.id
            if not cert.lift_unit:
                cert.lift_unit = unit.unit_ref

    Task = env["project.task"]
    for task in Task.search([
        ("teim_elevator_project_id", "!=", False),
        ("teim_unit_id", "=", False),
    ]):
        unit = task.teim_elevator_project_id.unit_ids[:1]
        if unit:
            task.teim_unit_id = unit.id

    cr.execute("DROP TABLE IF EXISTS teim_lead_unit_backup")
