LEAD_COLUMNS = (
    "site_shaft_width",
    "site_shaft_depth",
    "site_pit_depth",
    "site_overhead_height",
    "site_machine_room_available",
    "site_power_supply",
    "site_door_opening_width",
    "site_door_opening_height",
    "site_floor_levels",
    "site_structural_requirements",
    "site_customer_requirements",
    "site_problems_constraints",
    "site_required_modifications",
    "site_elevator_category",
    "site_arrangement",
    "site_shaft_construction",
    "site_shaft_front",
    "site_shaft_divider",
    "site_door_side",
    "tech_elevator_type",
    "tech_brand",
    "tech_model",
    "tech_capacity_kg",
    "tech_capacity_persons",
    "tech_floors",
    "tech_stops",
    "tech_speed_ms",
    "tech_drive_type",
    "tech_door_type",
    "tech_landing_doors",
    "tech_shaft_width",
    "tech_shaft_depth",
    "tech_cabin_width",
    "tech_cabin_depth",
    "tech_cabin_height",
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
    if _column_exists(cr, "teim_site_survey", "unit_id"):
        cr.execute(
            """
            UPDATE teim_site_survey survey
               SET unit_id = unit.id
              FROM teim_elevator_unit unit
             WHERE survey.unit_id IS NULL
               AND unit.project_id = survey.elevator_project_id
               AND unit.id = (
                    SELECT id
                      FROM teim_elevator_unit
                     WHERE project_id = survey.elevator_project_id
                     ORDER BY unit_index, id
                     LIMIT 1
               )
            """
        )
    if _column_exists(cr, "teim_technical_design", "unit_id"):
        cr.execute(
            """
            UPDATE teim_technical_design design
               SET unit_id = unit.id
              FROM teim_elevator_unit unit
             WHERE design.unit_id IS NULL
               AND unit.project_id = design.elevator_project_id
               AND unit.id = (
                    SELECT id
                      FROM teim_elevator_unit
                     WHERE project_id = design.elevator_project_id
                     ORDER BY unit_index, id
                     LIMIT 1
               )
            """
        )
    columns = [column for column in LEAD_COLUMNS if _column_exists(cr, "crm_lead", column)]
    cr.execute("DROP TABLE IF EXISTS teim_lead_unit_backup")
    if columns:
        cr.execute(
            "CREATE TABLE teim_lead_unit_backup AS SELECT id, %s FROM crm_lead"
            % ", ".join(columns)
        )
