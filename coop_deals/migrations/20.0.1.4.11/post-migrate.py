# -*- coding: utf-8 -*-
"""Корзина стала заказом у продавца (решение 718 от 06.12.2026).

Уже отправленные заказы называли себя «из корзины» — в графике платежей
и в первой записи переписки сделки. Слова корзины на платформе больше
нет: переименовываем. Позиции, что лежали в корзинах, остаются как есть —
это и есть собранные заказы у продавцов, по одному на владельца."""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE coop_deal_payment SET name = 'Оплата заказа'
         WHERE name = 'Оплата заказа из корзины'""")
    payments = cr.rowcount
    cr.execute("""
        UPDATE mail_message
           SET body = replace(body, 'Заказ из корзины:', 'Заказ у продавца:')
         WHERE model = 'coop.deal' AND body LIKE '%%Заказ из корзины:%%'""")
    _logger.info('Заказ у продавца: платежей переименовано %s, записей переписки %s',
                 payments, cr.rowcount)
