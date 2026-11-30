# -*- coding: utf-8 -*-
"""Просмотры и избранное объявлений — для «Аналитики → Объявления»
(задача 494, кусок 5б; владелец 28.11: «завести счётчик просмотров»).

Журнал просмотров появился только сейчас, поэтому прошлое заполняем:
- у каждого опубликованного объявления платформы — от 0 до ~40 просмотров
  за полгода (у большинства мало, у немногих много — как на досках);
- у объявлений витрины (dashkevich) — по 25–90, чтобы воронка на его
  дашборде была живой;
- избранное на объявлениях витрины — до ~120 сердечек от разных людей.

Смотрят и ставят сердечки участники с учётной записью, не хозяин. Один
человек в один день — один просмотр (уникальность журнала). Повторный
запуск ничего не удваивает: журнал дополняется только до нужного числа,
а сердечки — только новые пары «человек — объявление».
"""
import random
from datetime import date, datetime, time, timedelta

DAYS = 183
SHOWCASE_LOGIN = 'dashkevich'
FAVORITES_TARGET = 120


def _viewers(env):
    env.cr.execute("""
        SELECT u.partner_id FROM res_users u
         WHERE u.active AND NOT u.share AND u.partner_id IS NOT NULL
         ORDER BY u.partner_id
    """)
    return [r[0] for r in env.cr.fetchall()]


def _day(rnd, today):
    # Свежие дни чаще старых: просмотров к концу полугодия больше.
    back = int(DAYS * (rnd.random() ** 1.2))
    return today - timedelta(days=back)


def load_showcase_listings(env, login=SHOWCASE_LOGIN):
    if 'coop.resource.view' not in env:
        return 0
    cr = env.cr
    today = date(2026, 11, 30)
    viewers = _viewers(env)
    if not viewers:
        return 0
    user = env['res.users'].sudo().search([('login', '=', login)], limit=1)
    showcase = set(user.coop_actor_partner_ids.ids) if user else set()

    cr.execute("""
        SELECT r.id, r.owner_id, coalesce(v.n, 0)
          FROM coop_resource r
          LEFT JOIN (SELECT resource_id, count(*) n FROM coop_resource_view
                      GROUP BY resource_id) v ON v.resource_id = r.id
         WHERE r.state = 'published'
         ORDER BY r.id
    """)
    rows = []
    for res_id, owner_id, have in cr.fetchall():
        rnd = random.Random(20261130 + res_id)
        if owner_id in showcase:
            want = rnd.randint(25, 90)
        else:
            want = int(40 * rnd.random() ** 2.2)
        pool = [p for p in viewers if p != owner_id]
        for _ in range(max(0, want - have)):
            rows.append((res_id, rnd.choice(pool), _day(rnd, today)))
    made = 0
    for i in range(0, len(rows), 5000):
        chunk = rows[i:i + 5000]
        args = ','.join(cr.mogrify('(%s,%s,%s,1,now(),1,now())', r).decode() for r in chunk)
        cr.execute("""
            INSERT INTO coop_resource_view
                   (resource_id, partner_id, viewed_on, create_uid, create_date,
                    write_uid, write_date)
            VALUES %s
            ON CONFLICT (resource_id, partner_id, viewed_on) DO NOTHING
        """ % args)
        made += cr.rowcount
    env['coop.resource'].sudo()._coop_recount_views()

    # Сердечки на объявлениях витрины.
    fav = 0
    if showcase:
        cr.execute("""
            SELECT r.id, r.owner_id FROM coop_resource r
             WHERE r.state = 'published' AND r.owner_id = ANY(%s)
             ORDER BY r.id
        """, (list(showcase),))
        listings = cr.fetchall()
        cr.execute("""
            SELECT count(*) FROM coop_favorite
             WHERE res_model = 'coop.resource' AND res_id = ANY(%s)
        """, ([r[0] for r in listings] or [0],))
        need = FAVORITES_TARGET - cr.fetchone()[0]
        rnd = random.Random(2026113001)
        tries = 0
        while need > 0 and listings and tries < FAVORITES_TARGET * 20:
            tries += 1
            res_id, owner_id = rnd.choice(listings)
            partner = rnd.choice(viewers)
            if partner == owner_id or partner in showcase:
                continue
            when = datetime.combine(_day(rnd, today), time(rnd.randint(8, 22), rnd.randint(0, 59)))
            cr.execute("""
                INSERT INTO coop_favorite (partner_id, res_model, res_id, create_uid,
                                           create_date, write_uid, write_date)
                VALUES (%s, 'coop.resource', %s, 1, %s, 1, %s)
                ON CONFLICT (partner_id, res_model, res_id) DO NOTHING
            """, (partner, res_id, when, when))
            if cr.rowcount:
                fav += 1
                need -= 1
    env['coop.resource'].invalidate_model()
    return made, fav
