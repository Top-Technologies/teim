import base64
import io
import os
import zipfile
from copy import copy
from xml.sax.saxutils import escape
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.modules.module import get_module_path
from odoo.tools.misc import format_date

UNIT_BLOCK_START = 35
UNIT_BLOCK_HEIGHT = 79
OPTION_ROWS = 14
CATEGORY_LABELS = {
    "person": "Passenger",
    "bed": "Bed",
    "service": "Service",
}
DOOR_LABELS = {
    "center_open": "Automatic two panel’s center opening",
    "side_open": "Automatic side opening",
    "telescopic": "Telescopic",
    "other": "Other",
}
NUMBER_WORDS = {
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
}


def _filled(value):
    if value in (False, None, ""):
        return False
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value == 0:
        return False
    return True


def _text(value):
    if value in (False, None):
        return ""
    return str(value).strip()


def _selection_label(record, field_name):
    value = record[field_name]
    if not value:
        return ""
    field = record._fields[field_name]
    return dict(field._description_selection(record.env)).get(value) or ""


class TeimLiftOffer(models.Model):
    _name = "teim.lift.offer"
    _description = "Lift Quotation Offer"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(string="Offer", required=True, copy=False, default="New")
    lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Client Request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(related="lead_id.company_id", store=True)
    offer_date = fields.Date(string="Date")
    lock_offer_date = fields.Boolean()
    ref_no = fields.Char(string="Ref. No.")
    partner_name = fields.Char(string="TO")
    lock_partner_name = fields.Boolean()
    partner_city = fields.Char(string="Customer City")
    lock_partner_city = fields.Boolean()
    project_name = fields.Char(string="Project")
    lock_project_name = fields.Boolean()
    offer_ref = fields.Char(string="Ref")
    lock_offer_ref = fields.Boolean()
    supply_title = fields.Char(string="Quotation For")
    lock_supply_title = fields.Boolean()
    intro_units = fields.Char(string="Supply Description")
    lock_intro_units = fields.Boolean()
    signer_name = fields.Char(string="Prepared By")
    lock_signer_name = fields.Boolean()
    signer_title = fields.Char(string="Title")
    lock_signer_title = fields.Boolean()
    unit_ids = fields.One2many(
        comodel_name="teim.lift.offer.unit",
        inverse_name="offer_id",
        string="Lift Units",
    )
    price_heading = fields.Char(string="Price Heading")
    lock_price_heading = fields.Boolean()
    material_for = fields.Char(string="Material For")
    lock_material_for = fields.Boolean()
    fob_usd = fields.Float(string="Material FOB Price USD")
    lock_fob_usd = fields.Boolean()
    inland_freight_etb = fields.Float(string="Bank charge, Insurance and Freight")
    lock_inland_freight_etb = fields.Boolean()
    transportation_etb = fields.Float(string="Transportation")
    lock_transportation_etb = fields.Boolean()
    customs_etb = fields.Float(string="Customs")
    lock_customs_etb = fields.Boolean()
    material_vat_etb = fields.Float(string="Material VAT")
    lock_material_vat_etb = fields.Boolean()
    total_material_etb = fields.Float(string="Total Material Cost")
    lock_total_material_etb = fields.Boolean()
    install_for = fields.Char(string="Installation For")
    lock_install_for = fields.Boolean()
    install_etb = fields.Float(string="Installation + Commissioning")
    lock_install_etb = fields.Boolean()
    install_vat_etb = fields.Float(string="Installation VAT")
    lock_install_vat_etb = fields.Boolean()
    total_install_etb = fields.Float(string="Total Installation + Commissioning")
    lock_total_install_etb = fields.Boolean()
    grand_for = fields.Char(string="Grand Total For")
    lock_grand_for = fields.Boolean()
    grand_total_etb = fields.Float(string="Grand Total")
    lock_grand_total_etb = fields.Boolean()
    exchange_date = fields.Char(string="Exchange Rate Date")
    lock_exchange_date = fields.Boolean()
    exchange_rate = fields.Float(string="USD 1 = Birr")
    lock_exchange_rate = fields.Boolean()
    pay_material_etb = fields.Float(string="100% Material + Insurance + Banking")
    lock_pay_material_etb = fields.Boolean()
    pay_material_vat_etb = fields.Float(string="Material Payment VAT")
    lock_pay_material_vat_etb = fields.Boolean()
    pay_material_total_etb = fields.Float(string="Total Material Payment")
    lock_pay_material_total_etb = fields.Boolean()
    pay_freight_etb = fields.Float(string="100% Freight, Custom and Transportation")
    lock_pay_freight_etb = fields.Boolean()
    pay_freight_vat_etb = fields.Float(string="Freight Payment VAT")
    lock_pay_freight_vat_etb = fields.Boolean()
    pay_freight_total_etb = fields.Float(string="Total Freight Payment")
    lock_pay_freight_total_etb = fields.Boolean()
    pay_material_site_etb = fields.Float(string="Total Material up to Site")
    lock_pay_material_site_etb = fields.Boolean()
    pay_install_1_etb = fields.Float(string="50% Installation")
    lock_pay_install_1_etb = fields.Boolean()
    pay_install_1_vat_etb = fields.Float(string="50% Installation VAT")
    lock_pay_install_1_vat_etb = fields.Boolean()
    pay_install_2_etb = fields.Float(string="30% Installation")
    lock_pay_install_2_etb = fields.Boolean()
    pay_install_2_vat_etb = fields.Float(string="30% Installation VAT")
    lock_pay_install_2_vat_etb = fields.Boolean()
    pay_install_3_etb = fields.Float(string="20% Installation")
    lock_pay_install_3_etb = fields.Boolean()
    pay_install_3_vat_etb = fields.Float(string="20% Installation VAT")
    lock_pay_install_3_vat_etb = fields.Boolean()
    delivery_months = fields.Char(string="Delivery (months)")
    offer_file = fields.Binary(string="Offer File", attachment=True, copy=False)
    offer_filename = fields.Char(copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("teim.lift.offer") or "New"
            if not vals.get("ref_no"):
                vals["ref_no"] = vals["name"]
        return super().create(vals_list)

    def action_refresh_from_crm(self):
        for offer in self:
            offer._refresh_from_lead()
        return True

    def action_download_offer(self):
        return self._download_offer_file("xlsx")

    def action_download_xlsx(self):
        return self._download_offer_file("xlsx")

    def action_download_docx(self):
        return self._download_offer_file("docx")

    def _download_offer_file(self, file_format="xlsx"):
        self.ensure_one()
        self._refresh_from_lead()
        base_name = (self.ref_no or self.name or "Lift Offer").replace("/", "-")
        if file_format == "docx":
            content = self._render_docx()
            filename = "%s.docx" % base_name
        else:
            content = self._render_xlsx()
            filename = "%s.xlsx" % base_name
        self.write({
            "offer_file": base64.b64encode(content),
            "offer_filename": filename,
        })
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/?model=teim.lift.offer&id=%s&field=offer_file&filename_field=offer_filename&download=true" % self.id,
            "target": "self",
        }

    def _refresh_from_lead(self):
        self.ensure_one()
        lead = self.lead_id
        values = self._header_system_values(lead)
        updates = {}
        for field_name, (value, locked) in values.items():
            lock_name = "lock_%s" % field_name
            if locked:
                updates[field_name] = value
                updates[lock_name] = True
            else:
                updates[lock_name] = False
                current = self[field_name]
                stale_city = (
                    field_name == "partner_city"
                    and isinstance(current, str)
                    and ("\n" in current or current.strip() == (lead.partner_id.name or ""))
                )
                if (not _filled(current) or stale_city) and (_filled(value) or stale_city):
                    updates[field_name] = value or False
        if updates:
            self.write(updates)
        self._sync_units()
        self.unit_ids._refresh_from_lead()

    def _header_system_values(self, lead):
        partner = lead.partner_id
        city = partner.city or ""
        project = lead.site_project_name or lead.name
        offer_ref = lead.site_opportunity_ref or lead.site_project_ref
        count = self._unit_count(lead)
        supply = self._supply_title(lead, count)
        user = lead.user_id or self.env.user
        employee = user.employee_id
        signer_title = ""
        if employee and "job_title" in employee._fields:
            signer_title = employee.job_title or ""
        heading = self._price_heading(lead)
        material_for = self._count_label(count, title=True)
        vat_rate = (lead.eb_vat_rate or 0.0) / 100.0
        material_vat = (lead.eb_total_material_etb or 0.0) * vat_rate
        install_vat = (lead.eb_total_install_etb or 0.0) * vat_rate
        offer_date = lead.cost_breakdown_date or fields.Date.context_today(self)
        exchange_date = ""
        if lead.cost_breakdown_date:
            exchange_date = lead.cost_breakdown_date.strftime("%d/%m/%y")
        return {
            "offer_date": (offer_date, True),
            "partner_name": (partner.name or "", _filled(partner.name)),
            "partner_city": (city, _filled(city)),
            "project_name": (project or "", _filled(project)),
            "offer_ref": (offer_ref or "", _filled(offer_ref)),
            "supply_title": (supply, _filled(supply)),
            "intro_units": (supply.lower() if supply else "", _filled(supply)),
            "signer_name": (user.name or "", _filled(user.name)),
            "signer_title": (signer_title or "", _filled(signer_title)),
            "price_heading": (heading, _filled(heading)),
            "material_for": (material_for, _filled(material_for)),
            "fob_usd": (lead.eb_total_fob_usd or 0.0, True),
            "inland_freight_etb": (
                (lead.eb_insurance_etb or 0.0) + (lead.eb_banking_etb or 0.0) + (lead.eb_sea_freight_etb or 0.0),
                True,
            ),
            "transportation_etb": (lead.eb_inland_transport_etb or 0.0, True),
            "customs_etb": ((lead.eb_customs_etb or 0.0) + (lead.eb_surtax_etb or 0.0), True),
            "material_vat_etb": (material_vat, True),
            "total_material_etb": ((lead.eb_total_material_etb or 0.0) + material_vat, True),
            "install_for": (material_for.lower() if material_for else "", _filled(material_for)),
            "install_etb": (lead.eb_total_install_etb or 0.0, True),
            "install_vat_etb": (install_vat, True),
            "total_install_etb": ((lead.eb_total_install_etb or 0.0) + install_vat, True),
            "grand_for": (material_for.lower() if material_for else "", _filled(material_for)),
            "grand_total_etb": (lead.eb_grand_total_etb or 0.0, True),
            "exchange_date": (exchange_date, _filled(exchange_date)),
            "exchange_rate": (lead.eb_exchange_rate or 0.0, True),
            "pay_material_etb": (lead.eb_pay_material_etb or 0.0, True),
            "pay_material_vat_etb": (lead.eb_pay_material_vat_etb or 0.0, True),
            "pay_material_total_etb": (lead.eb_pay_material_total_etb or 0.0, True),
            "pay_freight_etb": (lead.eb_pay_freight_etb or 0.0, True),
            "pay_freight_vat_etb": (lead.eb_pay_freight_vat_etb or 0.0, True),
            "pay_freight_total_etb": (lead.eb_pay_freight_total_etb or 0.0, True),
            "pay_material_site_etb": (lead.eb_pay_material_site_etb or 0.0, True),
            "pay_install_1_etb": (lead.eb_pay_install_1_etb or 0.0, True),
            "pay_install_1_vat_etb": (lead.eb_pay_install_1_vat_etb or 0.0, True),
            "pay_install_2_etb": (lead.eb_pay_install_2_etb or 0.0, True),
            "pay_install_2_vat_etb": (lead.eb_pay_install_2_vat_etb or 0.0, True),
            "pay_install_3_etb": (lead.eb_pay_install_3_etb or 0.0, True),
            "pay_install_3_vat_etb": (lead.eb_pay_install_3_vat_etb or 0.0, True),
        }

    def _unit_count(self, lead):
        if lead.site_lift_ids:
            return len(lead.site_lift_ids)
        if lead.site_elevator_count:
            return lead.site_elevator_count
        return 1

    def _count_label(self, count, title=False):
        word = NUMBER_WORDS.get(count, str(count))
        noun = "Elevator" if count == 1 else "Elevators"
        label = "%s %s" % (word, noun)
        return label.title() if title else label

    def _supply_title(self, lead, count):
        word = NUMBER_WORDS.get(count, str(count)).title()
        arrangement = _selection_label(lead, "site_arrangement")
        category = CATEGORY_LABELS.get(lead.site_elevator_category) or (
            lead.tech_elevator_type.name if lead.tech_elevator_type else ""
        )
        parts = [word]
        if arrangement:
            parts.append(arrangement)
        if category:
            parts.append(category)
        parts.append("Lift" if count == 1 else "Lifts")
        return " ".join(parts)

    def _price_heading(self, lead):
        model = lead.tech_model.name or (lead.eb_model.name if lead.eb_model else "")
        capacity = ""
        if lead.tech_capacity_kg:
            capacity = "%sKG" % int(lead.tech_capacity_kg)
        elif lead.eb_capacity:
            capacity = lead.eb_capacity
        if model and capacity:
            return "FOR %s, %s" % (model, capacity)
        return model or capacity

    def _sync_units(self):
        self.ensure_one()
        lead = self.lead_id
        lifts = lead.site_lift_ids.sorted("id")
        count = self._unit_count(lead)
        existing = self.unit_ids.sorted("sequence")
        for index in range(count):
            lift = lifts[index] if index < len(lifts) else self.env["teim.site.lift"]
            name = "LIFT %s" % chr(ord("A") + index)
            if lift and lift.name:
                name = "LIFT %s" % lift.name
            vals = {
                "sequence": index + 1,
                "name": name,
                "site_lift_id": lift.id if lift else False,
            }
            if index < len(existing):
                existing[index].write(vals)
            else:
                vals["offer_id"] = self.id
                self.env["teim.lift.offer.unit"].create(vals)
        extra = existing[count:]
        if extra:
            extra.unlink()

    def _build_filled_workbook(self):
        self.ensure_one()
        try:
            import openpyxl
        except ImportError as error:
            raise UserError(_("Excel export needs the openpyxl library.")) from error
        template = os.path.join(
            get_module_path("teim"),
            "static",
            "templates",
            "tana_lift_quotation_template.xlsx",
        )
        workbook = openpyxl.load_workbook(template)
        if "ALMART (as Word)" in workbook.sheetnames:
            del workbook["ALMART (as Word)"]
        sheet = workbook["Template"]
        units = self.unit_ids.sorted("sequence")
        extra = max(len(units) - 1, 0)
        if extra:
            self._insert_unit_blocks(sheet, extra)
        self._fill_header(sheet)
        for index, unit in enumerate(units):
            self._fill_unit(sheet, unit, UNIT_BLOCK_START + (index * UNIT_BLOCK_HEIGHT))
        self._fill_prices(sheet, extra * UNIT_BLOCK_HEIGHT)
        last_row = 185 + (extra * UNIT_BLOCK_HEIGHT)
        return workbook, sheet, last_row, extra, template

    def _render_xlsx(self):
        workbook, sheet, last_row, _extra, _template = self._build_filled_workbook()
        sheet.print_area = "A1:G%s" % last_row
        output = io.BytesIO()
        workbook.save(output)
        return output.getvalue()

    def _render_docx(self):
        """Render the exact filled Excel quotation content as flowing Word (.docx) paragraphs (no table layout)."""
        _workbook, sheet, last_row, extra, template = self._build_filled_workbook()

        max_col = 7  # Columns A..G
        merge_map = {}
        for m in sheet.merged_cells.ranges:
            if m.max_col > max_col or m.max_row > last_row:
                continue
            for r in range(m.min_row, m.max_row + 1):
                for c in range(m.min_col, m.max_col + 1):
                    merge_map[(r, c)] = (m.min_row, m.min_col, m.max_row, m.max_col)

        page_break_rows = {UNIT_BLOCK_START + (i * UNIT_BLOCK_HEIGHT) for i in range(max(len(self.unit_ids), 1))}
        page_break_rows.add(116 + (extra * UNIT_BLOCK_HEIGHT))

        def rgb_hex(color_obj):
            if not color_obj or getattr(color_obj, "type", None) != "rgb":
                return None
            rgb = str(color_obj.rgb or "")
            if len(rgb) == 8:
                rgb = rgb[2:]
            if len(rgb) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in rgb):
                return rgb.upper()
            return None

        def format_cell_value(cell):
            val = cell.value
            if val is None:
                return ""
            if isinstance(val, bool):
                return str(val)
            if isinstance(val, (int, float)):
                num_fmt = str(cell.number_format or "")
                if "." in num_fmt or isinstance(val, float):
                    return "{:,.2f}".format(val)
                return "{:,}".format(val)
            return str(val)

        def run_props_xml(font):
            rpr = []
            if font:
                if font.bold:
                    rpr.append("<w:b/>")
                if font.italic:
                    rpr.append("<w:i/>")
                if font.underline:
                    rpr.append('<w:u w:val="single"/>')
                fcolor = rgb_hex(font.color)
                if fcolor:
                    rpr.append('<w:color w:val="%s"/>' % fcolor)
                fsize = int(round((font.size or 10) * 1.9))
                fsize = max(16, min(fsize, 36))
                rpr.append('<w:sz w:val="%s"/>' % fsize)
            else:
                rpr.append('<w:sz w:val="20"/>')
            return "".join(rpr)

        logo_bytes = None
        try:
            with zipfile.ZipFile(template, "r") as tz:
                if "xl/media/image1.png" in tz.namelist():
                    logo_bytes = tz.read("xl/media/image1.png")
        except Exception:
            logo_bytes = None

        body_parts = []
        if logo_bytes:
            cx, cy = 160 * 9525, 48 * 9525
            body_parts.append(
                '<w:p><w:pPr><w:spacing w:after="100"/></w:pPr><w:r><w:drawing>'
                '<wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
                '<wp:extent cx="%s" cy="%s"/>'
                '<wp:docPr id="1" name="Logo"/>'
                '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                '<pic:nvPicPr><pic:cNvPr id="0" name="image1.png"/><pic:cNvPicPr/></pic:nvPicPr>'
                '<pic:blipFill><a:blip xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="rIdLogo"/>'
                '<a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%s" cy="%s"/></a:xfrm>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
                '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
                % (cx, cy, cx, cy)
            )

        prev_blank = False
        jc_map = {"left": "left", "center": "center", "right": "right", "justify": "both"}
        tabs_xml = (
            '<w:tabs>'
            '<w:tab w:val="left" w:pos="3600"/>'
            '<w:tab w:val="left" w:pos="6400"/>'
            '<w:tab w:val="right" w:pos="9900"/>'
            '</w:tabs>'
        )

        for r in range(1, last_row + 1):
            row_items = []
            has_bottom_rule = False
            c = 1
            while c <= max_col:
                merged = merge_map.get((r, c))
                if merged:
                    min_r, min_c, _max_r, max_c = merged
                    if c != min_c:
                        c += 1
                        continue
                    master = sheet.cell(min_r, min_c)
                    is_v_cont = r > min_r
                    span = max_c - min_c + 1
                else:
                    master = sheet.cell(r, c)
                    is_v_cont = False
                    span = 1

                if master.border and master.border.bottom and master.border.bottom.style:
                    has_bottom_rule = True

                text = "" if is_v_cont else format_cell_value(master)
                if text.strip():
                    row_items.append((c, text, master))
                c += span

            pb = '<w:pageBreakBefore/>' if r in page_break_rows else ""

            if not row_items:
                if has_bottom_rule:
                    body_parts.append(
                        '<w:p><w:pPr>%s<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="4" w:color="1F4E79"/></w:pBdr>'
                        '<w:spacing w:before="40" w:after="100"/></w:pPr></w:p>' % pb
                    )
                    prev_blank = False
                elif not prev_blank:
                    body_parts.append('<w:p><w:pPr>%s<w:spacing w:before="0" w:after="80"/></w:pPr></w:p>' % pb)
                    prev_blank = True
                continue

            prev_blank = False
            bdr_xml = (
                '<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="CCCCCC"/></w:pBdr>'
                if has_bottom_rule else ""
            )

            if len(row_items) == 1:
                _col, text, cell = row_items[0]
                jc = jc_map.get(getattr(cell.alignment, "horizontal", None), "left")
                rpr = run_props_xml(cell.font)
                for idx, line in enumerate(text.splitlines()):
                    line_pb = pb if idx == 0 else ""
                    line_bdr = bdr_xml if idx == len(text.splitlines()) - 1 else ""
                    body_parts.append(
                        '<w:p><w:pPr>%s%s<w:jc w:val="%s"/><w:spacing w:before="20" w:after="60"/></w:pPr>'
                        '<w:r><w:rPr>%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r></w:p>'
                        % (line_pb, line_bdr, jc, rpr, escape(line))
                    )
            else:
                # Multi-cell row: format cleanly with tab stops (no table grid)
                runs_xml = []
                for idx, (col_idx, text, cell) in enumerate(row_items):
                    rpr = run_props_xml(cell.font)
                    clean_text = " ".join(l.strip() for l in text.splitlines() if l.strip())
                    if idx > 0:
                        # If last item on a 3+ item price row (e.g. currency + amount), jump to right tab
                        if len(row_items) >= 3 and idx == len(row_items) - 1:
                            runs_xml.append("<w:r><w:tab/></w:r>")
                            if len(row_items) == 3:
                                runs_xml.append("<w:r><w:tab/></w:r>")
                        else:
                            runs_xml.append("<w:r><w:tab/></w:r>")
                    runs_xml.append(
                        '<w:r><w:rPr>%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r>'
                        % (rpr, escape(clean_text))
                    )
                body_parts.append(
                    '<w:p><w:pPr>%s%s%s<w:spacing w:before="20" w:after="50"/></w:pPr>%s</w:p>'
                    % (pb, tabs_xml, bdr_xml, "".join(runs_xml))
                )

        rels_extra = ""
        ct_extra = ""
        if logo_bytes:
            rels_extra = (
                '<Relationship Id="rIdLogo" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                'Target="media/image1.png"/>'
            )
            ct_extra = '<Default Extension="png" ContentType="image/png"/>'

        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            + "".join(body_parts)
            + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="864" w:right="864" w:bottom="864" w:left="864"/></w:sectPr>'
            "</w:body></w:document>"
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + ct_extra
            + '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>"
        )
        rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/>'
            "</Relationships>"
        )
        doc_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + rels_extra
            + "</Relationships>"
        )
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
            zf.writestr("_rels/.rels", rels_xml.encode("utf-8"))
            zf.writestr("word/document.xml", document_xml.encode("utf-8"))
            zf.writestr("word/_rels/document.xml.rels", doc_rels_xml.encode("utf-8"))
            if logo_bytes:
                zf.writestr("word/media/image1.png", logo_bytes)
        return output.getvalue()

    def _insert_unit_blocks(self, sheet, extra):
        original_merges = [
            (merged.min_row, merged.min_col, merged.max_row, merged.max_col)
            for merged in list(sheet.merged_cells.ranges)
        ]
        source_merges = [
            merge for merge in original_merges
            if merge[0] >= UNIT_BLOCK_START and merge[2] < UNIT_BLOCK_START + UNIT_BLOCK_HEIGHT
        ]
        for min_row, min_col, max_row, max_col in original_merges:
            sheet.unmerge_cells(
                start_row=min_row,
                start_column=min_col,
                end_row=max_row,
                end_column=max_col,
            )
        insert_at = UNIT_BLOCK_START + UNIT_BLOCK_HEIGHT
        shift = extra * UNIT_BLOCK_HEIGHT
        sheet.insert_rows(insert_at, shift)
        for block in range(extra):
            dest_start = insert_at + (block * UNIT_BLOCK_HEIGHT)
            for offset in range(UNIT_BLOCK_HEIGHT):
                source_row = UNIT_BLOCK_START + offset
                dest_row = dest_start + offset
                sheet.row_dimensions[dest_row].height = sheet.row_dimensions[source_row].height
                for col in range(1, 10):
                    source = sheet.cell(source_row, col)
                    dest = sheet.cell(dest_row, col)
                    dest.value = source.value
                    if source.has_style:
                        dest.font = copy(source.font)
                        dest.border = copy(source.border)
                        dest.fill = copy(source.fill)
                        dest.number_format = source.number_format
                        dest.protection = copy(source.protection)
                        dest.alignment = copy(source.alignment)
        for min_row, min_col, max_row, max_col in original_merges:
            if min_row >= insert_at:
                min_row += shift
                max_row += shift
            sheet.merge_cells(
                start_row=min_row,
                start_column=min_col,
                end_row=max_row,
                end_column=max_col,
            )
        for block in range(extra):
            dest_start = insert_at + (block * UNIT_BLOCK_HEIGHT)
            for min_row, min_col, max_row, max_col in source_merges:
                sheet.merge_cells(
                    start_row=min_row - UNIT_BLOCK_START + dest_start,
                    start_column=min_col,
                    end_row=max_row - UNIT_BLOCK_START + dest_start,
                    end_column=max_col,
                )

    def _fill_header(self, sheet):
        company = self.company_id or self.env.company
        sheet["D3"] = company.name or sheet["D3"].value
        address = ", ".join(part for part in [company.city, company.country_id.name] if part)
        if address:
            sheet["D4"] = address
        sheet["C9"] = format_date(self.env, self.offer_date) if self.offer_date else ""
        sheet["C10"] = self.ref_no or ""
        sheet["C12"] = self.partner_name or ""
        sheet["C13"] = self.partner_city or ""
        sheet["C15"] = self.project_name or ""
        sheet["E17"] = self.supply_title or ""
        sheet["B22"] = self.intro_units or ""
        sheet["B32"] = self.signer_name or ""
        sheet["B33"] = self.signer_title or ""

    def _fill_unit(self, sheet, unit, start):
        sheet["D%s" % start] = unit.spec_title or ""
        sheet["B%s" % (start + 2)] = unit.name or ""
        sheet["D%s" % (start + 4)] = unit.version or ""
        sheet["D%s" % (start + 5)] = unit.lift_type or ""
        sheet["D%s" % (start + 6)] = unit.elevator_count or ""
        sheet["D%s" % (start + 7)] = unit.design_compliance or ""
        sheet["D%s" % (start + 10)] = unit.load or ""
        sheet["D%s" % (start + 11)] = unit.speed or ""
        sheet["D%s" % (start + 12)] = unit.stops or ""
        sheet["D%s" % (start + 13)] = unit.travel or ""
        sheet["D%s" % (start + 14)] = unit.floor_designation or ""
        sheet["B%s" % (start + 15)] = "N. of Floors"
        sheet["D%s" % (start + 15)] = unit.floors or ""
        sheet["D%s" % (start + 17)] = unit.drive_type or ""
        sheet["D%s" % (start + 18)] = unit.starts_per_hour or ""
        sheet["D%s" % (start + 21)] = unit.control_type or ""
        sheet["D%s" % (start + 22)] = unit.operation or ""
        options = [line.strip() for line in (unit.options or "").splitlines() if line.strip()]
        for index in range(OPTION_ROWS):
            sheet["D%s" % (start + 23 + index)] = options[index] if index < len(options) else ""
        sheet["D%s" % (start + 40)] = unit.landing_panel_type or ""
        sheet["D%s" % (start + 41)] = unit.landing_panel_service or ""
        sheet["D%s" % (start + 42)] = unit.landing_panel_service_ends or ""
        sheet["D%s" % (start + 43)] = unit.landing_panel_finishing or ""
        sheet["D%s" % (start + 45)] = unit.landing_indicator_type or ""
        sheet["D%s" % (start + 46)] = unit.landing_indicator_finishing or ""
        sheet["D%s" % (start + 49)] = unit.entrances or ""
        sheet["D%s" % (start + 50)] = unit.car_front_wall or ""
        sheet["D%s" % (start + 51)] = unit.car_side_walls or ""
        sheet["D%s" % (start + 52)] = unit.car_rear_wall or ""
        sheet["D%s" % (start + 53)] = unit.car_operating_panel or ""
        sheet["D%s" % (start + 54)] = unit.mirror or ""
        sheet["D%s" % (start + 55)] = unit.handrail or ""
        sheet["D%s" % (start + 56)] = unit.platform or ""
        sheet["D%s" % (start + 57)] = unit.ceiling or ""
        sheet["D%s" % (start + 58)] = unit.lighting or ""
        sheet["D%s" % (start + 59)] = unit.car_size or ""
        sheet["D%s" % (start + 60)] = unit.car_sills or ""
        sheet["D%s" % (start + 63)] = unit.door_type or ""
        sheet["D%s" % (start + 64)] = unit.landing_door_sill or ""
        sheet["D%s" % (start + 65)] = unit.landing_door_finishing or ""
        sheet["D%s" % (start + 66)] = unit.car_door_finishing or ""
        sheet["D%s" % (start + 67)] = unit.door_size or ""
        sheet["D%s" % (start + 68)] = unit.door_protection or ""
        sheet["D%s" % (start + 71)] = unit.machine_room or ""
        sheet["D%s" % (start + 72)] = unit.shaft_size or ""
        sheet["D%s" % (start + 73)] = unit.overhead_height or ""
        sheet["D%s" % (start + 74)] = unit.pit_depth or ""
        sheet["D%s" % (start + 76)] = unit.power_supply or ""
        sheet["D%s" % (start + 77)] = unit.power_tolerance or ""
        sheet["D%s" % (start + 78)] = unit.shaft_light or ""

    def _fill_prices(self, sheet, offset):
        def row(number):
            return number + offset

        sheet["B%s" % row(116)] = self.price_heading or ""
        sheet["B%s" % row(120)] = self.material_for or ""
        sheet["F%s" % row(120)] = self.fob_usd or 0.0
        sheet["F%s" % row(123)] = self.inland_freight_etb or 0.0
        sheet["F%s" % row(124)] = self.transportation_etb or 0.0
        sheet["F%s" % row(126)] = self.customs_etb or 0.0
        sheet["F%s" % row(127)] = self.material_vat_etb or 0.0
        sheet["F%s" % row(129)] = self.total_material_etb or 0.0
        sheet["D%s" % row(132)] = self.install_for or ""
        sheet["F%s" % row(132)] = self.install_etb or 0.0
        sheet["F%s" % row(133)] = self.install_vat_etb or 0.0
        sheet["F%s" % row(135)] = self.total_install_etb or 0.0
        sheet["D%s" % row(137)] = self.grand_for or ""
        sheet["F%s" % row(138)] = self.grand_total_etb or 0.0
        sheet["B%s" % row(141)] = self.price_heading or ""
        sheet["D%s" % row(145)] = self.fob_usd or 0.0
        sheet["D%s" % row(148)] = self.exchange_date or ""
        sheet["D%s" % row(149)] = self.exchange_rate or 0.0
        sheet["B%s" % row(151)] = "Material payment"
        sheet["D%s" % row(151)] = self.pay_material_site_etb or self.pay_material_total_etb or 0.0
        sheet["E%s" % row(151)] = (self.pay_material_vat_etb or 0.0) + (self.pay_freight_vat_etb or 0.0)
        sheet["D%s" % row(155)] = self.pay_install_1_etb or 0.0
        sheet["E%s" % row(155)] = self.pay_install_1_vat_etb or 0.0
        sheet["D%s" % row(157)] = self.pay_install_2_etb or 0.0
        sheet["E%s" % row(157)] = self.pay_install_2_vat_etb or 0.0
        sheet["D%s" % row(159)] = self.pay_install_3_etb or 0.0
        sheet["E%s" % row(159)] = self.pay_install_3_vat_etb or 0.0
        sheet["B%s" % row(169)] = self.delivery_months or ""


class TeimLiftOfferUnit(models.Model):
    _name = "teim.lift.offer.unit"
    _description = "Lift Quotation Offer Unit"
    _order = "sequence, id"

    offer_id = fields.Many2one(
        comodel_name="teim.lift.offer",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=1)
    name = fields.Char(string="Lift", required=True, default="LIFT A")
    site_lift_id = fields.Many2one(comodel_name="teim.site.lift", string="Site Lift")
    spec_title = fields.Char(string="Specification For")
    lock_spec_title = fields.Boolean()
    version = fields.Char()
    lock_version = fields.Boolean()
    lift_type = fields.Char(string="Type of Lift")
    lock_lift_type = fields.Boolean()
    elevator_count = fields.Char(string="N. of Elevator", default="One")
    lock_elevator_count = fields.Boolean()
    design_compliance = fields.Char(string="Design Compliance")
    load = fields.Char()
    lock_load = fields.Boolean()
    speed = fields.Char()
    lock_speed = fields.Boolean()
    stops = fields.Char(string="N. of Stops")
    lock_stops = fields.Boolean()
    floors = fields.Integer(string="No. of Floors")
    lock_floors = fields.Boolean()
    travel = fields.Char(string="T. Travel")
    lock_travel = fields.Boolean()
    floor_designation = fields.Char(string="Floor Designation")
    lock_floor_designation = fields.Boolean()
    drive_type = fields.Char(string="Drive Type")
    lock_drive_type = fields.Boolean()
    starts_per_hour = fields.Char(string="Starts per hour")
    control_type = fields.Char(string="Control Type")
    lock_control_type = fields.Boolean()
    operation = fields.Char()
    lock_operation = fields.Boolean()
    options = fields.Text(string="Options")
    landing_panel_type = fields.Char(string="Landing Panel Type")
    landing_panel_service = fields.Char(string="Landing Panel Service")
    landing_panel_service_ends = fields.Char(string="Landing Panel End Floors")
    landing_panel_finishing = fields.Char(string="Landing Panel Finishing")
    landing_indicator_type = fields.Char(string="Landing Indicator Type")
    landing_indicator_finishing = fields.Char(string="Landing Indicator Finishing")
    entrances = fields.Char(string="N. of Entrances")
    lock_entrances = fields.Boolean()
    car_front_wall = fields.Char(string="Front Wall")
    car_side_walls = fields.Char(string="Side Walls")
    car_rear_wall = fields.Char(string="Rear Wall")
    car_operating_panel = fields.Char(string="Car Operating Panel")
    mirror = fields.Char()
    handrail = fields.Char()
    platform = fields.Char()
    ceiling = fields.Char()
    lighting = fields.Char()
    car_size = fields.Char(string="Car Size")
    lock_car_size = fields.Boolean()
    car_sills = fields.Char(string="Sills")
    door_type = fields.Char(string="Door Type")
    lock_door_type = fields.Boolean()
    landing_door_sill = fields.Char(string="Landing Door Sill")
    landing_door_finishing = fields.Char(string="Landing Door Finishing")
    car_door_finishing = fields.Char(string="Car Door Finishing")
    door_size = fields.Char(string="Door Size")
    lock_door_size = fields.Boolean()
    door_protection = fields.Char(string="Protection")
    machine_room = fields.Char(string="Machine Room")
    lock_machine_room = fields.Boolean()
    shaft_size = fields.Char(string="Shaft Size")
    lock_shaft_size = fields.Boolean()
    overhead_height = fields.Char(string="Overhead Height")
    lock_overhead_height = fields.Boolean()
    pit_depth = fields.Char(string="Pit Depth")
    lock_pit_depth = fields.Boolean()
    power_supply = fields.Char(string="Power Supply")
    lock_power_supply = fields.Boolean()
    power_tolerance = fields.Char(string="Tolerance")
    shaft_light = fields.Char(string="Light")

    def _refresh_from_lead(self):
        for unit in self:
            values = unit._system_values()
            updates = {}
            for field_name, (value, locked) in values.items():
                lock_name = "lock_%s" % field_name
                if lock_name in unit._fields:
                    updates[lock_name] = locked
                if locked:
                    updates[field_name] = value
                elif not _filled(unit[field_name]) and _filled(value):
                    updates[field_name] = value
            if updates:
                unit.write(updates)

    def _system_values(self):
        self.ensure_one()
        lead = self.offer_id.lead_id
        lift = self.site_lift_id
        model = ((lift.tech_model.name if lift and lift.tech_model else "") or lead.tech_model.name or (lead.eb_model.name if lead.eb_model else ""))
        brand = ((lift.tech_brand.name if lift and lift.tech_brand else "") or lead.tech_brand.name or "")
        product_line = _selection_label(lead, "site_product_line")
        version_parts = [part for part in [brand, model] if part]
        version = " ".join(version_parts)
        if product_line:
            short_line = "MRL" if lead.site_product_line == "mrl" else "MRA"
            version = ("%s - %s" % (version, short_line)).strip(" -")
        category = ""
        if lift and lift.elevator_category:
            category = CATEGORY_LABELS.get(lift.elevator_category, "")
        if not category:
            category = CATEGORY_LABELS.get(lead.site_elevator_category) or (
                lead.tech_elevator_type.name if lead.tech_elevator_type else ""
            )
        capacity_kg = (lift.tech_capacity_kg if lift else 0.0) or lead.tech_capacity_kg
        load = ""
        if capacity_kg:
            load = "%sKg" % int(capacity_kg)
            persons = (lift.tech_capacity_persons if lift else 0) or lead.tech_capacity_persons
            if persons:
                load = "%s / %s passengers" % (load, persons)
        elif lead.eb_capacity:
            load = lead.eb_capacity
        speed_ms = (lift.tech_speed_ms if lift else 0.0) or lead.tech_speed_ms
        speed = ("%s m/s" % speed_ms) if speed_ms else ""
        landing_count = len(lift.landing_ids) if lift else 0
        breakdown_floors = 0
        breakdown_capacity = ""
        if lead.eb_unit_line_ids:
            breakdown = lead.eb_unit_line_ids.sorted("sequence")
            index = max(self.sequence - 1, 0)
            if index < len(breakdown):
                breakdown_floors = breakdown[index].floors or 0
                breakdown_capacity = breakdown[index].capacity or ""
        stops_count = landing_count or (lift.tech_stops if lift else 0) or lead.tech_stops or (lift.tech_floors if lift else 0) or lead.tech_floors or breakdown_floors
        stops = ""
        if stops_count:
            stops = "%s all in line" % stops_count
        floors_count = (lift.tech_floors if lift else 0) or landing_count or breakdown_floors or lead.tech_floors or 0
        if breakdown_capacity and not load:
            load = breakdown_capacity
        travel = ""
        if lift and lift.travel_height:
            travel = "%s" % lift.travel_height
        elif lift and lift.total_travel:
            travel = "%.1f m" % (lift.total_travel / 1000.0)
        floors = []
        if lift:
            floors = [landing.floor_designation for landing in lift.landing_ids.sorted("sequence") if landing.floor_designation]
        floor_designation = ", ".join(floors) if floors else ((lift.floor_levels if lift else False) or lead.site_floor_levels or "")
        arrangement = ""
        if lift and lift.arrangement:
            arrangement = _selection_label(lift, "arrangement")
        elif lead.site_arrangement:
            arrangement = _selection_label(lead, "site_arrangement")
        control = ("Scalable controller– %s" % arrangement) if arrangement else ""
        operation = ("%s Full Collective Selective" % arrangement) if arrangement else ""
        landing_doors = (lift.tech_landing_doors if lift else 0) or lead.tech_landing_doors
        entrances = str(landing_doors or landing_count or "")
        cabin_width = (lift.tech_cabin_width if lift else 0.0) or lead.tech_cabin_width
        cabin_depth = (lift.tech_cabin_depth if lift else 0.0) or lead.tech_cabin_depth
        cabin_height = (lift.tech_cabin_height if lift else 0.0) or lead.tech_cabin_height
        car_size = ""
        if cabin_width and cabin_depth and cabin_height:
            car_size = "%smm x %smm x %smm (W x D x H)" % (
                int(cabin_width),
                int(cabin_depth),
                int(cabin_height),
            )
        door_type = DOOR_LABELS.get((lift.tech_door_type if lift else False) or lead.tech_door_type, "")
        door_width = (lift.door_opening_width if lift else 0.0) or lead.site_door_opening_width
        door_height = (lift.door_opening_height if lift else 0.0) or lead.site_door_opening_height
        door_size = ""
        if door_width and door_height:
            door_size = "Clear Opening %smm x %smm (W x H)" % (
                int(door_width),
                int(door_height),
            )
        machine_room = ""
        if lead.site_product_line == "mrl":
            machine_room = "Machine Room Less"
        elif lead.site_product_line == "mra":
            machine_room = "With Machine Room"
        elif lead.site_machine_room_available:
            machine_room = "With Machine Room"
        shaft_width = (lift.tech_shaft_width if lift else 0.0) or (lift.shaft_width if lift else 0.0) or lead.tech_shaft_width or lead.site_shaft_width
        shaft_depth = (lift.tech_shaft_depth if lift else 0.0) or (lift.shaft_depth if lift else 0.0) or lead.tech_shaft_depth or lead.site_shaft_depth
        shaft_size = ""
        if shaft_width and shaft_depth:
            shaft_size = "%smm x %smm (W x D)" % (int(shaft_width), int(shaft_depth))
        overhead_height = (lift.overhead_height if lift else 0.0) or lead.site_overhead_height
        pit_depth = (lift.pit_depth if lift else 0.0) or lead.site_pit_depth
        overhead = ("%smm" % int(overhead_height)) if overhead_height else ""
        pit = ("%smm" % int(pit_depth)) if pit_depth else ""
        spec_title = ""
        if model and capacity_kg:
            spec_title = "%s / %sKg" % (model, int(capacity_kg))
        elif model or load:
            spec_title = model or load
        return {
            "spec_title": (spec_title, _filled(spec_title)),
            "version": (version, _filled(version)),
            "lift_type": (category, _filled(category)),
            "elevator_count": ("One", True),
            "load": (load, _filled(load)),
            "speed": (speed, _filled(speed)),
            "stops": (stops, _filled(stops)),
            "floors": (floors_count, _filled(floors_count)),
            "travel": (travel, _filled(travel)),
            "floor_designation": (floor_designation, _filled(floor_designation)),
            "drive_type": (lead.tech_drive_type.name if lead.tech_drive_type else "", _filled(lead.tech_drive_type)),
            "control_type": (control, _filled(control)),
            "operation": (operation, _filled(operation)),
            "entrances": (entrances, _filled(entrances)),
            "car_size": (car_size, _filled(car_size)),
            "door_type": (door_type, _filled(door_type)),
            "door_size": (door_size, _filled(door_size)),
            "machine_room": (machine_room, _filled(machine_room)),
            "shaft_size": (shaft_size, _filled(shaft_size)),
            "overhead_height": (overhead, _filled(overhead)),
            "pit_depth": (pit, _filled(pit)),
            "power_supply": (lead.site_power_supply or "", _filled(lead.site_power_supply)),
        }


class CrmLead(models.Model):
    _inherit = "crm.lead"

    lift_offer_ids = fields.One2many(
        comodel_name="teim.lift.offer",
        inverse_name="lead_id",
        string="Lift Offers",
    )
    lift_offer_count = fields.Integer(compute="_compute_lift_offer_count")

    def _compute_lift_offer_count(self):
        for lead in self:
            lead.lift_offer_count = len(lead.lift_offer_ids)

    def action_generate_offer(self):
        self.ensure_one()
        if not self.is_elevator_crm:
            raise UserError(_("Generate Offer is available on elevator client requests."))
        offer = self.lift_offer_ids[:1]
        if not offer:
            offer = self.env["teim.lift.offer"].create({"lead_id": self.id})
        offer._refresh_from_lead()
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Offer"),
            "res_model": "teim.lift.offer",
            "res_id": offer.id,
            "view_mode": "form",
            "target": "current",
        }
