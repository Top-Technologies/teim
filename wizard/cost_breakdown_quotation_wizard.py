from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.fields import Command

# Major elevator cost-breakdown lines that can become quotation products.
# `includes` lists earlier lines already covered by this total.
COST_BREAKDOWN_QUOTE_LINES = (
    {
        "key": "basic_fob",
        "name": "Basic price FOB",
        "field": "eb_basic_fob_etb",
        "includes": (),
    },
    {
        "key": "total_fob",
        "name": "Total Price FOB Port of Departure",
        "field": "eb_total_fob_etb",
        "includes": ("basic_fob",),
    },
    {
        "key": "total_cif",
        "name": "Total CIF",
        "field": "eb_total_cif_etb",
        "includes": ("basic_fob", "total_fob"),
    },
    {
        "key": "total_material",
        "name": "Total material cost up to the installation site",
        "field": "eb_total_material_etb",
        "includes": ("basic_fob", "total_fob", "total_cif"),
    },
    {
        "key": "total_install",
        "name": "Total installation and commissioning",
        "field": "eb_total_install_etb",
        "includes": (),
    },
    {
        "key": "contingency",
        "name": "Contingency",
        "field": "eb_contingency_etb",
        "includes": (),
    },
    {
        "key": "vat",
        "name": "VAT charge",
        "field": "eb_vat_etb",
        "includes": (),
    },
    {
        "key": "grand_total",
        "name": "Total cost Including VAT",
        "field": "eb_grand_total_etb",
        "includes": (
            "basic_fob",
            "total_fob",
            "total_cif",
            "total_material",
            "total_install",
            "contingency",
            "vat",
        ),
    },
)


class TeimCostBreakdownQuotationWizard(models.TransientModel):
    _name = "teim.cost.breakdown.quotation.wizard"
    _description = "Create Quotation from Elevator Cost Breakdown"

    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Client Request",
        required=True,
        ondelete="cascade",
    )
    line_ids = fields.One2many(
        comodel_name="teim.cost.breakdown.quotation.wizard.line",
        inverse_name="wizard_id",
        string="Cost Breakdown Lines",
    )
    overlap_warning = fields.Char(compute="_compute_overlap_warning")

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        lead = self.env["crm.lead"].browse(values.get("lead_id") or self.env.context.get("default_lead_id"))
        if lead and "line_ids" in fields_list:
            values["line_ids"] = [
                Command.create({
                    "sequence": index,
                    "line_key": item["key"],
                    "name": item["name"],
                    "amount_etb": lead[item["field"]] or 0.0,
                    "selected": False,
                })
                for index, item in enumerate(COST_BREAKDOWN_QUOTE_LINES, start=1)
            ]
        return values

    @api.depends("line_ids.selected", "line_ids.line_key")
    def _compute_overlap_warning(self):
        includes = {item["key"]: item["includes"] for item in COST_BREAKDOWN_QUOTE_LINES}
        names = {item["key"]: item["name"] for item in COST_BREAKDOWN_QUOTE_LINES}
        for wizard in self:
            selected = wizard.line_ids.filtered("selected")
            selected_keys = set(selected.mapped("line_key"))
            messages = []
            for line in selected:
                covered = [names[key] for key in includes.get(line.line_key, ()) if key in selected_keys]
                if covered:
                    messages.append(_(
                        "%(total)s already includes %(parts)s.",
                        total=line.name,
                        parts=", ".join(covered),
                    ))
            wizard.overlap_warning = " ".join(messages)

    def action_create_quotation(self):
        self.ensure_one()
        selected = self.line_ids.filtered("selected")
        if not selected:
            raise UserError(_("Select at least one cost breakdown line."))
        if self.overlap_warning:
            raise UserError(_(
                "These cost breakdown lines overlap, so the quotation would count the same amount twice.\n%s"
            ) % self.overlap_warning)
        order = self._create_quotation(selected)
        return {
            "type": "ir.actions.act_window",
            "name": _("Quotation"),
            "res_model": "sale.order",
            "res_id": order.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_blank_quotation(self):
        self.ensure_one()
        return self.lead_id._teim_blank_quotation_action()

    def _create_quotation(self, selected_lines):
        self.ensure_one()
        lead = self.lead_id
        currency = self.env.ref("base.ETB")
        pricelist = self._teim_etb_pricelist(lead.company_id or self.env.company, currency)
        order_vals = {
            "partner_id": lead.partner_id.id,
            "opportunity_id": lead.id,
            "origin": lead.name,
            "company_id": (lead.company_id or self.env.company).id,
            "pricelist_id": pricelist.id,
            "campaign_id": lead.campaign_id.id,
            "medium_id": lead.medium_id.id,
            "source_id": lead.source_id.id,
            "team_id": lead.team_id.id,
            "user_id": lead.user_id.id,
            "tag_ids": [Command.set(lead.tag_ids.ids)],
        }
        if "workshop_sale_channel" in self.env["sale.order"]._fields:
            order_vals["workshop_sale_channel"] = "elevator"
        order = self.env["sale.order"].create(order_vals)
        quote_lines = [self._teim_quote_line_values(line) for line in selected_lines.sorted("sequence")]
        line_commands = []
        for name, amount in quote_lines:
            product = self._teim_breakdown_product(name)
            line_commands.append(Command.create({
                "product_id": product.id,
                "name": name,
                "product_uom_qty": 1.0,
                "price_unit": amount,
                "tax_ids": [Command.clear()],
            }))
        order.write({"order_line": line_commands})
        # Keep the Birr amounts even if the product onchange resets the price.
        for order_line, (name, amount) in zip(
            order.order_line.filtered(lambda item: not item.display_type).sorted("id"),
            quote_lines,
        ):
            order_line.write({
                "name": name,
                "price_unit": amount,
                "tax_ids": [Command.clear()],
            })
        return order

    def _teim_quote_line_values(self, line):
        self.ensure_one()
        item = next((entry for entry in COST_BREAKDOWN_QUOTE_LINES if entry["key"] == line.line_key), None)
        name = (item and item["name"]) or line.name
        if not name:
            raise UserError(_("A selected cost breakdown line is missing its description."))
        amount = self.lead_id[item["field"]] if item else line.amount_etb
        return name, amount or 0.0

    def _teim_etb_pricelist(self, company, currency):
        Pricelist = self.env["product.pricelist"]
        pricelist = Pricelist.search([
            ("currency_id", "=", currency.id),
            "|",
            ("company_id", "=", False),
            ("company_id", "=", company.id),
        ], limit=1)
        if pricelist:
            return pricelist
        return Pricelist.create({
            "name": _("TEIM Birr"),
            "currency_id": currency.id,
            "company_id": company.id,
        })

    def _teim_breakdown_product(self, name):
        if not name:
            raise UserError(_("A selected cost breakdown line is missing its description."))
        Product = self.env["product.product"].sudo()
        product = Product.search([
            ("name", "=", name),
            ("sale_ok", "=", True),
        ], limit=1)
        if product:
            return product
        template = self.env["product.template"].sudo().create({
            "name": name,
            "type": "service",
            "sale_ok": True,
            "purchase_ok": False,
            "list_price": 0.0,
            "invoice_policy": "order",
            "taxes_id": [Command.clear()],
        })
        return template.product_variant_id


class TeimCostBreakdownQuotationWizardLine(models.TransientModel):
    _name = "teim.cost.breakdown.quotation.wizard.line"
    _description = "Elevator Cost Breakdown Quotation Line"
    _order = "sequence, id"

    wizard_id = fields.Many2one(
        comodel_name="teim.cost.breakdown.quotation.wizard",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    line_key = fields.Char(required=True)
    selected = fields.Boolean(string="Select")
    name = fields.Char(
        string="Description",
        compute="_compute_breakdown_values",
        store=True,
        readonly=True,
    )
    amount_etb = fields.Float(
        string="Birr",
        compute="_compute_breakdown_values",
        store=True,
        readonly=True,
    )

    @api.depends("line_key", "wizard_id.lead_id")
    def _compute_breakdown_values(self):
        items = {entry["key"]: entry for entry in COST_BREAKDOWN_QUOTE_LINES}
        for line in self:
            item = items.get(line.line_key)
            lead = line.wizard_id.lead_id
            line.name = item["name"] if item else False
            line.amount_etb = (lead[item["field"]] or 0.0) if item and lead else 0.0
