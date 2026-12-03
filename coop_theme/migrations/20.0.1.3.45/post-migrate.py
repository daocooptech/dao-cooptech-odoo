# -*- coding: utf-8 -*-
"""Записи ленты изменений с английским «None» — «не указано» (02.12.2026)."""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE mail_message
           SET body = replace(replace(body::text,
                         '<div>None →', '<div>не указано →'),
                         '→ <b>None</b>', '→ <b>не указано</b>')
         WHERE message_type = 'tracking'
           AND (body::text LIKE '%%<div>None →%%' OR body::text LIKE '%%→ <b>None</b>%%')
    """)
    _logger.info('Лента изменений: «None» → «не указано» в %s записях', cr.rowcount)
