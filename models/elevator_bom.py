from odoo import api, fields, models, _
from odoo.exceptions import UserError


class TeimElevatorBomLine(models.Model):
    _name = "teim.elevator.bom.line"
    _description = "Elevator BOM Line"
    _order = "category, id"

    elevator_project_id = fields.Many2one(
        comodel_name="teim.elevator.project",
        string="Elevator Project",
        required=True,
        ondelete="cascade",
        index=True,
    )
    unit_id = fields.Many2one(
        comodel_name="teim.elevator.unit",
        string="Lift Unit",
        ondelete="cascade",
        index=True,
    )
    product_id = fields.Many2one(
        comodel_name="product.product",
        string="Product",
        required=True,
    )
    category = fields.Selection(
        selection=[
            ("main_equipment", "Main Equipment"),
            ("cabin", "Cabin"),
            ("doors", "Doors"),
            ("electrical", "Electrical"),
            ("safety", "Safety"),
            ("mechanical", "Mechanical"),
            ("consumables", "Consumables"),
        ],
        string="Category",
        required=True,
        default="main_equipment",
    )
    qty_required = fields.Float(string="Qty Required", default=1.0)
    qty_purchased = fields.Float(
        string="Qty Purchased",
        compute="_compute_quantities",
        store=True,
    )
    qty_received = fields.Float(
        string="Qty Received",
        compute="_compute_quantities",
        store=True,
    )
    qty_issued = fields.Float(
        string="Qty Issued to Site",
        compute="_compute_quantities",
        store=True,
    )
    qty_installed = fields.Float(
        string="Qty Installed",
        compute="_compute_quantities",
        store=True,
    )
    qty_remaining = fields.Float(
        string="Qty Remaining",
        compute="_compute_quantities",
        store=True,
    )
    pipeline_stage = fields.Selection(
        selection=[
            ("required", "Required"),
            ("purchased", "Purchased"),
            ("received", "Received"),
            ("issued", "Issued to Site"),
            ("installed", "Installed"),
            ("complete", "Complete"),
        ],
        string="Pipeline Stage",
        compute="_compute_pipeline_stage",
        store=True,
    )
    purchase_line_ids = fields.One2many(
        comodel_name="purchase.order.line",
        inverse_name="teim_bom_line_id",
        string="Purchase Lines",
    )
    stock_move_ids = fields.One2many(
        comodel_name="stock.move",
        inverse_name="teim_bom_line_id",
        string="Stock Moves",
    )
    company_id = fields.Many2one(
        related="elevator_project_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        related="elevator_project_id.currency_id",
        store=True,
        readonly=True,
    )
    uom_id = fields.Many2one(
        related="product_id.uom_id",
        readonly=True,
    )

    @api.depends(
        "qty_required",
        "qty_purchased",
        "qty_received",
        "qty_issued",
        "qty_installed",
    )
    def _compute_pipeline_stage(self):
        for line in self:
            if line.qty_installed >= line.qty_required and line.qty_required:
                line.pipeline_stage = "complete"
            elif line.qty_installed > 0:
                line.pipeline_stage = "installed"
            elif line.qty_issued > 0:
                line.pipeline_stage = "issued"
            elif line.qty_received > 0:
                line.pipeline_stage = "received"
            elif line.qty_purchased > 0:
                line.pipeline_stage = "purchased"
            else:
                line.pipeline_stage = "required"

    @api.depends(
        "qty_required",
        "purchase_line_ids.product_qty",
        "purchase_line_ids.qty_received",
        "stock_move_ids.state",
        "stock_move_ids.product_uom_qty",
        "stock_move_ids.teim_is_installed",
        "stock_move_ids.picking_id.teim_picking_purpose",
    )
    def _compute_quantities(self):
        for line in self:
            line.qty_purchased = sum(line.purchase_line_ids.mapped("product_qty"))
            line.qty_received = sum(line.purchase_line_ids.mapped("qty_received"))
            done_moves = line.stock_move_ids.filtered(lambda m: m.state == "done")
            issue_moves = done_moves.filtered(
                lambda m: m.picking_id.teim_picking_purpose == "issue_site"
            )
            install_moves = done_moves.filtered(
                lambda m: m.teim_is_installed or m.picking_id.teim_picking_purpose == "install"
            )
            line.qty_issued = sum(issue_moves.mapped("product_uom_qty"))
            line.qty_installed = sum(install_moves.mapped("product_uom_qty"))
            line.qty_remaining = max(line.qty_required - line.qty_installed, 0.0)

    def _teim_recompute_from_moves(self):
        self.invalidate_recordset([
            "qty_purchased", "qty_received", "qty_issued",
            "qty_installed", "qty_remaining", "pipeline_stage",
        ])

    def _get_stock_locations(self):
        self.ensure_one()
        project = self.elevator_project_id
        warehouse_loc = self.env.ref("stock.stock_location_stock", raise_if_not_found=False)
        if not warehouse_loc:
            warehouse_loc = self.env["stock.location"].search([
                ("usage", "=", "internal"),
                ("company_id", "in", [project.company_id.id, False]),
            ], limit=1)
        site_loc = project.site_location_id
        if not site_loc:
            site_loc = self.env["stock.location"].browse(
                project._teim_get_or_create_site_location()
            )
            project.site_location_id = site_loc.id
        return warehouse_loc, site_loc

    def _create_teim_picking(self, purpose, qty, dest_is_install=False):
        self.ensure_one()
        src, dest = self._get_stock_locations()
        if purpose == "issue_site":
            location_src, location_dest = src, dest
        else:
            location_src, location_dest = dest, self.env["stock.location"].search([
                ("usage", "=", "customer"),
                ("company_id", "in", [self.company_id.id, False]),
            ], limit=1) or dest
        picking_type = self.env["stock.picking.type"].search([
            ("code", "=", "internal"),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not picking_type:
            raise UserError(_("No internal picking type configured."))
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id,
            "location_id": location_src.id,
            "location_dest_id": location_dest.id,
            "origin": f"{self.elevator_project_id.name} / {self.product_id.display_name}",
            "teim_elevator_project_id": self.elevator_project_id.id,
            "teim_picking_purpose": purpose,
            "company_id": self.company_id.id,
        })
        self.env["stock.move"].create({
            "description_picking": self.product_id.display_name,
            "product_id": self.product_id.id,
            "product_uom_qty": qty,
            "product_uom": self.product_id.uom_id.id,
            "location_id": location_src.id,
            "location_dest_id": location_dest.id,
            "picking_id": picking.id,
            "teim_bom_line_id": self.id,
            "teim_is_installed": dest_is_install,
            "company_id": self.company_id.id,
        })
        picking.action_confirm()
        return picking

    def action_issue_to_site(self):
        for line in self:
            qty = max(line.qty_received - line.qty_issued, 0.0)
            if qty <= 0:
                qty = max(line.qty_required - line.qty_issued, 0.0)
            if qty <= 0:
                raise UserError(_("No quantity available to issue for %s.") % line.product_id.display_name)
            line._create_teim_picking("issue_site", qty)

    def action_mark_installed(self):
        for line in self:
            qty = max(line.qty_issued - line.qty_installed, 0.0)
            if qty <= 0:
                raise UserError(_("No issued quantity left to install for %s.") % line.product_id.display_name)
            line._create_teim_picking("install", qty, dest_is_install=True)

    def action_generate_purchase_order(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Purchase Order"),
            "res_model": "teim.bom.purchase.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_elevator_project_id": self.elevator_project_id.id,
                "default_bom_line_ids": [(6, 0, self.ids)],
            },
        }
