from odoo import SUPERUSER_ID, api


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


def _pairs(cr, table, brand_column, model_column):
    has_brand = _column_exists(cr, table, brand_column)
    has_model = _column_exists(cr, table, model_column)
    if not has_brand and not has_model:
        return []
    brand_sql = '"%s"' % brand_column if has_brand else "NULL"
    model_sql = '"%s"' % model_column if has_model else "NULL"
    cr.execute('SELECT id, %s, %s FROM "%s"' % (brand_sql, model_sql, table))
    return [
        (row_id, (brand_name or "").strip(), (model_name or "").strip())
        for row_id, brand_name, model_name in cr.fetchall()
    ]


def _restore(cr, table, brand_column, model_column, brand_legacy, model_legacy, ids_by_row):
    for row_id, brand_id, model_id in ids_by_row:
        if brand_id and _column_exists(cr, table, brand_column):
            cr.execute(
                'UPDATE "%s" SET "%s" = %%s WHERE id = %%s AND "%s" IS NULL'
                % (table, brand_column, brand_column),
                (brand_id, row_id),
            )
        if model_id and _column_exists(cr, table, model_column):
            cr.execute(
                'UPDATE "%s" SET "%s" = %%s WHERE id = %%s AND "%s" IS NULL'
                % (table, model_column, model_column),
                (model_id, row_id),
            )
    for legacy in (brand_legacy, model_legacy):
        if _column_exists(cr, table, legacy):
            cr.execute('ALTER TABLE "%s" DROP COLUMN "%s"' % (table, legacy))


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Brand = env["teim.brand"].sudo()
    Model = env["teim.elevator.model"].sudo()

    project_rows = _pairs(cr, "teim_elevator_project", "brand_legacy", "model_legacy")
    lead_rows = _pairs(cr, "crm_lead", "tech_brand_legacy", "tech_model_legacy")
    rows = project_rows + lead_rows
    if not rows:
        return

    brands = {}
    for _row_id, brand_name, _model_name in rows:
        key = brand_name.casefold()
        if not key or key in brands:
            continue
        brand = Brand.search([("name", "=ilike", brand_name)], limit=1)
        if not brand:
            brand = Brand.create({"name": brand_name})
        brands[key] = brand

    model_brands = {}
    for _row_id, brand_name, model_name in rows:
        if model_name and brand_name:
            model_brands.setdefault(model_name.casefold(), set()).add(brand_name.casefold())

    models = {}

    def elevator_model(brand_name, model_name):
        if not model_name:
            return Model.browse()
        brand_key = brand_name.casefold() if brand_name else ""
        if not brand_key:
            known = model_brands.get(model_name.casefold()) or set()
            if len(known) == 1:
                brand_key = next(iter(known))
        key = (brand_key, model_name.casefold())
        if key in models:
            return models[key]
        brand = brands.get(brand_key)
        domain = [("name", "=ilike", model_name)]
        if brand:
            domain.append(("brand_id", "=", brand.id))
        else:
            domain.append(("brand_id", "=", False))
        record = Model.search(domain, limit=1)
        if not record:
            record = Model.create({
                "name": model_name,
                "brand_id": brand.id if brand else False,
            })
        models[key] = record
        return record

    def ids_for(table_rows):
        linked = []
        for row_id, brand_name, model_name in table_rows:
            record = elevator_model(brand_name, model_name)
            brand = brands.get(brand_name.casefold()) if brand_name else record.brand_id
            linked.append((
                row_id,
                brand.id if brand else False,
                record.id if record else False,
            ))
        return linked

    _restore(
        cr, "teim_elevator_project", "brand", "model",
        "brand_legacy", "model_legacy", ids_for(project_rows),
    )
    _restore(
        cr, "crm_lead", "tech_brand", "tech_model",
        "tech_brand_legacy", "tech_model_legacy", ids_for(lead_rows),
    )
