# -*- coding: utf-8 -*-
"""Продажа токенов за рубли (решение 715): объявления и сделки.

Продают те, у кого токены на руках: держатели токенов платформы и токенов
проектов (с учётом графика разблокировки). Сделки во всех состояниях —
оплаченные (токены перешли), ждущие оплаты, не оплаченные в срок,
отменённые покупателем; объявления — продаются, проданы, сняты. dashkevich
и продаёт, и покупает, чтобы вкладки «Мои» под ним были не пусты.

Идемпотентно: второй прогон ничего не добавляет.
"""
import logging
import random
import zlib
from datetime import datetime, timedelta

from odoo import SUPERUSER_ID

_logger = logging.getLogger(__name__)

FLAG = 'coop_demo.token_sale_loaded'
TARGET_PLATFORM = 70
TARGET_PROJECT = 50
# Доли состояний сделок: оплачена, не оплачена в срок, отменена, ждёт оплаты.
DEAL_STATES = ['paid'] * 11 + ['expired'] * 4 + ['cancelled'] * 3 + ['awaiting'] * 2


def _set_dates(env, deal, created, state):
    cr = env.cr
    due = created + timedelta(minutes=deal.service_id.payment_minutes or 60)
    closed = None
    paid = None
    if state == 'paid':
        paid = created + timedelta(minutes=3 + deal.id % 40)
        closed = paid
    elif state == 'expired':
        closed = due + timedelta(minutes=2 + deal.id % 5)
    elif state == 'cancelled':
        closed = created + timedelta(minutes=1 + deal.id % 30)
    cr.execute("""UPDATE coop_token_sale_deal SET create_date = %s, payment_due = %s,
                         paid_on = %s, closed_on = %s WHERE id = %s""",
               [created, due, paid, closed, deal.id])
    if state == 'paid':
        cr.execute("""UPDATE coop_token_transaction SET create_date = %s
                       WHERE res_model = 'coop.token.sale.deal' AND res_id = %s""",
                   [paid, deal.id])
        cr.execute("""UPDATE coop_project_token_move SET date = %s
                       WHERE sale_deal_id = %s""", [paid.date(), deal.id])


def load_token_sale(env):
    if 'coop.token.sale' not in env:
        return 0
    Config = env['ir.config_parameter'].sudo()
    Sale = env['coop.token.sale'].sudo().with_context(
        tracking_disable=True, mail_create_nolog=True, mail_notrack=True)
    if Config.get_str(FLAG) or Sale.search_count([('create_uid', '=', SUPERUSER_ID)]) >= 100:
        return 0
    Deal = env['coop.token.sale.deal'].sudo().with_context(
        tracking_disable=True, mail_create_nolog=True, mail_notrack=True)
    rng = random.Random(715)
    now = datetime.now().replace(microsecond=0)

    dashkevich = env['res.users'].sudo().search([('login', '=', 'dashkevich')], limit=1).partner_id
    people = env['res.users'].sudo().search(
        [('share', '=', False), ('active', '=', True), ('id', '>', 2)]).partner_id
    people = people.filtered(lambda p: not p.is_company)

    # Кто что может продать: (вид, проект, продавец, свободно).
    stock = []
    platform = env['res.partner'].sudo().search([]).filtered(
        lambda p: p.coop_token_balance >= 100).sorted(
        lambda p: p.coop_token_balance, reverse=True)
    for partner in platform:
        stock.append(('platform', env['coop.project'], partner,
                      partner._coop_tokens_free('platform')))
    env.cr.execute("""SELECT project_id, partner_id FROM coop_project_token_move
                       GROUP BY 1, 2 HAVING sum(amount) >= 50""")
    for project_id, partner_id in env.cr.fetchall():
        project = env['coop.project'].sudo().browse(project_id)
        partner = env['res.partner'].sudo().browse(partner_id)
        stock.append(('project', project, partner, partner._coop_tokens_free('project', project)))
    stock = [s for s in stock if s[3] >= 20]
    # dashkevich — первым среди продавцов токенов платформы.
    # Резидентам Беларуси прямая продажа закрыта (решение 668 п. 3): ни
    # продавцами, ни покупателями их в демо нет.
    def _by(partner):
        return (partner.country_id.code or '').upper() == 'BY'

    stock = [s for s in stock if not _by(s[2])]
    people = people.filtered(lambda p: not _by(p))
    stock.sort(key=lambda s: (s[2] != dashkevich, -s[3]))

    offers = []
    counts = {'platform': 0, 'project': 0}
    targets = {'platform': TARGET_PLATFORM, 'project': TARGET_PROJECT}
    rounds = 0
    while any(counts[k] < targets[k] for k in counts) and rounds < 4:
        rounds += 1
        for index, (kind, project, seller, free) in enumerate(stock):
            if counts[kind] >= targets[kind]:
                continue
            left = seller._coop_tokens_free(kind, project) - sum(
                o.quantity_left for o in offers
                if o.seller_id == seller and o.token_kind == kind
                and o.project_id == project and o.state == 'open')
            if left < 20:
                continue
            seed = zlib.crc32(('%s %s %s %s' % (kind, project.id, seller.id, rounds)).encode())
            quantity = max(20, int(left * (0.2 + (seed % 40) / 100.0)) // 10 * 10)
            quantity = min(quantity, left)
            if kind == 'platform':
                price = round(0.85 + (seed % 31) / 100.0, 2)
            else:
                base = 5 + zlib.crc32(project.name.encode()) % 140
                price = round(base * (0.8 + (seed % 45) / 100.0), 2)
            with env.cr.savepoint():
                offer = Sale.create({
                    'seller_id': seller.id,
                    'token_kind': kind,
                    'project_id': project.id if kind == 'project' else False,
                    'quantity': quantity,
                    'min_quantity': max(1, quantity // (5 + seed % 6)) if seed % 3 else 1,
                    'price_per_token': price,
                })
                offers.append(offer)
                counts[kind] += 1

    deals = 0
    for number, offer in enumerate(offers):
        created = now - timedelta(days=rng.randint(1, 120), minutes=rng.randint(0, 1400))
        env.cr.execute("UPDATE coop_token_sale SET create_date = %s WHERE id = %s",
                       [created, offer.id])
        buyers = people - offer.seller_id
        if not buyers:
            continue
        for step in range(rng.choice([0, 1, 1, 2, 2, 3])):
            left = offer.quantity_left
            if left < offer.min_quantity or left <= 0:
                break
            if offer.seller_id == dashkevich or step:
                buyer = rng.choice(buyers)
            else:
                buyer = dashkevich if (number % 7 == 0 and dashkevich and dashkevich != offer.seller_id) \
                    else rng.choice(buyers)
            quantity = left if step == 2 or rng.random() < 0.3 else max(
                offer.min_quantity, min(left, rng.randint(1, max(1, left // 2)) // 5 * 5 or offer.min_quantity))
            state = rng.choice(DEAL_STATES)
            when = created + timedelta(days=rng.randint(0, 20), minutes=rng.randint(5, 600))
            if state == 'awaiting':
                # Ждёт оплаты — только что оформленная: срок ещё не вышел.
                when = now - timedelta(minutes=rng.randint(1, 30))
            if when > now:
                when = now - timedelta(minutes=rng.randint(31, 600))
                if state == 'awaiting':
                    state = 'paid'
            try:
                with env.cr.savepoint():
                    deal = Deal.create({'sale_id': offer.id, 'buyer_id': buyer.id,
                                        'quantity': quantity})
                    deal._create_payment()
                    if state == 'paid':
                        deal.demo_payment_state = 'succeeded'
                        deal._coop_mark_paid()
                    elif state in ('expired', 'cancelled'):
                        if state == 'expired':
                            deal.demo_payment_state = 'canceled'
                        deal._coop_release(state)
                    _set_dates(env, deal, when, state)
                    deals += 1
            except Exception as error:  # noqa: BLE001 — наполнение не роняет выкатку
                _logger.info('Сделка с токенами не заведена: %s', error)
        # Часть открытых объявлений сняли сами продавцы.
        if offer.state == 'open' and number % 9 == 4 and not offer.deal_ids.filtered(
                lambda d: d.state == 'awaiting'):
            offer.state = 'cancelled'
    Config.set_str(FLAG, '1')
    env.invalidate_all()
    _logger.info('Продажа токенов: объявлений %s, сделок %s', len(offers), deals)
    return deals
