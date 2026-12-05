# -*- coding: utf-8 -*-
"""Совместные ресурсы с долями и снимки долей в их сделках (решение 529),
корзины участников и заказы из них (решение 527) — № 345. Один прогон: при уже заведённых совладельцах ничего не делает."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_cart, load_co_owners

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Совместные ресурсы — заведено: %s',
                 load_co_owners.load_co_owners(env))
    _logger.info('Сделки по совместным ресурсам — заведено: %s',
                 load_co_owners.load_co_owned_deals(env))
    _logger.info('Корзины — позиций: %s', load_cart.load_cart(env))
