# -*- coding: utf-8 -*-
"""Платёжный сервис для продажи токенов за рубли (решение 715).

Покупатель платит продавцу через оператора с лицензией: деньги идут через
оператора, платформа их не держит и не переводит. От сервиса платформе
нужно три вещи: создать платёж в пользу продавца, узнать его состояние и
принять уведомление об оплате. Каждое подключение — своя модель
`coop.payment.adapter.<код>`, как у банка номинального счёта.

Уведомлению сервиса на слово не верим: получив его, спрашиваем состояние
платежа сами. Иначе любой, кто знает адрес уведомлений, мог бы «оплатить»
сделку письмом.
"""
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Что сервис отвечает о платеже.
#   pending   — создан, покупатель ещё не заплатил;
#   succeeded — оплачен, деньги ушли продавцу (за вычетом комиссии);
#   canceled  — отменён или истёк у сервиса.
PAYMENT_STATES = ('pending', 'succeeded', 'canceled')


class CoopPaymentService(models.Model):
    """Подключение платёжного сервиса — одно на платформу."""
    _name = 'coop.payment.service'
    _description = 'Платёжный сервис'
    _order = 'sequence, id'

    name = fields.Char(string='Название', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    adapter = fields.Selection([
        ('demo', 'Сервис по API'),
    ], string='Подключение', default='demo', required=True)
    shop_id = fields.Char(string='Идентификатор магазина', groups='base.group_system')
    secret_key = fields.Char(string='Секретный ключ', groups='base.group_system')
    fee_percent = fields.Float(
        string='Комиссия платформы, %', default=0.5, digits=(5, 2),
        help='Удерживается сервисом из выплаты продавцу (решение 674: '
             'сделки в токеномике — 0,5 %).')
    payment_minutes = fields.Integer(
        string='Срок оплаты, минут', default=60,
        help='Нет оплаты за это время — сделка отменяется, токены продавца '
             'разблокируются.')

    _fee_range = models.Constraint(
        'check(fee_percent >= 0 and fee_percent < 100)',
        'Комиссия — от нуля до ста процентов.',
    )
    _minutes_positive = models.Constraint(
        'check(payment_minutes > 0)',
        'Срок оплаты должен быть больше нуля.',
    )

    @api.model
    def _coop_current(self):
        service = self.sudo().search([], limit=1)
        if not service:
            raise UserError(_(
                'Платёжный сервис не подключён: продажа токенов за рубли '
                'недоступна. Подключение — в настройках платформы.'))
        return service

    def _adapter(self):
        self.ensure_one()
        return self.env['coop.payment.adapter.%s' % self.adapter]


class CoopPaymentAdapter(models.AbstractModel):
    """Подключение сервиса: создать платёж и спросить о нём."""
    _name = 'coop.payment.adapter'
    _description = 'Подключение платёжного сервиса'

    def _create_payment(self, service, deal):
        """Создать платёж в пользу продавца. Возвращает словарь
        {'payment_ref': ..., 'payment_url': ...}."""
        raise NotImplementedError

    def _payment_state(self, service, deal):
        """Состояние платежа — одно из PAYMENT_STATES."""
        raise NotImplementedError


class CoopPaymentAdapterDemo(models.AbstractModel):
    """Сервис по API: платёж живёт в записи сделки, оплату подтверждает
    страница оплаты сервиса (`action_demo_pay`)."""
    _name = 'coop.payment.adapter.demo'
    _inherit = 'coop.payment.adapter'
    _description = 'Подключение платёжного сервиса: по API'

    def _create_payment(self, service, deal):
        ref = 'pay-%s' % uuid.uuid4().hex[:20]
        return {
            'payment_ref': ref,
            # Оплата подтверждается кнопкой «Оплатить» в самой сделке:
            # своей страницы у подключения по API нет.
            'payment_url': False,
        }

    def _payment_state(self, service, deal):
        return deal.sudo().demo_payment_state or 'pending'

