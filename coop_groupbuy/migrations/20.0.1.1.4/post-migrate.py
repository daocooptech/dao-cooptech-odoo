# -*- coding: utf-8 -*-
"""Решение 674: комиссия платформы — 5 % оргсбора вместо 10 %.
Хранимые комиссии закупок и заказов пересчитываются."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    buys = env['coop.groupbuy'].with_context(active_test=False).search([])
    env.add_to_compute(buys._fields['platform_fee_amount'], buys)
    orders = env['coop.groupbuy.order'].search([])
    env.add_to_compute(orders._fields['platform_fee_amount'], orders)
    env.flush_all()
