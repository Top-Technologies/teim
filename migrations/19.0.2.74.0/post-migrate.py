from odoo import SUPERUSER_ID, api

TEXT_TYPES = ("character varying", "text", "character")
NUMBER_TYPES = ("integer", "bigint", "numeric", "double precision", "real", "smallint")


def _column_type(cr, table, column):
    cr.execute(
        """
        SELECT data_type
          FROM information_schema.columns
         WHERE table_name = %s
           AND column_name = %s
        """,
        (table, column),
    )
    row = cr.fetchone()
    return row[0] if row else None


def _add_text_default(assignments, cr, column, expression):
    if _column_type(cr, "crm_lead", column) in TEXT_TYPES:
        assignments.append(expression)


def _add_number_default(assignments, cr, column, expression):
    if _column_type(cr, "crm_lead", column) in NUMBER_TYPES:
        assignments.append(expression)


def migrate(cr, version):
    assignments = []
    _add_text_default(
        assignments, cr, "eb_building_type",
        "eb_building_type = COALESCE(eb_building_type, 'hotel')",
    )
    _add_text_default(
        assignments, cr, "eb_site_location",
        "eb_site_location = COALESCE(eb_site_location, 'addis_abeba')",
    )
    _add_number_default(
        assignments, cr, "eb_unit_count",
        "eb_unit_count = COALESCE(NULLIF(eb_unit_count, 0), 3)",
    )
    _add_number_default(
        assignments, cr, "eb_total_stops",
        "eb_total_stops = COALESCE(NULLIF(eb_total_stops, 0), 36)",
    )
    _add_text_default(
        assignments, cr, "eb_model",
        "eb_model = COALESCE(NULLIF(eb_model, ''), 'Sch. 3000AP MRL')",
    )
    _add_text_default(
        assignments, cr, "eb_capacity",
        "eb_capacity = COALESCE(NULLIF(eb_capacity, ''), '800KG')",
    )
    number_defaults = (
        ("eb_exchange_rate", "eb_exchange_rate = COALESCE(NULLIF(eb_exchange_rate, 0), 180)"),
        ("eb_qty_20ft", "eb_qty_20ft = COALESCE(eb_qty_20ft, 1)"),
        ("eb_cost_20ft_usd", "eb_cost_20ft_usd = COALESCE(NULLIF(eb_cost_20ft_usd, 0), 5500)"),
        ("eb_transport_20ft_etb", "eb_transport_20ft_etb = COALESCE(NULLIF(eb_transport_20ft_etb, 0), 350000)"),
        ("eb_qty_40ft", "eb_qty_40ft = COALESCE(eb_qty_40ft, 2)"),
        ("eb_cost_40ft_usd", "eb_cost_40ft_usd = COALESCE(NULLIF(eb_cost_40ft_usd, 0), 8000)"),
        ("eb_transport_40ft_etb", "eb_transport_40ft_etb = COALESCE(NULLIF(eb_transport_40ft_etb, 0), 550000)"),
        ("eb_cost_40hc_usd", "eb_cost_40hc_usd = COALESCE(NULLIF(eb_cost_40hc_usd, 0), 8000)"),
        ("eb_transport_40hc_etb", "eb_transport_40hc_etb = COALESCE(NULLIF(eb_transport_40hc_etb, 0), 550000)"),
        ("eb_exwork_usd", "eb_exwork_usd = COALESCE(NULLIF(eb_exwork_usd, 0), 70520)"),
        ("eb_tana_profit_rate", "eb_tana_profit_rate = COALESCE(NULLIF(eb_tana_profit_rate, 0), 5)"),
        ("eb_schindler_shipping_usd", "eb_schindler_shipping_usd = COALESCE(NULLIF(eb_schindler_shipping_usd, 0), 1200)"),
        ("eb_handling_usd", "eb_handling_usd = COALESCE(NULLIF(eb_handling_usd, 0), 5500)"),
        ("eb_basic_profit_rate", "eb_basic_profit_rate = COALESCE(NULLIF(eb_basic_profit_rate, 0), 10)"),
        ("eb_insurance_markup_rate", "eb_insurance_markup_rate = COALESCE(NULLIF(eb_insurance_markup_rate, 0), 10)"),
        ("eb_insurance_rate", "eb_insurance_rate = COALESCE(NULLIF(eb_insurance_rate, 0), 0.3)"),
        ("eb_insurance_loading_rate", "eb_insurance_loading_rate = COALESCE(NULLIF(eb_insurance_loading_rate, 0), 5)"),
        ("eb_banking_rate", "eb_banking_rate = COALESCE(NULLIF(eb_banking_rate, 0), 7)"),
        ("eb_customs_rate", "eb_customs_rate = COALESCE(NULLIF(eb_customs_rate, 0), 8)"),
        ("eb_install_rate_per_stop", "eb_install_rate_per_stop = COALESCE(NULLIF(eb_install_rate_per_stop, 0), 59000)"),
        ("eb_tranking_etb", "eb_tranking_etb = COALESCE(NULLIF(eb_tranking_etb, 0), 200000)"),
        ("eb_dismantling_etb", "eb_dismantling_etb = COALESCE(NULLIF(eb_dismantling_etb, 0), 70)"),
        ("eb_civil_work_etb", "eb_civil_work_etb = COALESCE(NULLIF(eb_civil_work_etb, 0), 80)"),
        ("eb_access_control_etb", "eb_access_control_etb = COALESCE(NULLIF(eb_access_control_etb, 0), 80)"),
        ("eb_others_rate", "eb_others_rate = COALESCE(NULLIF(eb_others_rate, 0), 20)"),
        ("eb_vat_rate", "eb_vat_rate = COALESCE(NULLIF(eb_vat_rate, 0), 15)"),
        ("eb_install_schedule_1", "eb_install_schedule_1 = COALESCE(NULLIF(eb_install_schedule_1, 0), 50)"),
        ("eb_install_schedule_2", "eb_install_schedule_2 = COALESCE(NULLIF(eb_install_schedule_2, 0), 30)"),
        ("eb_install_schedule_3", "eb_install_schedule_3 = COALESCE(NULLIF(eb_install_schedule_3, 0), 20)"),
        ("sp_exchange_rate", "sp_exchange_rate = COALESCE(NULLIF(sp_exchange_rate, 0), 250)"),
        ("sp_insurance_rate", "sp_insurance_rate = COALESCE(NULLIF(sp_insurance_rate, 0), 0.22)"),
        ("sp_banking_rate", "sp_banking_rate = COALESCE(NULLIF(sp_banking_rate, 0), 20)"),
        ("sp_transit_rate", "sp_transit_rate = COALESCE(NULLIF(sp_transit_rate, 0), 5)"),
        ("sp_customs_rate", "sp_customs_rate = COALESCE(NULLIF(sp_customs_rate, 0), 30)"),
        ("sp_surtax_rate", "sp_surtax_rate = COALESCE(NULLIF(sp_surtax_rate, 0), 20)"),
        ("sp_storage_rate", "sp_storage_rate = COALESCE(NULLIF(sp_storage_rate, 0), 10)"),
        ("sp_local_transport_rate", "sp_local_transport_rate = COALESCE(NULLIF(sp_local_transport_rate, 0), 0.5)"),
        ("sp_admin_contingency_rate", "sp_admin_contingency_rate = COALESCE(NULLIF(sp_admin_contingency_rate, 0), 10)"),
        ("sp_profit_rate", "sp_profit_rate = COALESCE(NULLIF(sp_profit_rate, 0), 100)"),
        ("sp_labour_etb", "sp_labour_etb = COALESCE(NULLIF(sp_labour_etb, 0), 10000)"),
        ("sp_air_freight_usd", "sp_air_freight_usd = COALESCE(NULLIF(sp_air_freight_usd, 0), 790)"),
        ("sp_vat_rate", "sp_vat_rate = COALESCE(NULLIF(sp_vat_rate, 0), 15)"),
    )
    for column, expression in number_defaults:
        _add_number_default(assignments, cr, column, expression)
    _add_text_default(
        assignments, cr, "sp_building_type",
        "sp_building_type = COALESCE(sp_building_type, 'residential')",
    )
    _add_text_default(
        assignments, cr, "sp_site_location",
        "sp_site_location = COALESCE(sp_site_location, 'addis_ababa')",
    )
    _add_text_default(
        assignments, cr, "sp_country_of_origin",
        "sp_country_of_origin = COALESCE(NULLIF(sp_country_of_origin, ''), 'Berlin')",
    )
    _add_text_default(
        assignments, cr, "sp_currency_label",
        "sp_currency_label = COALESCE(sp_currency_label, 'usd')",
    )
    if assignments and _column_type(cr, "crm_lead", "is_elevator_crm"):
        cr.execute(
            "UPDATE crm_lead SET %s WHERE is_elevator_crm IS TRUE" % ", ".join(assignments)
        )

    settings_assignments = []
    settings_defaults = (
        ("cost_eb_exchange_rate", "cost_eb_exchange_rate = COALESCE(NULLIF(cost_eb_exchange_rate, 0), 180)"),
        ("cost_eb_cost_20ft_usd", "cost_eb_cost_20ft_usd = COALESCE(NULLIF(cost_eb_cost_20ft_usd, 0), 5500)"),
        ("cost_eb_transport_20ft_etb", "cost_eb_transport_20ft_etb = COALESCE(NULLIF(cost_eb_transport_20ft_etb, 0), 350000)"),
        ("cost_eb_cost_40ft_usd", "cost_eb_cost_40ft_usd = COALESCE(NULLIF(cost_eb_cost_40ft_usd, 0), 8000)"),
        ("cost_eb_transport_40ft_etb", "cost_eb_transport_40ft_etb = COALESCE(NULLIF(cost_eb_transport_40ft_etb, 0), 550000)"),
        ("cost_eb_cost_40hc_usd", "cost_eb_cost_40hc_usd = COALESCE(NULLIF(cost_eb_cost_40hc_usd, 0), 8000)"),
        ("cost_eb_transport_40hc_etb", "cost_eb_transport_40hc_etb = COALESCE(NULLIF(cost_eb_transport_40hc_etb, 0), 550000)"),
        ("cost_eb_tana_profit_rate", "cost_eb_tana_profit_rate = COALESCE(NULLIF(cost_eb_tana_profit_rate, 0), 5)"),
        ("cost_eb_basic_profit_rate", "cost_eb_basic_profit_rate = COALESCE(NULLIF(cost_eb_basic_profit_rate, 0), 10)"),
        ("cost_eb_insurance_markup_rate", "cost_eb_insurance_markup_rate = COALESCE(NULLIF(cost_eb_insurance_markup_rate, 0), 10)"),
        ("cost_eb_insurance_rate", "cost_eb_insurance_rate = COALESCE(NULLIF(cost_eb_insurance_rate, 0), 0.3)"),
        ("cost_eb_insurance_loading_rate", "cost_eb_insurance_loading_rate = COALESCE(NULLIF(cost_eb_insurance_loading_rate, 0), 5)"),
        ("cost_eb_banking_rate", "cost_eb_banking_rate = COALESCE(NULLIF(cost_eb_banking_rate, 0), 7)"),
        ("cost_eb_customs_rate", "cost_eb_customs_rate = COALESCE(NULLIF(cost_eb_customs_rate, 0), 8)"),
        ("cost_eb_install_rate_per_stop", "cost_eb_install_rate_per_stop = COALESCE(NULLIF(cost_eb_install_rate_per_stop, 0), 59000)"),
        ("cost_eb_others_rate", "cost_eb_others_rate = COALESCE(NULLIF(cost_eb_others_rate, 0), 20)"),
        ("cost_eb_vat_rate", "cost_eb_vat_rate = COALESCE(NULLIF(cost_eb_vat_rate, 0), 15)"),
        ("cost_eb_install_schedule_1", "cost_eb_install_schedule_1 = COALESCE(NULLIF(cost_eb_install_schedule_1, 0), 50)"),
        ("cost_eb_install_schedule_2", "cost_eb_install_schedule_2 = COALESCE(NULLIF(cost_eb_install_schedule_2, 0), 30)"),
        ("cost_eb_install_schedule_3", "cost_eb_install_schedule_3 = COALESCE(NULLIF(cost_eb_install_schedule_3, 0), 20)"),
        ("cost_sp_exchange_rate", "cost_sp_exchange_rate = COALESCE(NULLIF(cost_sp_exchange_rate, 0), 250)"),
        ("cost_sp_insurance_rate", "cost_sp_insurance_rate = COALESCE(NULLIF(cost_sp_insurance_rate, 0), 0.22)"),
        ("cost_sp_banking_rate", "cost_sp_banking_rate = COALESCE(NULLIF(cost_sp_banking_rate, 0), 20)"),
        ("cost_sp_transit_rate", "cost_sp_transit_rate = COALESCE(NULLIF(cost_sp_transit_rate, 0), 5)"),
        ("cost_sp_customs_rate", "cost_sp_customs_rate = COALESCE(NULLIF(cost_sp_customs_rate, 0), 30)"),
        ("cost_sp_surtax_rate", "cost_sp_surtax_rate = COALESCE(NULLIF(cost_sp_surtax_rate, 0), 20)"),
        ("cost_sp_storage_rate", "cost_sp_storage_rate = COALESCE(NULLIF(cost_sp_storage_rate, 0), 10)"),
        ("cost_sp_local_transport_rate", "cost_sp_local_transport_rate = COALESCE(NULLIF(cost_sp_local_transport_rate, 0), 0.5)"),
        ("cost_sp_admin_contingency_rate", "cost_sp_admin_contingency_rate = COALESCE(NULLIF(cost_sp_admin_contingency_rate, 0), 10)"),
        ("cost_sp_profit_rate", "cost_sp_profit_rate = COALESCE(NULLIF(cost_sp_profit_rate, 0), 100)"),
        ("cost_sp_labour_etb", "cost_sp_labour_etb = COALESCE(NULLIF(cost_sp_labour_etb, 0), 10000)"),
        ("cost_sp_air_freight_usd", "cost_sp_air_freight_usd = COALESCE(NULLIF(cost_sp_air_freight_usd, 0), 790)"),
        ("cost_sp_vat_rate", "cost_sp_vat_rate = COALESCE(NULLIF(cost_sp_vat_rate, 0), 15)"),
    )
    for column, expression in settings_defaults:
        if _column_type(cr, "teim_settings", column) in NUMBER_TYPES:
            settings_assignments.append(expression)
    if settings_assignments:
        cr.execute("UPDATE teim_settings SET %s" % ", ".join(settings_assignments))

    env = api.Environment(cr, SUPERUSER_ID, {})
    leads = env["crm.lead"].search([("is_elevator_crm", "=", True)])
    if leads:
        leads._compute_elevator_breakdown()
        leads._compute_spare_breakdown()
        leads.flush_recordset()
