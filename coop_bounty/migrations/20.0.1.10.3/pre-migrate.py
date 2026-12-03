# -*- coding: utf-8 -*-
"""Фонда задач нет (решение 714 п. 7): полей фонда у задачи больше нет, а
наследуемый вид в базе привязан к ним и уронил бы загрузку основного вида
раньше, чем перечитается сам. Привязку — к группе «Кто платит» по имени."""

NEW = "<xpath expr=\\\"//group[@name='coop_payer']\\\" position=\\\"inside\\\">"
# Промежуточная привязка на стенде (по string движок не принимает).
STAND = "<xpath expr=\\\"//group[@string='Кто платит']\\\" position=\\\"inside\\\">"


def migrate(cr, version):
    for field in ('fund_free', 'fund_id'):
        old = "<xpath expr=\\\"//field[@name='%s']\\\" position=\\\"after\\\">" % field
        _swap(cr, old)
    _swap(cr, STAND)


def _swap(cr, old):
    cr.execute("""UPDATE ir_ui_view SET arch_db = replace(arch_db::text, %s, %s)::jsonb
                   WHERE position(%s in arch_db::text) > 0""", [old, NEW, old])
