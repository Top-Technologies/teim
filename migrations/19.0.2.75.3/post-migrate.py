from odoo import SUPERUSER_ID, api


STATE_CODE_BY_LEGACY = {
    "addis_abeba": "AA",
    "addis_ababa": "AA",
    "adama": "OR",
    "bahirdar": "AM",
    "bahir_dar": "AM",
}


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


def _table_exists(cr, table):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.tables
         WHERE table_name = %s
        """,
        (table,),
    )
    return bool(cr.fetchone())


def _ethiopia_state_id(cr, code):
    cr.execute(
        """
        SELECT s.id
          FROM res_country_state s
          JOIN res_country c ON c.id = s.country_id
         WHERE c.code = 'ET'
           AND s.code = %s
         LIMIT 1
        """,
        (code,),
    )
    row = cr.fetchone()
    return row[0] if row else None


def _model_id_for_legacy(env, legacy_name):
    Model = env["teim.elevator.model"].sudo()
    default = Model.search(
        [("name", "=", "3000AP"), ("brand_id.name", "=", "Schindler")],
        limit=1,
    ) or Model.search([("name", "=", "3000AP")], limit=1)
    if not legacy_name:
        return default.id
    text = legacy_name.strip()
    exact = Model.search([("name", "=", text)], limit=1)
    if exact:
        return exact.id
    normalized = (
        text.replace("Sch.", " ")
        .replace("Schindler", " ")
        .replace("MRL", " ")
        .replace("MR", " ")
    )
    tokens = [token for token in normalized.replace("-", " ").split() if token]
    for token in tokens:
        match = Model.search([("name", "=ilike", token)], limit=1)
        if match:
            return match.id
        match = Model.search([("name", "ilike", token)], limit=1)
        if match:
            return match.id
    return default.id


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    addis_id = _ethiopia_state_id(cr, "AA")
    default_model_id = _model_id_for_legacy(env, "3000AP")
    saved = {}
    if _table_exists(cr, "teim_cost_header_migration"):
        cr.execute(
            """
            SELECT lead_id, eb_site_location, sp_site_location, eb_model
              FROM teim_cost_header_migration
            """
        )
        saved = {
            row[0]: {
                "eb_site_location": row[1],
                "sp_site_location": row[2],
                "eb_model": row[3],
            }
            for row in cr.fetchall()
        }

    cr.execute("SELECT id FROM crm_lead")
    lead_ids = [row[0] for row in cr.fetchall()]
    for lead_id in lead_ids:
        previous = saved.get(lead_id, {})
        eb_state = _ethiopia_state_id(
            cr, STATE_CODE_BY_LEGACY.get(previous.get("eb_site_location") or "", "AA")
        ) or addis_id
        sp_code = STATE_CODE_BY_LEGACY.get(previous.get("sp_site_location") or "")
        sp_state = _ethiopia_state_id(cr, sp_code) if sp_code else addis_id
        model_id = _model_id_for_legacy(env, previous.get("eb_model")) or default_model_id
        assignments = []
        params = []
        if _column_exists(cr, "crm_lead", "eb_site_location") and eb_state:
            assignments.append("eb_site_location = COALESCE(eb_site_location, %s)")
            params.append(eb_state)
        if _column_exists(cr, "crm_lead", "sp_site_location") and sp_state:
            assignments.append("sp_site_location = COALESCE(sp_site_location, %s)")
            params.append(sp_state)
        if _column_exists(cr, "crm_lead", "eb_model") and model_id:
            assignments.append("eb_model = COALESCE(eb_model, %s)")
            params.append(model_id)
        if _column_exists(cr, "crm_lead", "cost_breakdown_date"):
            assignments.append("cost_breakdown_date = COALESCE(cost_breakdown_date, CURRENT_DATE)")
        if not assignments:
            continue
        params.append(lead_id)
        cr.execute(
            "UPDATE crm_lead SET %s WHERE id = %%s" % ", ".join(assignments),
            params,
        )

    if _table_exists(cr, "teim_cost_header_migration"):
        cr.execute("DROP TABLE teim_cost_header_migration")
