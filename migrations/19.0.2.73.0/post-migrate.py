def migrate(cr, version):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.tables
         WHERE table_name = 'teim_offer_date_migration'
        """
    )
    if cr.fetchone():
        cr.execute(
            """
            INSERT INTO teim_site_offer_date (
                lead_id, offer_date, sequence, create_uid, write_uid, create_date, write_date
            )
            SELECT migration.lead_id, migration.offer_date, 10, 1, 1, NOW(), NOW()
              FROM teim_offer_date_migration AS migration
             WHERE NOT EXISTS (
                    SELECT 1
                      FROM teim_site_offer_date AS existing
                     WHERE existing.lead_id = migration.lead_id
                       AND existing.offer_date = migration.offer_date
             )
            """
        )
        cr.execute("DROP TABLE teim_offer_date_migration")
        cr.execute(
            """
            UPDATE crm_lead AS lead
               SET site_first_offer_date = dates.first_date,
                   site_latest_offer_date = dates.latest_date
              FROM (
                    SELECT lead_id, MIN(offer_date) AS first_date, MAX(offer_date) AS latest_date
                      FROM teim_site_offer_date
                     GROUP BY lead_id
              ) AS dates
             WHERE lead.id = dates.lead_id
            """
        )
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = 'sale_order'
           AND column_name = 'workshop_sale_channel'
        """
    )
    if cr.fetchone():
        cr.execute(
            """
            UPDATE sale_order AS order_row
               SET workshop_sale_channel = 'elevator'
              FROM crm_lead AS lead
             WHERE order_row.opportunity_id = lead.id
               AND lead.is_elevator_crm IS TRUE
            """
        )
        cr.execute(
            """
            UPDATE sale_order_line AS line
               SET workshop_sale_channel = 'elevator'
              FROM sale_order AS order_row
              JOIN crm_lead AS lead ON lead.id = order_row.opportunity_id
             WHERE line.order_id = order_row.id
               AND lead.is_elevator_crm IS TRUE
            """
        )
