# -*- coding: utf-8 -*-
"""Обращения «Сообщить об ошибке» — 25 штук (№ 478, 01.12.2026). Идемпотентно."""
from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_support


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    load_support.load_support(env)
