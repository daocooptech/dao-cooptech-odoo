# -*- coding: utf-8 -*-
"""Экономика COOP — по решению 714 пп. 5–9: фонда нет, выпуск при приёмке
членом рабочей группы. Абзац заменяется целиком: в базах лежат разные
прежние формулировки (100 000 на три месяца, «первоначально 100 000»)."""
import re

from markupsafe import Markup

from odoo import SUPERUSER_ID, api

NEW = 'Задачи нашего проекта оплачиваются токенами услуг платформы: токены выпускаются в момент, когда член рабочей группы платформы принимает выполненную задачу, — под каждую задачу, без предела. Дополнительный выпуск сверх этого — только решением рабочей группы: выпуск и его сумму утверждают не менее 75 % её членов.'
PARAGRAPH = re.compile(r'<p>Задачи нашего проекта оплачиваются.*?</p>', re.S)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    ours = env.ref('coop_bounty.project_cooptech', raise_if_not_found=False)
    text = str(ours.coop_token_economy or '') if ours else ''
    if PARAGRAPH.search(text):
        ours.coop_token_economy = Markup(PARAGRAPH.sub('<p>%s</p>' % NEW, text, count=1))
