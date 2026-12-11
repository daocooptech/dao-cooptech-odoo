# -*- coding: utf-8 -*-
"""Заказы у продавцов с совместными позициями (решения 718 и 529).

Наполнение заказов завёл `load_cart`, когда в одной сделке почти всегда
стояла одна позиция, а совместных ресурсов среди них не было вовсе — блок
«Выручка по долям» было не на чем показать. Здесь добавляются заказы у
продавцов, у которых есть совместный продажный ресурс: 2–4 позиции одной
сделкой, как это делает участник.

Повторяемо: `add_orders` выходит, если доли в заказах уже есть.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.coop_demo.data import load_cart
    added = load_cart.add_orders(env)
    _logger.info('Заказы у продавцов: добавлено %s заказов', added)
