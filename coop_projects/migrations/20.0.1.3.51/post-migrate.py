"""Решение 716: исполнителям задач — право «Табели: только свои» и карточка."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    tasks = env['project.task'].with_context(active_test=False).search([('user_ids', '!=', False)])
    tasks._coop_assignees_own_timesheets()
