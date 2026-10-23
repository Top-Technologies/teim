from odoo import api, models


class ResGroups(models.Model):
    _inherit = "res.groups"

    @api.model
    def _teim_grant_technician_fsm(self):
        technician = self.env.ref("teim.teim_group_technician", raise_if_not_found=False)
        fsm_user = self.env.ref("industry_fsm.group_fsm_user", raise_if_not_found=False)
        if technician and fsm_user:
            technician.sudo()._apply_group(fsm_user)
