# -*- coding: utf-8 -*-
"""Пустое значение в ленте изменений — по-русски.

Движок пишет пустое прежнее или новое значение отслеживаемого поля
английским словом `'None'` прямо в текст записи ленты («None → Дашкевич
Данил Игоревич (Ответственный стороны)»), и перевод клиента его не
достаёт: строка уже не пустая. Подменяем на «не указано» при создании
записи; уже записанные правит миграция 20.0.1.3.45.
"""
from odoo import _, models

EMPTY = 'None'


class MailTrackMixin(models.AbstractModel):
    _inherit = 'mail.track.mixin'

    def _create_mail_tracking_values(self, initial_value, new_value, col_name, col_info):
        values = super()._create_mail_tracking_values(
            initial_value, new_value, col_name, col_info)
        for key in ('old_value', 'new_value'):
            if values.get(key) == EMPTY:
                values[key] = _('не указано')
        return values
