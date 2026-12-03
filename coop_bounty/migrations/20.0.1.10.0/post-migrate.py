# -*- coding: utf-8 -*-
"""Решение 714 с уточнением 03.12.2026: предела фонда нет.

Токены нашего проекта выпускаются при приёмке работы — выпущенное под
открытые задачи при их создании больше не числится; экономика COOP — без
«первоначально 100 000».
"""
from markupsafe import Markup

from odoo import SUPERUSER_ID, api

OLD = ('первоначально 100 000 токенов, дальше фонд растёт на оценку каждой новой задачи; '
       'задачу отменили — выпущенное под неё изымается. Публикуется задача, только когда '
       'вся её сумма отложена в фонде.')
PREFIX = 'оплачиваются из фонда задач платформы: '
NEW = ('оплачиваются токенами услуг платформы: токены выпускаются в момент приёмки работы — '
       'под каждую задачу, без предела. Дополнительный выпуск сверх этого — только решением '
       'рабочей группы платформы: выпуск и его сумму утверждают не менее 75 % её членов.')


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    cr.execute("""UPDATE coop_bounty_task SET coop_emission = FALSE, coop_tokens_emitted = 0
                   WHERE payer_kind = 'platform' AND (coop_emission OR coop_tokens_emitted <> 0)""")
    ours = env.ref('coop_bounty.project_cooptech', raise_if_not_found=False)
    if not ours:
        return
    if ours.project_id:
        cr.execute("""UPDATE project_task SET coop_tokens_emitted = 0, coop_tokens_withdrawn = 0
                       WHERE project_id = %s
                         AND (coop_tokens_emitted <> 0 OR coop_tokens_withdrawn <> 0)""",
                   [ours.project_id.id])
    text = str(ours.coop_token_economy or '')
    for space in (' ', ' '):
        old = PREFIX + OLD.replace('100 000', '100%s000' % space)
        if old in text:
            ours.coop_token_economy = Markup(text.replace(old, NEW))
            break

