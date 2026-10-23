from odoo import SUPERUSER_ID, api
from odoo.fields import Command


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    inspector = env.ref("teim.teim_group_senior_inspector", raise_if_not_found=False)
    engineer = env.ref("teim.teim_group_engineer", raise_if_not_found=False)
    technician = env.ref("teim.teim_group_technician", raise_if_not_found=False)
    pm = env.ref("teim.teim_group_pm", raise_if_not_found=False)
    if not (inspector and engineer and technician and pm):
        return
    inspector_cmds = []
    if technician in inspector.implied_ids:
        inspector_cmds.append(Command.unlink(technician.id))
    if engineer not in inspector.implied_ids:
        inspector_cmds.append(Command.link(engineer.id))
    if inspector_cmds:
        inspector.write({"implied_ids": inspector_cmds})
    pm_cmds = []
    if engineer in pm.implied_ids:
        pm_cmds.append(Command.unlink(engineer.id))
    if inspector not in pm.implied_ids:
        pm_cmds.append(Command.link(inspector.id))
    if pm_cmds:
        pm.write({"implied_ids": pm_cmds})
    inspector.write({
        "comment": (
            "Records SIAS / CPSI safety audits, with engineer access to every elevator project."
        ),
    })
