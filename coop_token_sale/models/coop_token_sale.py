# -*- coding: utf-8 -*-
"""Продажа токенов за рубли между участниками (решения 674, 715).

Объявление — «продаю столько-то токенов по такой-то цене». Сделка — одна
покупка по объявлению: покупатель выбрал количество, платформа заблокировала
токены продавца и создала платёж у платёжного сервиса в пользу продавца.

Платформа держит токены, а не деньги. Отсюда три состояния сделки и ни
одного «деньги у платформы»:

- **ждёт оплаты** — токены продавца заблокированы, платёж создан;
- **оплачена** — сервис подтвердил оплату, токены перешли покупателю;
- **не оплачена в срок** или **отменена покупателем** — блокировка снята.

Блокировка — не отдельная запись, а сумма сделок «ждёт оплаты» у продавца:
отмена и истечение срока снимают её сами, расходиться со сделками ей не с
чего.
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_round

TOKEN_KINDS = [
    ('platform', 'Токены услуг платформы'),
    ('project', 'Токены проекта'),
]

OPEN_DEAL = 'awaiting'

# Решение 668 п. 3: продажа токенов за деньги резидентами Беларуси — только
# через оператора Парка высоких технологий (Указ № 367). Пока оператор не
# подключён, прямая продажа между участниками для них закрыта — и продавцу,
# и покупателю. Резидент — по стране проживания (регистрации) в профиле.
BELARUS_CODE = 'BY'


def coop_is_by_resident(partner):
    return bool(partner) and (partner.country_id.code or '').upper() == BELARUS_CODE


def coop_by_closed():
    return UserError(_(
        'Резидентам Беларуси продажа токенов за деньги доступна только через '
        'оператора Парка высоких технологий (Указ № 367). Он пока не подключён — '
        'прямая продажа между участниками для вас закрыта.'))


class CoopTokenSale(models.Model):
    """Объявление о продаже токенов."""
    _name = 'coop.token.sale'
    _description = 'Продажа токенов за рубли'
    _inherit = ['mail.thread']
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Объявление', compute='_compute_name', store=True)
    seller_id = fields.Many2one(
        'res.partner', string='Продавец', required=True, index=True,
        default=lambda self: self.env.user._coop_acting_partner())
    token_kind = fields.Selection(
        TOKEN_KINDS, string='Какие токены', required=True, default='platform',
        index=True)
    project_id = fields.Many2one(
        'coop.project', string='Проект', index=True, ondelete='restrict',
        help='Чьи токены продаются, если это токены проекта.')
    token_unit = fields.Char(string='Единица', compute='_compute_token_unit')

    quantity = fields.Integer(string='Токенов', required=True, tracking=True)
    quantity_left = fields.Integer(
        string='Осталось', compute='_compute_quantity_left', store=True,
        help='Выставлено минус проданное и то, что сейчас ждёт оплаты.')
    min_quantity = fields.Integer(
        string='Не меньше', default=1,
        help='Меньше этого числа токенов по объявлению не купить.')
    price_per_token = fields.Float(
        string='Цена токена, ₽', required=True, digits=(16, 2), tracking=True)

    state = fields.Selection([
        ('open', 'Продаётся'),
        ('sold', 'Продано'),
        ('cancelled', 'Снято'),
    ], string='Состояние', default='open', required=True, index=True, tracking=True)

    deal_ids = fields.One2many('coop.token.sale.deal', 'sale_id', string='Сделки')
    deal_count = fields.Integer(compute='_compute_deal_count', string='Сделок')
    is_mine = fields.Boolean(
        string='Моё', compute='_compute_is_mine', search='_search_is_mine')
    my_free = fields.Integer(
        string='Свободно у вас', compute='_compute_my_free',
        help='Сколько таких токенов вы можете выставить: на руках минус '
             'заблокированное до оплаты ваших продаж.')

    _quantity_positive = models.Constraint(
        'check(quantity > 0)', 'Продать можно хотя бы один токен.')
    _price_positive = models.Constraint(
        'check(price_per_token > 0)', 'Цена токена должна быть больше нуля.')
    _min_positive = models.Constraint(
        'check(min_quantity > 0 and min_quantity <= quantity)',
        'Наименьшая покупка — от одного токена и не больше выставленного.')

    @api.depends('quantity', 'token_kind', 'project_id.name', 'price_per_token')
    def _compute_name(self):
        for record in self:
            record.name = _('%(qty)s %(unit)s по %(price)s ₽') % {
                'qty': record.quantity,
                'unit': record._token_unit_label(),
                'price': ('%.2f' % record.price_per_token).replace('.', ','),
            }

    def _token_unit_label(self):
        self.ensure_one()
        if self.token_kind == 'project' and self.project_id:
            return self.project_id.sudo()._coop_token_unit()
        ours = self.env.ref('coop_bounty.project_cooptech', raise_if_not_found=False)
        return (ours.sudo().coop_token_symbol if ours else '') or 'COOP'

    @api.depends('token_kind', 'project_id')
    def _compute_token_unit(self):
        for record in self:
            record.token_unit = record._token_unit_label()

    @api.depends('quantity', 'deal_ids.state', 'deal_ids.quantity')
    def _compute_quantity_left(self):
        for record in self:
            taken = sum(record.deal_ids.filtered(
                lambda d: d.state in (OPEN_DEAL, 'paid')).mapped('quantity'))
            record.quantity_left = max(record.quantity - taken, 0)

    def _compute_deal_count(self):
        for record in self:
            record.deal_count = len(record.deal_ids)

    @api.depends_context('uid')
    def _compute_is_mine(self):
        mine = self.env.user.coop_treasury_partner_ids
        for record in self:
            record.is_mine = record.seller_id in mine

    def _search_is_mine(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        positive = (operator == '=') == value
        return [('seller_id', 'in' if positive else 'not in',
                 self.env.user.coop_treasury_partner_ids.ids)]

    @api.depends('token_kind', 'project_id', 'seller_id')
    @api.depends_context('uid')
    def _compute_my_free(self):
        for record in self:
            seller = record.seller_id or self.env.user._coop_acting_partner()
            record.my_free = seller._coop_tokens_free(record.token_kind, record.project_id)

    @api.constrains('token_kind', 'project_id')
    def _check_project(self):
        for record in self:
            if record.token_kind == 'project' and not record.project_id:
                raise ValidationError(_('Укажите проект, чьи токены продаются.'))
            if record.token_kind == 'platform' and record.project_id:
                raise ValidationError(_(
                    'У токенов услуг платформы проекта нет — уберите его.'))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records:
            if coop_is_by_resident(record.seller_id):
                raise coop_by_closed()
            record._check_seller_can_sell(record.quantity)
        return records

    def _check_seller_can_sell(self, quantity):
        """Выставить можно только свободное: на руках минус заблокированное
        другими сделками и выставленное другими открытыми объявлениями."""
        self.ensure_one()
        free = self.seller_id._coop_tokens_free(self.token_kind, self.project_id)
        others = self.search([
            ('id', '!=', self.id), ('seller_id', '=', self.seller_id.id),
            ('token_kind', '=', self.token_kind),
            ('project_id', '=', self.project_id.id), ('state', '=', 'open'),
        ])
        listed = sum(others.mapped('quantity_left'))
        if quantity > free - listed:
            raise ValidationError(_(
                'Свободных токенов меньше, чем в объявлении: свободно '
                '%(free)s, из них в других объявлениях %(listed)s.',
                free=free, listed=listed))

    def _coop_refresh_state(self):
        for record in self.filtered(lambda r: r.state in ('open', 'sold')):
            if record.quantity_left <= 0 and not record.deal_ids.filtered(
                    lambda d: d.state == OPEN_DEAL):
                record.state = 'sold'
            elif record.quantity_left > 0 and record.state == 'sold':
                record.state = 'open'

    def action_cancel(self):
        for record in self:
            record._check_owner()
            if record.state != 'open':
                raise UserError(_('Объявление уже не продаётся.'))
            if record.deal_ids.filtered(lambda d: d.state == OPEN_DEAL):
                raise UserError(_(
                    'По объявлению есть сделки, ждущие оплаты: снять его можно, '
                    'когда они оплатятся или истекут.'))
            record.state = 'cancelled'
        return True

    def _check_owner(self):
        self.ensure_one()
        me = self.env.user._coop_acting_partner()
        if me != self.seller_id and not self.env.user.has_group('base.group_system'):
            raise UserError(_('Это объявление выставил другой участник.'))

    def action_open_buy(self):
        """Окно покупки: сколько взять и сколько это стоит."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Купить токены'),
            'res_model': 'coop.token.sale.buy',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_sale_id': self.id,
                        'default_quantity': self.quantity_left},
        }

    def action_buy(self, quantity=None):
        """Купить по объявлению: заблокировать токены и создать платёж."""
        self.ensure_one()
        buyer = self.env.user._coop_acting_partner()
        quantity = int(quantity or self.quantity_left)
        if self.state != 'open':
            raise UserError(_('Объявление уже не продаётся.'))
        if buyer == self.seller_id:
            raise UserError(_('Это ваше собственное объявление.'))
        if coop_is_by_resident(buyer):
            raise coop_by_closed()
        if quantity <= 0 or quantity > self.quantity_left:
            raise UserError(_(
                'Можно купить от %(min)s до %(left)s токенов.',
                min=min(self.min_quantity, self.quantity_left), left=self.quantity_left))
        if quantity < self.min_quantity and quantity != self.quantity_left:
            raise UserError(_(
                'По этому объявлению — не меньше %(min)s токенов.', min=self.min_quantity))
        deal = self.env['coop.token.sale.deal'].sudo().create({
            'sale_id': self.id,
            'buyer_id': buyer.id,
            'quantity': quantity,
        })
        deal._create_payment()
        return deal.with_env(self.env)


class CoopTokenSaleDeal(models.Model):
    """Покупка по объявлению."""
    _name = 'coop.token.sale.deal'
    _description = 'Сделка: токены за рубли'
    _inherit = ['mail.thread']
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Сделка', compute='_compute_name', store=True)
    sale_id = fields.Many2one(
        'coop.token.sale', string='Объявление', required=True, index=True,
        ondelete='restrict')
    seller_id = fields.Many2one(
        'res.partner', related='sale_id.seller_id', store=True, index=True,
        string='Продавец')
    buyer_id = fields.Many2one(
        'res.partner', string='Покупатель', required=True, index=True)
    token_kind = fields.Selection(
        related='sale_id.token_kind', store=True, index=True)
    project_id = fields.Many2one(
        'coop.project', related='sale_id.project_id', store=True, index=True)
    token_unit = fields.Char(related='sale_id.token_unit')

    quantity = fields.Integer(string='Токенов', required=True)
    price_per_token = fields.Float(
        string='Цена токена, ₽', digits=(16, 2), required=True,
        default=lambda self: 0.0)
    amount = fields.Float(
        string='Сумма, ₽', digits=(16, 2), compute='_compute_amounts', store=True)
    fee_percent = fields.Float(string='Комиссия, %', digits=(5, 2), readonly=True)
    fee_amount = fields.Float(
        string='Комиссия платформы, ₽', digits=(16, 2),
        compute='_compute_amounts', store=True)
    seller_amount = fields.Float(
        string='Продавцу, ₽', digits=(16, 2), compute='_compute_amounts', store=True)

    state = fields.Selection([
        ('awaiting', 'Ждёт оплаты'),
        ('paid', 'Оплачена'),
        ('expired', 'Не оплачена в срок'),
        ('cancelled', 'Отменена покупателем'),
    ], string='Состояние', default='awaiting', required=True, index=True,
        tracking=True)

    service_id = fields.Many2one(
        'coop.payment.service', string='Платёжный сервис', readonly=True)
    payment_ref = fields.Char(string='Платёж', readonly=True, copy=False, index=True)
    payment_url = fields.Char(string='Страница оплаты', readonly=True, copy=False)
    payment_due = fields.Datetime(string='Оплатить до', readonly=True, index=True)
    paid_on = fields.Datetime(string='Оплачена', readonly=True)
    closed_on = fields.Datetime(string='Закрыта', readonly=True)
    demo_payment_state = fields.Selection([
        ('pending', 'Ждёт оплаты'),
        ('succeeded', 'Оплачен'),
        ('canceled', 'Отменён'),
    ], string='Платёж у сервиса', default='pending', readonly=True)

    is_mine = fields.Boolean(
        string='Моя', compute='_compute_role', search='_search_is_mine')
    my_role = fields.Selection([
        ('buy', 'Покупка'),
        ('sell', 'Продажа'),
    ], string='Для вас', compute='_compute_role')

    _quantity_positive = models.Constraint(
        'check(quantity > 0)', 'Сделка хотя бы на один токен.')
    _payment_ref_unique = models.UniqueIndex(
        '(payment_ref) WHERE payment_ref IS NOT NULL',
        'Один платёж — одна сделка.')

    @api.depends('sale_id.token_unit', 'quantity', 'buyer_id.name')
    def _compute_name(self):
        for record in self:
            record.name = _('%(qty)s %(unit)s — %(buyer)s') % {
                'qty': record.quantity,
                'unit': record.sale_id.token_unit or '',
                'buyer': record.buyer_id.name or '',
            }

    @api.depends_context('uid')
    def _compute_role(self):
        mine = self.env.user.coop_treasury_partner_ids
        for record in self:
            record.my_role = ('buy' if record.buyer_id in mine
                              else 'sell' if record.seller_id in mine else False)
            record.is_mine = bool(record.my_role)

    def _search_is_mine(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        ids = self.env.user.coop_treasury_partner_ids.ids
        if (operator == '=') == value:
            return ['|', ('seller_id', 'in', ids), ('buyer_id', 'in', ids)]
        return [('seller_id', 'not in', ids), ('buyer_id', 'not in', ids)]

    @api.depends('quantity', 'price_per_token', 'fee_percent')
    def _compute_amounts(self):
        for record in self:
            amount = float_round(record.quantity * record.price_per_token, 2)
            fee = float_round(amount * record.fee_percent / 100.0, 2)
            record.amount = amount
            record.fee_amount = fee
            record.seller_amount = amount - fee

    @api.model_create_multi
    def create(self, vals_list):
        service = self.env['coop.payment.service']._coop_current()
        Sale = self.env['coop.token.sale']
        for vals in vals_list:
            sale = Sale.browse(vals['sale_id'])
            vals.setdefault('price_per_token', sale.price_per_token)
            vals.setdefault('service_id', service.id)
            vals.setdefault('fee_percent', service.fee_percent)
            vals.setdefault('payment_due', fields.Datetime.now() + timedelta(
                minutes=service.payment_minutes))
            # Блокировка — сама сделка «ждёт оплаты». Проверяем, что
            # блокировать есть что: продавец мог потратить токены после
            # того, как выставил объявление.
            if vals.get('state', OPEN_DEAL) == OPEN_DEAL:
                free = sale.seller_id._coop_tokens_free(sale.token_kind, sale.project_id)
                if vals['quantity'] > free:
                    raise UserError(_(
                        'У продавца сейчас свободно только %(free)s токенов — '
                        'сделку на %(qty)s оформить нельзя.',
                        free=free, qty=vals['quantity']))
        records = super().create(vals_list)
        records.sale_id._coop_refresh_state()
        return records

    def _create_payment(self):
        for record in self:
            answer = record.service_id._adapter()._create_payment(record.service_id, record)
            record.write({
                'payment_ref': answer['payment_ref'],
                'payment_url': answer['payment_url'],
            })

    # ── Оплата ───────────────────────────────────────────────────────────

    def action_check_payment(self):
        """Спросить сервис о платеже и довести сделку до итога."""
        for record in self.sudo().filtered(lambda r: r.state == OPEN_DEAL):
            state = record.service_id._adapter()._payment_state(record.service_id, record)
            if state == 'succeeded':
                record._coop_mark_paid()
            elif state == 'canceled':
                record._coop_release('expired')
        return True

    def _coop_mark_paid(self):
        """Оплата подтверждена — токены переходят покупателю.

        Даже если срок уже вышел: деньги продавец получил, и оставить их у
        него без токенов у покупателя было бы хуже, чем передать поздно.
        """
        for record in self:
            if record.state == 'paid':
                continue
            if record.state != OPEN_DEAL:
                free = record.seller_id._coop_tokens_free(record.token_kind, record.project_id)
                if record.quantity > free:
                    raise UserError(_(
                        'Оплата по закрытой сделке, а свободных токенов у продавца '
                        'не хватает — нужен разбор с сервисом.'))
            record.write({
                'state': 'paid',
                'paid_on': fields.Datetime.now(),
                'closed_on': fields.Datetime.now(),
            })
            record._coop_move_tokens()
            record.message_post(body=_(
                'Оплата подтверждена сервисом: %(qty)s %(unit)s переданы покупателю.',
                qty=record.quantity, unit=record.token_unit))
        self.sale_id._coop_refresh_state()

    def _coop_move_tokens(self):
        Transaction = self.env['coop.token.transaction'].sudo()
        Move = self.env['coop.project.token.move'].sudo()
        for record in self:
            note = _('Продажа токенов, сделка %s') % record.payment_ref
            if record.token_kind == 'platform':
                common = {'res_model': record._name, 'res_id': record.id, 'description': note}
                Transaction.create([
                    dict(common, partner_id=record.seller_id.id,
                         amount=-record.quantity, kind='sale'),
                    dict(common, partner_id=record.buyer_id.id,
                         amount=record.quantity, kind='purchase'),
                ])
            else:
                common = {'project_id': record.project_id.id, 'description': note,
                          'sale_deal_id': record.id}
                Move.create([
                    dict(common, partner_id=record.seller_id.id, amount=-record.quantity),
                    dict(common, partner_id=record.buyer_id.id, amount=record.quantity),
                ])

    def _coop_release(self, state):
        """Снять блокировку: сделка не состоялась."""
        for record in self.filtered(lambda r: r.state == OPEN_DEAL):
            record.write({'state': state, 'closed_on': fields.Datetime.now()})
        self.sale_id._coop_refresh_state()

    def action_cancel(self):
        """Покупатель передумал до оплаты."""
        for record in self:
            me = self.env.user._coop_acting_partner()
            if me != record.buyer_id and not self.env.user.has_group('base.group_system'):
                raise UserError(_('Отменить сделку может только покупатель.'))
            if record.state != OPEN_DEAL:
                raise UserError(_('Сделка уже закрыта.'))
            record.sudo()._coop_release('cancelled')
        return True

    def action_pay(self):
        """Перейти к оплате: страница сервиса или подтверждение по API."""
        self.ensure_one()
        me = self.env.user._coop_acting_partner()
        if me != self.buyer_id and not self.env.user.has_group('base.group_system'):
            raise UserError(_('Оплачивает сделку покупатель.'))
        if self.payment_url:
            return {'type': 'ir.actions.act_url', 'url': self.payment_url, 'target': 'self'}
        self.action_demo_pay()
        return True

    def action_demo_pay(self):
        """Страница оплаты сервиса по API: покупатель заплатил."""
        for record in self.sudo():
            if record.service_id.adapter != 'demo':
                raise UserError(_('Оплата проходит на странице платёжного сервиса.'))
            if record.state != OPEN_DEAL:
                raise UserError(_('Сделка уже закрыта.'))
            record.demo_payment_state = 'succeeded'
        return self.action_check_payment()

    @api.model
    def _coop_payment_notify(self, payment_ref):
        """Уведомление сервиса: на слово не верим, спрашиваем сами."""
        deal = self.sudo().search([('payment_ref', '=', payment_ref)], limit=1)
        if deal:
            deal.action_check_payment()
        return bool(deal)

    @api.model
    def _cron_expire(self):
        """Снять блокировку по сделкам, не оплаченным в срок.

        Перед снятием спрашиваем сервис: оплата могла пройти, а уведомление
        потеряться.
        """
        overdue = self.sudo().search([
            ('state', '=', OPEN_DEAL),
            ('payment_due', '<', fields.Datetime.now()),
        ])
        overdue.action_check_payment()
        still = overdue.filtered(lambda d: d.state == OPEN_DEAL)
        still._coop_release('expired')
        return len(still)


class CoopTokenSaleBuy(models.TransientModel):
    """Окно покупки по объявлению."""
    _name = 'coop.token.sale.buy'
    _description = 'Покупка токенов за рубли'

    sale_id = fields.Many2one('coop.token.sale', string='Объявление', required=True)
    token_unit = fields.Char(related='sale_id.token_unit')
    quantity_left = fields.Integer(related='sale_id.quantity_left')
    min_quantity = fields.Integer(related='sale_id.min_quantity')
    price_per_token = fields.Float(related='sale_id.price_per_token')
    quantity = fields.Integer(string='Сколько купить', required=True)
    amount = fields.Float(string='К оплате, ₽', digits=(16, 2), compute='_compute_amount')
    payment_minutes = fields.Integer(string='Срок оплаты, минут', compute='_compute_amount')

    @api.depends('quantity', 'sale_id.price_per_token')
    def _compute_amount(self):
        minutes = self.env['coop.payment.service'].sudo().search([], limit=1).payment_minutes
        for record in self:
            record.amount = float_round(record.quantity * record.sale_id.price_per_token, 2)
            record.payment_minutes = minutes

    def action_confirm(self):
        self.ensure_one()
        deal = self.sale_id.action_buy(self.quantity)
        return {
            'type': 'ir.actions.act_window',
            'name': deal.name,
            'res_model': 'coop.token.sale.deal',
            'res_id': deal.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
        }
