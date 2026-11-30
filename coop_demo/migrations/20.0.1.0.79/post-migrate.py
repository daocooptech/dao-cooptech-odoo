# -*- coding: utf-8 -*-
"""Начисления токенов с нулём (№ 467) и описания-двойники проектов (№ 336).

Начисления токенов проекта с суммой 0 — сумма задачи (№ 467).

По бывшим задачам «только за долю» (до решения 690) начисления
`coop.project.token.move` заведены с нулём, а загрузчик дописывал только
недостающие. Здесь — один раз по уже лежащим.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE coop_project_token_move m
           SET amount = t.reward_tokens
          FROM coop_bounty_task t
         WHERE m.task_id = t.id
           AND COALESCE(m.amount, 0) = 0
           AND COALESCE(t.reward_tokens, 0) > 0
    """)
    _logger.info('№ 467: начислениям с нулём проставлена сумма задачи — %s', cr.rowcount)
    _dedupe_project_descriptions(cr)


# Чем место меняет проект — по уточнению в названии («Пасека на паях, у
# рынка»). Описание одно на группу, а проекты разные: город, место, смета.
PLACE = {
    'при школе': 'Стоит при школе: днём помогают старшеклассники по программе '
                 'профориентации, вечером и в выходные — пайщики.',
    'у рынка': 'Место у рынка: людно, о проекте узнают без рекламы, а '
               'подвоз идёт через рыночную разгрузку.',
    'на промзоне': 'На промзоне: аренда ниже, есть трёхфазное питание и подъезд '
                   'для грузовой машины; добираться дольше.',
    'в частном секторе': 'В частном секторе: участок пайщика, работают соседи '
                         'по улице, шум и часы работы согласованы с ними.',
    'при кооперативе': 'При действующем кооперативе: бухгалтерия, касса и склад '
                       'общие, проект платит только свою долю расходов.',
    'в новом микрорайоне': 'В новом микрорайоне: молодые семьи, спрос есть, '
                           'своих мастеров пока мало — набираем.',
    'на выезде из города': 'На выезде из города: своя площадка и стоянка, '
                           'от остановки автобуса — десять минут пешком.',
}
OTHER = 'Своя площадка, команда из местных пайщиков; смета посчитана под этот город.'


def _rub(value):
    return '{:,.0f}'.format(value or 0).replace(',', ' ')


def _dedupe_project_descriptions(cr):
    """Одинаковые описания проектов — по месту и городу (№ 336 п. 1).

    Первый проект группы остаётся как был, остальным дописан абзац о
    месте, городе и смете — слово в слово больше не совпадают.
    """
    cr.execute("""
        SELECT id, name, city, required_total, description
          FROM coop_project p
         WHERE description IS NOT NULL
           AND id <> (SELECT min(q.id) FROM coop_project q
                       WHERE md5(q.description) = md5(p.description))
    """)
    rows = cr.fetchall()
    for pid, name, city, total, description in rows:
        place = name.split(', ', 1)[1] if ', ' in name else ''
        text = PLACE.get(place, OTHER)
        tail = ' %s, смета %s ₽.' % (city, _rub(total)) if city else ''
        cr.execute("UPDATE coop_project SET description = %s WHERE id = %s",
                   (description + '<p>%s%s</p>' % (text, tail), pid))
    _logger.info('№ 336: описаний проектов дописано по месту — %s', len(rows))
