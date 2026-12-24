from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    cr.execute(
        """
        UPDATE crm_lead
           SET eb_building_type = COALESCE(eb_building_type, 'hotel'),
               eb_site_location = COALESCE(eb_site_location, 'addis_abeba'),
               eb_unit_count = COALESCE(NULLIF(eb_unit_count, 0), 3),
               eb_total_stops = COALESCE(NULLIF(eb_total_stops, 0), 36),
               eb_model = COALESCE(NULLIF(eb_model, ''), 'Sch. 3000AP MRL'),
               eb_capacity = COALESCE(NULLIF(eb_capacity, ''), '800KG'),
               eb_exchange_rate = COALESCE(NULLIF(eb_exchange_rate, 0), 180),
               eb_qty_20ft = COALESCE(eb_qty_20ft, 1),
               eb_cost_20ft_usd = COALESCE(NULLIF(eb_cost_20ft_usd, 0), 5500),
               eb_transport_20ft_etb = COALESCE(NULLIF(eb_transport_20ft_etb, 0), 350000),
               eb_qty_40ft = COALESCE(eb_qty_40ft, 2),
               eb_cost_40ft_usd = COALESCE(NULLIF(eb_cost_40ft_usd, 0), 8000),
               eb_transport_40ft_etb = COALESCE(NULLIF(eb_transport_40ft_etb, 0), 550000),
               eb_cost_40hc_usd = COALESCE(NULLIF(eb_cost_40hc_usd, 0), 8000),
               eb_transport_40hc_etb = COALESCE(NULLIF(eb_transport_40hc_etb, 0), 550000),
               eb_exwork_usd = COALESCE(NULLIF(eb_exwork_usd, 0), 70520),
               eb_tana_profit_rate = COALESCE(NULLIF(eb_tana_profit_rate, 0), 5),
               eb_schindler_shipping_usd = COALESCE(NULLIF(eb_schindler_shipping_usd, 0), 1200),
               eb_handling_usd = COALESCE(NULLIF(eb_handling_usd, 0), 5500),
               eb_basic_profit_rate = COALESCE(NULLIF(eb_basic_profit_rate, 0), 10),
               eb_insurance_markup_rate = COALESCE(NULLIF(eb_insurance_markup_rate, 0), 10),
               eb_insurance_rate = COALESCE(NULLIF(eb_insurance_rate, 0), 0.3),
               eb_insurance_loading_rate = COALESCE(NULLIF(eb_insurance_loading_rate, 0), 5),
               eb_banking_rate = COALESCE(NULLIF(eb_banking_rate, 0), 7),
               eb_customs_rate = COALESCE(NULLIF(eb_customs_rate, 0), 8),
               eb_install_rate_per_stop = COALESCE(NULLIF(eb_install_rate_per_stop, 0), 59000),
               eb_tranking_etb = COALESCE(NULLIF(eb_tranking_etb, 0), 200000),
               eb_dismantling_etb = COALESCE(NULLIF(eb_dismantling_etb, 0), 70),
               eb_civil_work_etb = COALESCE(NULLIF(eb_civil_work_etb, 0), 80),
               eb_access_control_etb = COALESCE(NULLIF(eb_access_control_etb, 0), 80),
               eb_others_rate = COALESCE(NULLIF(eb_others_rate, 0), 20),
               eb_vat_rate = COALESCE(NULLIF(eb_vat_rate, 0), 15),
               eb_install_schedule_1 = COALESCE(NULLIF(eb_install_schedule_1, 0), 50),
               eb_install_schedule_2 = COALESCE(NULLIF(eb_install_schedule_2, 0), 30),
               eb_install_schedule_3 = COALESCE(NULLIF(eb_install_schedule_3, 0), 20),
               sp_building_type = COALESCE(sp_building_type, 'residential'),
               sp_site_location = COALESCE(sp_site_location, 'addis_ababa'),
               sp_country_of_origin = COALESCE(NULLIF(sp_country_of_origin, ''), 'Berlin'),
               sp_currency_label = COALESCE(sp_currency_label, 'usd'),
               sp_exchange_rate = COALESCE(NULLIF(sp_exchange_rate, 0), 250),
               sp_insurance_rate = COALESCE(NULLIF(sp_insurance_rate, 0), 0.22),
               sp_banking_rate = COALESCE(NULLIF(sp_banking_rate, 0), 20),
               sp_transit_rate = COALESCE(NULLIF(sp_transit_rate, 0), 5),
               sp_customs_rate = COALESCE(NULLIF(sp_customs_rate, 0), 30),
               sp_surtax_rate = COALESCE(NULLIF(sp_surtax_rate, 0), 20),
               sp_storage_rate = COALESCE(NULLIF(sp_storage_rate, 0), 10),
               sp_local_transport_rate = COALESCE(NULLIF(sp_local_transport_rate, 0), 0.5),
               sp_admin_contingency_rate = COALESCE(NULLIF(sp_admin_contingency_rate, 0), 10),
               sp_profit_rate = COALESCE(NULLIF(sp_profit_rate, 0), 100),
               sp_labour_etb = COALESCE(NULLIF(sp_labour_etb, 0), 10000),
               sp_air_freight_usd = COALESCE(NULLIF(sp_air_freight_usd, 0), 790),
               sp_vat_rate = COALESCE(NULLIF(sp_vat_rate, 0), 15)
         WHERE is_elevator_crm IS TRUE
        """
    )
    cr.execute(
        """
        UPDATE teim_settings
           SET cost_eb_exchange_rate = COALESCE(NULLIF(cost_eb_exchange_rate, 0), 180),
               cost_eb_cost_20ft_usd = COALESCE(NULLIF(cost_eb_cost_20ft_usd, 0), 5500),
               cost_eb_transport_20ft_etb = COALESCE(NULLIF(cost_eb_transport_20ft_etb, 0), 350000),
               cost_eb_cost_40ft_usd = COALESCE(NULLIF(cost_eb_cost_40ft_usd, 0), 8000),
               cost_eb_transport_40ft_etb = COALESCE(NULLIF(cost_eb_transport_40ft_etb, 0), 550000),
               cost_eb_cost_40hc_usd = COALESCE(NULLIF(cost_eb_cost_40hc_usd, 0), 8000),
               cost_eb_transport_40hc_etb = COALESCE(NULLIF(cost_eb_transport_40hc_etb, 0), 550000),
               cost_eb_tana_profit_rate = COALESCE(NULLIF(cost_eb_tana_profit_rate, 0), 5),
               cost_eb_basic_profit_rate = COALESCE(NULLIF(cost_eb_basic_profit_rate, 0), 10),
               cost_eb_insurance_markup_rate = COALESCE(NULLIF(cost_eb_insurance_markup_rate, 0), 10),
               cost_eb_insurance_rate = COALESCE(NULLIF(cost_eb_insurance_rate, 0), 0.3),
               cost_eb_insurance_loading_rate = COALESCE(NULLIF(cost_eb_insurance_loading_rate, 0), 5),
               cost_eb_banking_rate = COALESCE(NULLIF(cost_eb_banking_rate, 0), 7),
               cost_eb_customs_rate = COALESCE(NULLIF(cost_eb_customs_rate, 0), 8),
               cost_eb_install_rate_per_stop = COALESCE(NULLIF(cost_eb_install_rate_per_stop, 0), 59000),
               cost_eb_others_rate = COALESCE(NULLIF(cost_eb_others_rate, 0), 20),
               cost_eb_vat_rate = COALESCE(NULLIF(cost_eb_vat_rate, 0), 15),
               cost_eb_install_schedule_1 = COALESCE(NULLIF(cost_eb_install_schedule_1, 0), 50),
               cost_eb_install_schedule_2 = COALESCE(NULLIF(cost_eb_install_schedule_2, 0), 30),
               cost_eb_install_schedule_3 = COALESCE(NULLIF(cost_eb_install_schedule_3, 0), 20),
               cost_sp_exchange_rate = COALESCE(NULLIF(cost_sp_exchange_rate, 0), 250),
               cost_sp_insurance_rate = COALESCE(NULLIF(cost_sp_insurance_rate, 0), 0.22),
               cost_sp_banking_rate = COALESCE(NULLIF(cost_sp_banking_rate, 0), 20),
               cost_sp_transit_rate = COALESCE(NULLIF(cost_sp_transit_rate, 0), 5),
               cost_sp_customs_rate = COALESCE(NULLIF(cost_sp_customs_rate, 0), 30),
               cost_sp_surtax_rate = COALESCE(NULLIF(cost_sp_surtax_rate, 0), 20),
               cost_sp_storage_rate = COALESCE(NULLIF(cost_sp_storage_rate, 0), 10),
               cost_sp_local_transport_rate = COALESCE(NULLIF(cost_sp_local_transport_rate, 0), 0.5),
               cost_sp_admin_contingency_rate = COALESCE(NULLIF(cost_sp_admin_contingency_rate, 0), 10),
               cost_sp_profit_rate = COALESCE(NULLIF(cost_sp_profit_rate, 0), 100),
               cost_sp_labour_etb = COALESCE(NULLIF(cost_sp_labour_etb, 0), 10000),
               cost_sp_air_freight_usd = COALESCE(NULLIF(cost_sp_air_freight_usd, 0), 790),
               cost_sp_vat_rate = COALESCE(NULLIF(cost_sp_vat_rate, 0), 15)
        """
    )
    env = api.Environment(cr, SUPERUSER_ID, {})
    leads = env["crm.lead"].search([("is_elevator_crm", "=", True)])
    if leads:
        leads._compute_elevator_breakdown()
        leads._compute_spare_breakdown()
        leads.flush_recordset()
