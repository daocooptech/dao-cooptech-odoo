# -*- coding: utf-8 -*-
"""Позиции отправленных заказов узнают своё объявление (решения 718 и 529).

До этой правки у строки сделки не было ссылки на объявление: сделка из
нескольких позиций держала предмет только в `resource_id`, а там при
нескольких позициях пусто. Из-за этого доли совладельцев такого заказа не
снимались вовсе — делить было нечего.

Здесь, одним прогоном: у сделок из заказов строка получает объявление, а
затем по каждой позиции снимаются доли совладельцев. Сделки, где доли уже
сняты (одна позиция, отклик), не трогаем.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    deals = env['coop.deal'].sudo().with_context(tracking_disable=True).search(
        [('from_cart', '=', True)])
    if not deals:
        return
    Resource = env['coop.resource'].sudo()
    filled = 0
    for line in deals.line_ids.filtered(lambda l: not l.resource_id):
        seller = line.deal_id.party_a_id
        resource = Resource.search([
            ('name', '=', line.name), ('owner_id', '=', seller.id),
            ('state', '=', 'published')], limit=1)
        if not resource:
            resource = Resource.search([
                ('name', '=', line.name), ('owner_id', '=', seller.id)], limit=1)
        if resource:
            line.resource_id = resource.id
            filled += 1
    snapshots = deals.filtered(lambda d: not d.share_ids)
    snapshots._coop_snapshot_shares()
    _logger.info('Заказы у продавцов: позициям найдено объявление у %s, '
                 'доли сняты у %s сделок', filled, len(snapshots.filtered('share_ids')))
