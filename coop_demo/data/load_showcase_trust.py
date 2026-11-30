# -*- coding: utf-8 -*-
"""Отзывы витрины — наполнение «Аналитики → Доверие» (задача 494).

У dashkevich было 11 завершённых сделок и 11 отзывов о нём, все в
октябре 2026 — ниже нормы каталога (100–200), и дашборд «Доверие» был
пуст по месяцам. Отзыв на платформе живёт только при сделке (одна на
сторону, раскрываются, когда написаны оба — решение 490), поэтому
наполнение — завершённые сделки за год с отзывами обеих сторон:

- 130 сделок: он продаёт, сдаёт, делает работу — и сам покупает,
  арендует, заказывает; суммы от 2 до 250 тыс. ₽, города контрагентов;
- оценки о нём — в основном «отлично» и «хорошо», есть «нормально» и
  несколько плохих, два плохих оспорены (решение 491);
- у сделок последних двух недель часть отзывов односторонняя — ждут
  второй стороны и пока скрыты;
- доверие участников пересчитывается, снимки доверия dashkevich по
  месяцам — по раскрытым отзывам на дату снимка.

Повторный запуск ничего не удваивает: ключ сделки `showcase_trust#N`.
"""
import random
from datetime import date, datetime, time, timedelta

COUNT = 130
TODAY = date(2026, 11, 30)

# (название, предмет, способ, роль dashkevich, роль второй стороны, сумма от, до)
TITLES = [
    ('Электромонтаж в частном доме', 'work', 'service', 'исполнитель', 'заказчик', 25000, 180000),
    ('Замена проводки в квартире', 'work', 'service', 'исполнитель', 'заказчик', 30000, 140000),
    ('Сборка щита учёта', 'work', 'service', 'исполнитель', 'заказчик', 8000, 35000),
    ('Подключение трёхфазного ввода', 'work', 'service', 'исполнитель', 'заказчик', 12000, 60000),
    ('Монтаж освещения склада', 'work', 'service', 'исполнитель', 'заказчик', 40000, 250000),
    ('Аренда перфоратора на неделю', 'resource', 'rent', 'арендодатель', 'арендатор', 2000, 6000),
    ('Аренда генератора 5 кВт', 'resource', 'rent', 'арендодатель', 'арендатор', 3500, 15000),
    ('Аренда строительных лесов', 'resource', 'rent', 'арендодатель', 'арендатор', 4000, 18000),
    ('Кабель ВВГнг 3×2,5, бухта', 'resource', 'sale', 'продавец', 'покупатель', 6000, 24000),
    ('Автоматы и УЗО, партия', 'resource', 'batch', 'продавец', 'покупатель', 9000, 45000),
    ('Светильники LED, 20 шт.', 'resource', 'sale', 'продавец', 'покупатель', 12000, 38000),
    ('Консультация по проекту электроснабжения', 'service', 'service', 'исполнитель', 'заказчик', 3000, 12000),
    ('Пиломатериал для навеса', 'resource', 'purchase', 'покупатель', 'продавец', 15000, 90000),
    ('Доставка материалов на объект', 'service', 'service', 'заказчик', 'исполнитель', 2500, 9000),
    ('Аренда манипулятора на смену', 'resource', 'rent', 'арендатор', 'арендодатель', 12000, 30000),
    ('Сварка металлокаркаса', 'work', 'service', 'заказчик', 'исполнитель', 20000, 110000),
    ('Уборка после ремонта', 'service', 'service', 'заказчик', 'исполнитель', 4000, 15000),
    ('Обмен: инструмент на стройматериалы', 'resource', 'exchange', 'Передаёт', 'Получает', 5000, 30000),
    ('Поставка щебня, 10 т', 'resource', 'purchase', 'покупатель', 'продавец', 14000, 32000),
    ('Ремонт бензопилы', 'service', 'service', 'заказчик', 'исполнитель', 2000, 7000),
]

# Оценка о dashkevich: доля и тексты.
ABOUT = {
    '5': (61, [
        'Всё сделал аккуратно и в срок, после себя убрал.',
        'Объяснил по-человечески, что и зачем меняет. Рекомендую.',
        'Приехал в тот же день, работу принял без вопросов.',
        'Чёткие сроки, честная смета, без доплат на месте.',
        'Второй раз работаем — снова без нареканий.',
        'Инструмент в отличном состоянии, вернули залог сразу.',
        'Отвечает быстро, договорённости держит.',
        'Сделано лучше, чем у прошлого мастера, и дешевле.',
    ]),
    '4': (22, [
        'Хорошо, но на день позже, чем договаривались.',
        'Работа добротная, мусор пришлось вывозить самим.',
        'В целом доволен, смету немного превысили — по делу.',
        'Всё по договору, связаться иногда было непросто.',
    ]),
    '3': (9, [
        'Нормально, без восторга: сделали, как написано, не больше.',
        'Пришлось дважды напоминать о сроках.',
        'Товар как в описании, упаковка подвела.',
    ]),
    '2': (5, [
        'Сроки сдвинулись на неделю, предупредили в последний момент.',
        'Часть работ переделывали по нашему замечанию.',
    ]),
    '1': (3, [
        'Не приехали в назначенный день, деньги вернули через две недели.',
    ]),
}

# Оценка dashkevich о второй стороне.
BY_HIM = {
    '5': (68, [
        'Оплатили сразу после приёмки, всё чётко.',
        'Объект подготовили заранее, работать было удобно.',
        'Приятный заказчик, порекомендую знакомым.',
        'Вернули технику чистой и вовремя.',
    ]),
    '4': (20, [
        'Оплата с небольшой задержкой, в остальном хорошо.',
        'Задачу пару раз меняли по ходу, договорились.',
    ]),
    '3': (8, ['Ничего особенного, сделка как сделка.']),
    '2': (4, ['Долго тянули с приёмкой и оплатой.']),
}

DISPUTE = 'Срок сдвинулся по вине поставщика, заказчик был предупреждён письменно.'


def _pick(rnd, table):
    keys = list(table)
    rating = rnd.choices(keys, weights=[table[k][0] for k in keys])[0]
    return rating, rnd.choice(table[rating][1])


def load_showcase_trust(env, login='dashkevich'):
    Deal = env['coop.deal'].sudo().with_context(tracking_disable=True, mail_create_nolog=True,
                                                mail_notrack=True)
    Review = env['coop.deal.review'].sudo().with_context(
        tracking_disable=True, mail_create_nolog=True, mail_notrack=True)
    Line = env['coop.deal.line'].sudo()
    Payment = env['coop.deal.payment'].sudo()
    user = env['res.users'].sudo().search([('login', '=', login)], limit=1)
    if not user:
        return 0
    me = user.partner_id
    mine = user.coop_actor_partner_ids
    others = env['res.partner'].sudo().search([
        ('coop_is_participant', '=', True), ('id', 'not in', mine.ids),
        ('city', '!=', False)], order='id')
    rnd = random.Random(20261130)
    made = 0
    touched = set()
    disputes = 0
    for i in range(COUNT):
        key = 'showcase_trust#%s' % i
        title, subject, way, role_me, role_other, lo, hi = TITLES[i % len(TITLES)]
        other = others[rnd.randrange(len(others))]
        back = int(365 * rnd.random() ** 1.3)
        closed = TODAY - timedelta(days=back)
        signed = closed - timedelta(days=rnd.randint(2, 21))
        amount = round(rnd.randint(lo, hi), -2)
        rating_me, text_me = _pick(rnd, ABOUT)
        rating_him, text_him = _pick(rnd, BY_HIM)
        lone = back <= 14 and rnd.random() < 0.5
        if Deal.search_count([('import_key', '=', key)]):
            continue
        as_a = i % 2 == 0
        deal = Deal.create({
            'name': title,
            'subject': subject,
            'way': way,
            'party_a_id': (me if as_a else other).id,
            'party_b_id': (other if as_a else me).id,
            'role_a': role_me if as_a else role_other,
            'role_b': role_other if as_a else role_me,
            'author_id': me.id,
            'city': other.city,
            'amount': amount,
            'signed_on': signed,
            'state': 'done',
            'import_key': key,
        })
        deal.write({'act_confirmed_a': True, 'act_confirmed_b': True,
                    'act_confirmed_on': closed, 'closed_on': closed})
        Line.create({'deal_id': deal.id, 'name': title, 'quantity': 1, 'uom_name': 'шт.',
                     'price_unit': amount})
        Payment.create({'deal_id': deal.id, 'name': 'Оплата по договору', 'due_on': closed,
                        'amount': amount, 'state': 'paid', 'paid_on': closed})
        side_me, side_other = ('a', 'b') if as_a else ('b', 'a')
        reviews = []
        # О dashkevich пишет вторая сторона; он — о ней. Одиночный отзыв —
        # свежая сделка, где вторая сторона ещё не ответила.
        if not (lone and rnd.random() < 0.5):
            reviews.append((other, me, side_other, rating_me, text_me))
        if not lone or not reviews:
            reviews.append((me, other, side_me, rating_him, text_him))
        for author, target, side, rating, body in reviews:
            review = Review.create({'deal_id': deal.id, 'author_id': author.id,
                                    'target_id': target.id, 'side': side,
                                    'rating': rating, 'body': body})
            when = datetime.combine(closed + timedelta(days=rnd.randint(0, 4)),
                                    time(rnd.randint(9, 21), rnd.randint(0, 59)))
            when = min(when, datetime.combine(TODAY, time(12, 0)))
            env.cr.execute("UPDATE coop_deal_review SET create_date = %s WHERE id = %s",
                           (when, review.id))
            if target == me and rating in ('1', '2') and disputes < 2 and len(reviews) == 2:
                disputes += 1
                env.cr.execute("""UPDATE coop_deal_review SET disputed_on = %s,
                                  disputed_by_id = %s, dispute_reason = %s WHERE id = %s""",
                               (min(when.date() + timedelta(days=2), TODAY), me.id,
                                DISPUTE, review.id))
        env.cr.execute("UPDATE coop_deal SET create_date = %s WHERE id = %s",
                       (datetime.combine(signed, time(10, 0)) - timedelta(days=rnd.randint(1, 10)),
                        deal.id))
        touched.update([me.id, other.id])
        made += 1
    _drop_notifications(env)
    env['coop.deal.review'].invalidate_model()
    env['coop.deal'].invalidate_model()
    if made:
        env['res.partner'].sudo().browse(sorted(touched))._coop_recompute_deal_stats()
        _rewrite_snapshots(env, me)
    return made


def _drop_notifications(env):
    """Уведомления о «новых» сделках и отзывах — следствие загрузки, а не
    события: год истории разом дал dashkevich 258 непрочитанных (замер 30.11)."""
    env.cr.execute("""
        DELETE FROM coop_notification
         WHERE res_model = 'coop.deal'
           AND res_id IN (SELECT id FROM coop_deal WHERE import_key LIKE 'showcase_trust#%%')
    """)


def _rewrite_snapshots(env, me):
    """Снимки доверия dashkevich — по раскрытым отзывам на дату снимка."""
    if 'coop.account.snapshot' not in env:
        return
    env.cr.execute("""
        UPDATE coop_account_snapshot s
           SET trust = sub.trust
          FROM (SELECT s2.id,
                       CASE WHEN count(r.id) = 0 THEN s2.trust
                            ELSE round(100.0 * count(r.id) FILTER (WHERE r.rating IN ('4', '5'))
                                       / count(r.id))::int END AS trust
                  FROM coop_account_snapshot s2
                  LEFT JOIN coop_deal_review r
                         ON r.target_id = s2.partner_id AND r.visible
                        AND r.create_date::date <= s2.date
                 WHERE s2.partner_id = %s
                 GROUP BY s2.id, s2.trust) sub
         WHERE s.id = sub.id
    """, (me.id,))
    env['coop.account.snapshot'].invalidate_model()
