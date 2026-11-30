# -*- coding: utf-8 -*-
"""Галочка «Показывать телефон» → «Нет / Всем / Только друзьям» (владелец 28.11).

Открытый всем номер остаётся открытым всем, остальные — друзьям.
"""


def migrate(cr, version):
    cr.execute("""
        UPDATE coop_resource
           SET phone_visibility = CASE WHEN show_phone THEN 'all' ELSE 'friends' END
    """)
