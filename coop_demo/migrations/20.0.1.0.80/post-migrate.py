# -*- coding: utf-8 -*-
"""Просмотры и избранное объявлений для «Аналитики → Объявления»
(задача 494, кусок 5б)."""
from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_showcase_listings


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    load_showcase_listings.load_showcase_listings(env)
