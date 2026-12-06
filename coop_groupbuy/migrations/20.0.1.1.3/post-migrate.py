# -*- coding: utf-8 -*-
"""Решение 532: оргсбор теперь наценка к цене поставщика, десятая его
часть — комиссия платформы. Хранимая разбивка цены и сумм заказов
пересчитывается: смена формулы сама её не трогает."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    buys = env['coop.groupbuy'].with_context(active_test=False).search([])
    env.add_to_compute(buys._fields['org_fee_amount'], buys)
    env.add_to_compute(buys._fields['supplier_price'], buys)
    env.add_to_compute(buys._fields['platform_fee_amount'], buys)
    orders = env['coop.groupbuy.order'].search([])
    for name in ('supplier_amount', 'fee_amount', 'platform_fee_amount'):
        env.add_to_compute(orders._fields[name], orders)
    env.flush_all()
