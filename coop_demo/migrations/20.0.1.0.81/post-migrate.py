# -*- coding: utf-8 -*-
"""Отзывы витрины для «Аналитики → Доверие» (задача 494): 130 завершённых
сделок dashkevich за год с отзывами обеих сторон."""
from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_showcase_trust


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    load_showcase_trust.load_showcase_trust(env)
