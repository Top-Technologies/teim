def migrate(cr, version):
    cr.execute(
        """
        SELECT 1
          FROM information_schema.columns
         WHERE table_name = 'crm_lead'
           AND column_name = 'site_first_offer_date'
        """
    )
    if not cr.fetchone():
        return
    cr.execute(
        """
        CREATE TABLE IF NOT EXISTS teim_offer_date_migration (
            lead_id integer NOT NULL,
            offer_date date NOT NULL
        )
        """
    )
    cr.execute("DELETE FROM teim_offer_date_migration")
    cr.execute(
        """
        INSERT INTO teim_offer_date_migration (lead_id, offer_date)
        SELECT id, site_first_offer_date
          FROM crm_lead
         WHERE site_first_offer_date IS NOT NULL
        """
    )
    cr.execute(
        """
        INSERT INTO teim_offer_date_migration (lead_id, offer_date)
        SELECT id, site_latest_offer_date
          FROM crm_lead
         WHERE site_latest_offer_date IS NOT NULL
           AND site_latest_offer_date IS DISTINCT FROM site_first_offer_date
        """
    )
