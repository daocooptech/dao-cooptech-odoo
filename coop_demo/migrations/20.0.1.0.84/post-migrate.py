# -*- coding: utf-8 -*-
"""Характеристика «Без химии» убрана (владелец 01.12.2026).

Её выдумало наполнение: значение ставилось по жребию, ни на что не
опираясь, и висело даже у живой птицы. Снимаем значения у объявлений,
привязки к рубрикам и саму характеристику.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("UPDATE coop_resource SET attrs = attrs - 'organic' "
               "WHERE attrs ? 'organic'")
    cleared = cr.rowcount
    env = api.Environment(cr, SUPERUSER_ID, {})
    attribute = env['coop.attribute'].with_context(active_test=False).search(
        [('code', '=', 'organic')])
    env['coop.attribute.assignment'].search(
        [('attribute_id', 'in', attribute.ids)]).unlink()
    env['coop.resource'].invalidate_model(['attrs'])
    attribute.unlink()
    _logger.info('«Без химии»: значений снято %s, характеристик удалено %s',
                 cleared, len(attribute))
