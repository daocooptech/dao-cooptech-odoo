# -*- coding: utf-8 -*-
"""Разделы ОКВЭД — без латинской буквы в названии (владелец 01.12.2026).

`display_name` хранимое: смена формулы сама его не пересчитывает.
"""


def migrate(cr, version):
    cr.execute("UPDATE coop_okved SET display_name = name WHERE parent_id IS NULL")
