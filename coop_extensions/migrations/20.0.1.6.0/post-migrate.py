# -*- coding: utf-8 -*-
"""Подключения к модулям без кода на платформе — убрать (№ 495).

Модули платной редакции Odoo Enterprise (`uninstallable`) раньше можно
было «подключить»: пункт вставал в меню «устанавливается» и висел так
навсегда — поставить их нельзя. Теперь кнопки у них нет; старые
подключения и пункты меню снимаются.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        SELECT e.id FROM coop_extension e
          JOIN ir_module_module m ON m.id = e.module_id
         WHERE m.state = 'uninstallable'
    """)
    ids = [row[0] for row in cr.fetchall()]
    if ids:
        _drop_connections(cr, ids)
    _rename_accounting(cr)


def _drop_connections(cr, ids):
    cr.execute("DELETE FROM coop_sidebar_item WHERE extension_id = ANY(%s)", [ids])
    items = cr.rowcount
    cr.execute("DELETE FROM coop_extension_connection WHERE extension_id = ANY(%s)", [ids])
    _logger.info('Подключения к модулям Enterprise убраны: пунктов меню %s, подключений %s',
                 items, cr.rowcount)


def _rename_accounting(cr):
    """Карточка `account` — «Бухгалтерия» (владелец 30.11.2026).

    Настоящий учёт платформы — модуль движка `account` с планом счетов РФ
    и модулями Rudoo, а в каталоге он звался «Выставление счетов», и
    «Бухгалтерией» выглядел модуль Enterprise, которого нет.
    """
    name = 'Бухгалтерия'
    summary = 'План счетов РФ, проводки, налоги, счета и оплаты; документы, договоры и УПД'
    cr.execute("""
        UPDATE coop_extension
           SET name = COALESCE(name, '{}'::jsonb) || jsonb_build_object('en_US', %s::text, 'ru_RU', %s::text),
               summary = COALESCE(summary, '{}'::jsonb) || jsonb_build_object('en_US', %s::text, 'ru_RU', %s::text)
         WHERE module_name = 'account'
    """, [name, name, summary, summary])
    _logger.info('Карточка account переименована в «Бухгалтерия»: %s', cr.rowcount)
