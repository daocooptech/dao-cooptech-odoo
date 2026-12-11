# -*- coding: utf-8 -*-
"""Заказы у продавцов — решение 718 (уточняет 527), № 345.

Около полутора сотен позиций в собранных, ещё не отправленных заказах у
четырёх десятков участников — от одной до семи, у разных продавцов (у
каждого продавца — свой заказ); у части позиций объявление уже снято с
публикации (лежит серым). У главного участника витрины — четыре заказа:
девять позиций от четырёх продавцов, одна снята.

И заказы, которые уже отправили: тем же кодом (`_coop_make_deal`), по
сделке на продавца — потом разведены по состояниям: обращение,
переговоры, согласована, исполняется, завершена, отменена, спор. Прогон
один.
"""
import logging
import random
from datetime import timedelta

from odoo import fields

_logger = logging.getLogger(__name__)


def load_cart(env, login='dashkevich'):
    if 'coop.cart.line' not in env:
        return 0
    Line = env['coop.cart.line'].sudo()
    Deal = env['coop.deal'].sudo().with_context(tracking_disable=True)
    if Line.search_count([], limit=1) or Deal.search_count([('from_cart', '=', True)], limit=1):
        return 0
    rng = random.Random(527)
    showcase = env['res.users'].sudo().search([('login', '=', login)], limit=1).partner_id
    sale = env['coop.resource.method'].sudo().search([('code', '=', 'sale')])
    goods = env['coop.resource'].sudo().search([
        ('listing_type', '=', 'offer'), ('state', '=', 'published'),
        ('method_ids', 'in', sale.ids), ('price', '>', 0), ('price', '<=', 300000),
        ('create_uid', '=', 1)], order='id')
    # Снятые с публикации — любые предложения не в каталоге: продажных
    # среди закрытых в наполнении почти нет, а серой строке в заказе
    # способ передачи неважен.
    # Проданное, пока лежало в заказе: десяток товаров снимаем с
    # публикации — в заказах они остаются серыми строками.
    closed = goods[-12:]
    closed.write({'state': 'closed'})
    goods -= closed
    by_city = {}
    for resource in goods:
        by_city.setdefault(resource.city or '', []).append(resource)
    # Совместные ресурсы — чтобы в заказе было что делить по долям
    # (решения 529 и 718): без них «Выручка по долям» в демо пуста.
    shared = goods.filtered('co_owned')
    people = env['res.partner'].sudo().search(
        [('coop_is_participant', '=', True), ('is_company', '=', False)], order='id')
    buyers = [p for p in people if p != showcase]
    rng.shuffle(buyers)

    def fill(buyer, n, gone=0):
        pool = by_city.get(buyer.city or '', [])
        if len(pool) < n:
            pool = list(goods)
        items = [r for r in rng.sample(pool, min(n, len(pool))) if r.owner_id != buyer]
        # Заказ у продавца — это несколько позиций **одного** продавца
        # (решение 718). Раньше позиции набирались случайно, и в сделку
        # попадала одна позиция от каждого владельца: показывать было
        # нечего. Берём одного продавца и 2–4 его объявления, к ним —
        # ещё пару чужих, чтобы заказов было несколько.
        owners = {}
        for resource in by_city.get(buyer.city or '', []) or goods:
            if resource.owner_id != buyer:
                owners.setdefault(resource.owner_id, []).append(resource)
        if owners:
            seller = rng.choice(sorted(owners, key=lambda o: -len(owners[o]))[:12])
            items = rng.sample(owners[seller], min(rng.randint(2, 4), len(owners[seller])))
            extra = [r for r in rng.sample(pool, min(n, len(pool)))
                     if r.owner_id not in (buyer, seller)]
            items += extra[:2]
        # Хотя бы одна совместная позиция в заказе: иначе «Выручка по
        # долям» в демо не на чем показать (решение 529).
        if shared and not any(r.co_owned for r in items):
            pick = shared.filtered(lambda r: r.owner_id != buyer)
            if pick:
                items.append(rng.choice(pick))
        items += [r for r in rng.sample(list(closed), min(gone, len(closed)))
                  if r.owner_id != buyer]
        made = Line.browse()
        for resource in items:
            unit = (resource.price_unit_label or '').lower()
            # Несколько штук — только у недорогого: трактор в заказ
            # десятком не кладут.
            cheap = (resource.price or 0) < 5000
            qty = rng.choice([1, 1, 2, 3, 5, 10]) if cheap and unit in (
                'кг', 'шт.', 'шт', 'л', 'м²', 'м', '') else 1
            made |= Line.create({'partner_id': buyer.id, 'resource_id': resource.id,
                                 'quantity': qty})
        return made

    count = 0
    if showcase:
        # Девять позиций от четырёх владельцев: берём четырёх владельцев с
        # несколькими объявлениями — чтобы заказы у разных продавцов были видны.
        owners = {}
        for resource in goods:
            if resource.owner_id != showcase:
                owners.setdefault(resource.owner_id, []).append(resource)
        rich = sorted(owners, key=lambda o: -len(owners[o]))[:12]
        rng.shuffle(rich)
        rich.sort(key=lambda o: -min(len(owners[o]), 3))
        for owner, k in zip(rich[:4], (3, 2, 2, 1)):
            for resource in owners[owner][:k]:
                cheap = (resource.price or 0) < 5000
                Line.create({'partner_id': showcase.id, 'resource_id': resource.id,
                             'quantity': rng.choice([1, 2, 3]) if cheap else 1})
                count += 1
        if closed:
            Line.create({'partner_id': showcase.id, 'resource_id': closed[0].id})
            count += 1

    # Собранные, не отправленные заказы: 30 человек, от 1 до 7 позиций.
    for buyer in buyers[:30]:
        count += len(fill(buyer, rng.randint(1, 7), gone=1 if rng.random() < 0.2 else 0))

    # Отправленные заказы: ещё 20 человек — собрали и сразу отправили.
    states = ['lead'] * 10 + ['draft'] * 8 + ['agreed'] * 6 + ['active'] * 8 \
        + ['done'] * 12 + ['cancelled'] * 5 + ['disputed'] * 3
    rng.shuffle(states)
    today = fields.Date.context_today(Deal)
    deals = Deal.browse()
    for buyer in buyers[30:50]:
        lines = fill(buyer, rng.randint(2, 5))
        for owner, group in lines.grouped('owner_id').items():
            deals |= group._coop_make_deal(buyer, owner)
        lines.unlink()
    for deal, state in zip(deals, states * 3):
        started = today - timedelta(days=rng.randint(2, 120))
        vals = {'state': state}
        if state not in ('lead', 'draft', 'cancelled'):
            vals['signed_on'] = started
        if state in ('done', 'cancelled'):
            vals['closed_on'] = min(today, started + timedelta(days=rng.randint(3, 30)))
        deal.write(vals)
        pay = deal.payment_ids[:1]
        if pay:
            pay.due_on = started + timedelta(days=7)
            if state == 'done' or (state == 'active' and rng.random() < 0.5):
                pay.write({'state': 'paid', 'paid_on': started + timedelta(days=5)})
            elif state == 'cancelled':
                pay.state = 'cancelled'
            elif state in ('active', 'disputed', 'agreed') and pay.due_on < today:
                pay.state = 'overdue'
    _logger.info('Заказы у продавцов: позиций в собранных %s, отправлено %s', count, len(deals))
    return count


def add_orders(env, number=13):
    """Добавить отправленные заказы с совместными позициями — для миграции.

    Путь для уже наполненной базы: `load_cart` второй раз не работает (он
    выходит, если заказы есть), а показать деление выручки по долям
    (решения 529 и 718) надо. Берём продавцов, у которых есть совместный
    продажный ресурс, и заводим заказ из него и соседних его объявлений —
    одной сделкой, как это делает сам участник.

    Повторяемо: если в заказах уже есть доли, ничего не делает."""
    if 'coop.cart.line' not in env:
        return 0
    Deal = env['coop.deal'].sudo().with_context(tracking_disable=True)
    if Deal.search_count([('from_cart', '=', True), ('share_ids', '!=', False)], limit=1):
        return 0
    rng = random.Random(731)
    Resource = env['coop.resource'].sudo()
    Line = env['coop.cart.line'].sudo()
    sale = env['coop.resource.method'].sudo().search([('code', '=', 'sale')])
    shared = Resource.search([
        ('co_owned', '=', True), ('state', '=', 'published'),
        ('listing_type', '=', 'offer'), ('method_ids', 'in', sale.ids),
        ('price', '>', 0), ('price', '<=', 300000)], order='id')
    people = env['res.partner'].sudo().search(
        [('coop_is_participant', '=', True), ('is_company', '=', False)], order='id')
    states = ['lead', 'draft', 'agreed', 'active', 'done', 'cancelled', 'disputed']
    today = fields.Date.context_today(Deal)
    made = 0
    for index, resource in enumerate(shared):
        if made >= number:
            break
        seller = resource.owner_id
        others = Resource.search([
            ('owner_id', '=', seller.id), ('state', '=', 'published'),
            ('listing_type', '=', 'offer'), ('method_ids', 'in', sale.ids),
            ('price', '>', 0), ('id', '!=', resource.id)], order='price desc', limit=3)
        buyers = [p for p in people if p != seller]
        if not buyers:
            continue
        buyer = buyers[rng.randrange(len(buyers))]
        lines = Line.browse()
        for offer in resource | others:
            lines |= Line.create({'partner_id': buyer.id, 'resource_id': offer.id,
                                  'quantity': 1})
        line_set = lines
        deals = line_set._coop_make_deal(buyer, seller)
        line_set.sudo().unlink()
        state = states[index % len(states)]
        started = today - timedelta(days=rng.randint(2, 90))
        vals = {'state': state}
        if state not in ('lead', 'draft', 'cancelled'):
            vals['signed_on'] = started
        if state in ('done', 'cancelled'):
            vals['closed_on'] = min(today, started + timedelta(days=rng.randint(3, 30)))
        deals.write(vals)
        for deal in deals:
            pay = deal.payment_ids[:1]
            if pay:
                pay.due_on = started + timedelta(days=7)
                if state == 'done' or (state == 'active' and rng.random() < 0.5):
                    pay.write({'state': 'paid', 'paid_on': started + timedelta(days=5)})
                elif state == 'cancelled':
                    pay.state = 'cancelled'
        made += 1
    _logger.info('Заказы у продавцов: добавлено %s заказов с совместными позициями', made)
    return made
