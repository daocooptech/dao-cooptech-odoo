# -*- coding: utf-8 -*-
"""Совместные ресурсы — решение 529 (№ 345).

Около полутора сотен объявлений, которые в жизни часто бывают общими:
техника, оборудование, транспорт, склады, помещения, земля. У каждого —
от двух до четырёх совладельцев из того же города, доли разные
(50/50, 60/40, 51/49, трое поровну, 70/20/10, четверо по четверти…),
полномочие ставить цену — не у всех. Главный участник витрины —
совладелец в дюжине чужих и разместил несколько своих общих.

Сделки по этим ресурсам получают снимок долей (`_coop_snapshot_shares`)
— во всех состояниях, какие у них уже есть: черновики, идущие,
завершённые, отменённые, спорные.

Прогон один: если у наполнения совместные ресурсы уже есть, ничего не
делается.
"""
import logging
import random

from .demo_only import DEMO

_logger = logging.getLogger(__name__)

WORDS = ('техник', 'оборудован', 'транспорт', 'склад', 'помещен', 'земл',
         'гараж', 'станок', 'трактор', 'прицеп', 'автомоб', 'грузов',
         'бокс', 'ангар', 'теплиц', 'пилорам', 'экскаватор', 'погрузчик',
         'генератор', 'комбайн', 'мастерск', 'цех', 'участок', 'катер')

SPLITS = [
    (50, 50), (60, 40), (51, 49), (70, 30), (75, 25), (55, 45),
    (34, 33, 33), (40, 30, 30), (50, 25, 25), (70, 20, 10), (45, 35, 20),
    (25, 25, 25, 25), (40, 20, 20, 20), (30, 30, 20, 20),
    (33.34, 33.33, 33.33), (62.5, 37.5),
]
TARGET = 150


def _matches(resource):
    text = ('%s %s' % (resource.name or '', resource.category_id.complete_name or '')).lower()
    return any(w in text for w in WORDS)


def load_co_owners(env, login='dashkevich'):
    Resource = env['coop.resource'].sudo().with_context(tracking_disable=True)
    if 'share_ids' not in Resource._fields:
        return 0
    base = DEMO + [('listing_type', '=', 'offer')]
    if Resource.search_count(base + [('share_ids', '!=', False)], limit=1):
        return 0
    rng = random.Random(529)
    showcase = env['res.users'].sudo().search([('login', '=', login)], limit=1).partner_id

    pool = Resource.search(base + [('owner_id', '!=', False)], order='id')
    picked = pool.filtered(_matches)
    if len(picked) < TARGET:
        rest = (pool - picked).ids
        rng.shuffle(rest)
        picked |= Resource.browse(rest[:TARGET - len(picked)])
    ids = picked.ids
    rng.shuffle(ids)
    picked = Resource.browse(ids[:TARGET])

    people = env['res.partner'].sudo().search(
        [('coop_is_participant', '=', True)], order='id')
    by_city = {}
    for partner in people:
        by_city.setdefault(partner.city or '', []).append(partner)

    mine_owned = Resource.search(base + [('owner_id', '=', showcase.id)], limit=6) \
        if showcase else Resource.browse()
    showcase_in = set(picked[:12].ids) if showcase else set()

    count = 0
    for resource in picked | mine_owned:
        split = list(rng.choice(SPLITS))
        owner = resource.owner_id
        candidates = [p for p in by_city.get(resource.city or '', []) if p != owner]
        if len(candidates) < len(split) - 1:
            candidates = [p for p in people if p != owner]
        co = rng.sample(candidates, len(split) - 1)
        if resource.id in showcase_in and showcase != owner and showcase not in co:
            co[0] = showcase
        # Владельцу объявления — крупнейшая доля чаще всего, но не всегда:
        # бывает, что размещает тот, у кого меньшая часть, а распоряжается
        # тем не менее он.
        if rng.random() < 0.8:
            split.sort(reverse=True)
        rows = [(owner, split[0], True)] + [
            (p, pct, rng.random() < 0.65) for p, pct in zip(co, split[1:])]
        resource.write({'share_ids': [(0, 0, {
            'partner_id': p.id, 'share_pct': pct, 'can_manage': manage})
            for p, pct, manage in rows]})
        count += 1

    deals = env['coop.deal'].sudo().with_context(
        tracking_disable=True, coop_demo_quiet=True).search(
        [('resource_id', 'in', (picked | mine_owned).ids)])
    deals._coop_snapshot_shares()
    _logger.info('Совместные ресурсы: %s, сделок с долями: %s',
                 count, len(deals.filtered('share_ids')))
    return count


# Состояния сделок по совместным ресурсам: больше завершённых и идущих,
# но есть и обращения, и отменённые, и спорные — у каждого своя вкладка
# «Выручка по долям» (получено — только по завершённым и части идущих).
STATES = (['done'] * 34 + ['active'] * 16 + ['acceptance'] * 8 + ['agreed'] * 10
          + ['draft'] * 12 + ['lead'] * 10 + ['cancelled'] * 10 + ['disputed'] * 6)
WAYS = {'rent': ('Арендодатель', 'Арендатор'), 'sale': ('Продавец', 'Покупатель')}


def load_co_owned_deals(env, target=130):
    """Сделки по совместным ресурсам — до ~150 вместе с уже бывшими.

    Своих сделок у этих объявлений в наполнении почти не было (двадцать
    на полторы сотни ресурсов), и вкладка «Выручка по долям» оставалась
    бы редкостью. Покупатель — участник из того же города, даты — за
    последние полгода, суммы — от цены объявления. Прогон один."""
    from datetime import timedelta
    from odoo import fields
    Deal = env['coop.deal'].sudo().with_context(
        tracking_disable=True, coop_demo_quiet=True, mail_create_nolog=True)
    if 'share_ids' not in Deal._fields:
        return 0
    if Deal.search_count([('share_ids', '!=', False)]) >= target:
        return 0
    rng = random.Random(5290)
    resources = env['coop.resource'].sudo().search(
        DEMO + [('co_owned', '=', True)], order='id')
    people = env['res.partner'].sudo().search(
        [('coop_is_participant', '=', True)], order='id')
    by_city = {}
    for partner in people:
        by_city.setdefault(partner.city or '', []).append(partner)
    today = fields.Date.context_today(Deal)
    states = list(STATES)
    rng.shuffle(states)
    made = 0
    for i, state in enumerate(states):
        resource = resources[i % len(resources)]
        owner = resource.owner_id
        buyers = [p for p in by_city.get(resource.city or '', [])
                  if p not in resource.share_ids.partner_id] or \
                 [p for p in people if p not in resource.share_ids.partner_id]
        buyer = rng.choice(buyers)
        way = 'rent' if resource.ownership_kind == 'use' else 'sale'
        price = resource.price or rng.choice([18000, 45000, 120000, 350000, 900000])
        amount = round(price * rng.choice([1, 1, 1, 2, 3, 0.9, 1.1]), -2) or 10000
        started = today - timedelta(days=rng.randint(5, 180))
        signed = state not in ('lead', 'draft', 'cancelled') or rng.random() < 0.3
        vals = {
            'name': resource.name, 'subject': 'resource', 'way': way,
            'party_a_id': owner.id, 'party_b_id': buyer.id,
            'role_a': WAYS[way][0], 'role_b': WAYS[way][1],
            'resource_id': resource.id, 'city': resource.city or '',
            'amount': amount, 'state': state,
            'signed_on': started if signed else False,
        }
        if state in ('done', 'cancelled'):
            vals['closed_on'] = min(today, started + timedelta(days=rng.randint(3, 40)))
        deal = Deal.create(vals)
        if state in ('done', 'active', 'acceptance', 'disputed'):
            parts = 1 if state == 'done' or rng.random() < 0.5 else 2
            for n in range(parts):
                paid = state == 'done' or n == 0
                env['coop.deal.payment'].sudo().with_context(tracking_disable=True).create({
                    'deal_id': deal.id,
                    'name': 'Оплата' if parts == 1 else 'Платёж %s из 2' % (n + 1),
                    'payer_id': buyer.id, 'payee_id': owner.id,
                    'due_on': started + timedelta(days=10 + 30 * n),
                    'amount': round(amount / parts, 2),
                    'state': 'paid' if paid else 'planned',
                    'paid_on': started + timedelta(days=7 + 30 * n) if paid else False,
                })
        made += 1
    _logger.info('Сделки по совместным ресурсам: заведено %s', made)
    return made
