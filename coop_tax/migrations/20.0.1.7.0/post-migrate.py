# -*- coding: utf-8 -*-
"""Правило распределения по уставу у кооперативов (решение 542)."""
from odoo import SUPERUSER_ID, api

from odoo.addons.coop_tax.hooks import demo_charter_rules


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {
        'tracking_disable': True, 'mail_create_nolog': True, 'mail_notrack': True})
    demo_charter_rules(env)
