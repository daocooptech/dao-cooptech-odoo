# -*- coding: utf-8 -*-
"""Корзина ресурсов — решение владельца 527 от 26.10.2026.

Человек складывает несколько объявлений в один заказ. Владельцы у позиций
разные, и владелец решил: **оформление заводит по сделке на каждого
владельца**. У каждой сделки свои сроки, приёмка, отзыв и спор — одна
сделка «на всё» связала бы чужих людей одной приёмкой.

Оплата — обязательством, как у одиночной покупки (решение 323): у каждой
сделки — платёж «ожидается» от покупателя владельцу; деньги считаются
ушедшими, когда получатель отметил получение. Списания за то, что не
отдали, нет.

Корзина одна у участника — это его строки (`partner_id`), отдельной
записи «корзина» не нужно: у неё не было бы ни одного своего поля.
Живёт в `coop_deals`, а не в `coop_resources`: корзина кончается сделками,
а ресурс о сделках знать не должен.
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Срок платежа по обязательству из корзины — как договорятся стороны;
# неделя — отправная точка, правится в «Графике платежей».
PAY_DAYS = 7


class CoopCartLine(models.Model):
    _name = 'coop.cart.line'
    _description = 'Позиция корзины'
    _order = 'owner_id, create_date desc, id desc'

    partner_id = fields.Many2one(
        'res.partner', string='Покупатель', required=True, index=True,
        default=lambda self: self.env.user._coop_acting_partner(),
        ondelete='cascade')
    resource_id = fields.Many2one(
        'coop.resource', string='Объявление', required=True, index=True,
        ondelete='cascade')
    owner_id = fields.Many2one(
        related='resource_id.owner_id', string='Владелец', store=True, index=True)
    city = fields.Char(related='resource_id.city', string='Город')
    image = fields.Image(related='resource_id.image_512', string='Снимок')
    quantity = fields.Float(string='Количество', default=1.0, digits=(12, 2))
    uom_name = fields.Char(
        string='Единица', compute='_compute_uom_name', compute_sudo=True)
    currency_id = fields.Many2one(related='resource_id.currency_id')
    price_unit = fields.Monetary(
        related='resource_id.price', string='Цена', currency_field='currency_id')
    price_display = fields.Char(related='resource_id.price_display', string='Цена строкой')
    subtotal = fields.Monetary(
        string='Сумма', currency_field='currency_id', compute='_compute_subtotal',
        store=True, compute_sudo=True)
    available = fields.Boolean(
        string='Можно оформить', compute='_compute_available', compute_sudo=True,
        store=True,
        help='Объявление опубликовано. Снятое с публикации остаётся в '
             'корзине, но оформить его нельзя.')
    # Снятое с публикации чужое объявление участнику уже не видно
    # (правило чтения `coop.resource`), а строка корзины остаётся: всё,
    # что строка берёт из объявления, — с `compute_sudo`, и название —
    # своим полем, иначе одна серая строка роняла бы всю корзину.
    resource_name = fields.Char(
        related='resource_id.name', string='Что', compute_sudo=True)

    _resource_once = models.Constraint(
        'UNIQUE(partner_id, resource_id)',
        'Это объявление уже в корзине — поменяйте количество.')
    _quantity_positive = models.Constraint(
        'CHECK(quantity > 0)', 'Количество — больше нуля.')

    @api.depends('resource_id.price_unit_label', 'resource_id.uom_label')
    def _compute_uom_name(self):
        for line in self:
            resource = line.resource_id
            line.uom_name = resource.price_unit_label or resource.uom_label or 'шт.'

    @api.depends('quantity', 'resource_id.price', 'resource_id.price_kind')
    def _compute_subtotal(self):
        for line in self:
            price = 0.0 if line.resource_id.price_kind == 'none' else line.resource_id.price
            line.subtotal = (price or 0.0) * line.quantity

    @api.depends('resource_id.state')
    def _compute_available(self):
        for line in self:
            line.available = line.resource_id.state == 'published'

    # ── Оформление ──────────────────────────────────────────────────────

    def action_checkout(self):
        """Оформить корзину: по сделке на каждого владельца позиций.

        Берёт свои строки (все или выбранные), снятые с публикации
        пропускает — они остаются в корзине с пометкой. Оформленные строки
        уходят из корзины: дальше это сделки."""
        me = self.env.user._coop_acting_partner()
        lines = self.filtered(lambda l: l.partner_id == me) if self else \
            self.search([('partner_id', '=', me.id)])
        lines = lines.sudo()
        ready = lines.filtered('available')
        if not ready:
            raise UserError(_(
                'Оформлять нечего: корзина пуста или все её объявления '
                'сняты с публикации.'))
        me.coop_require_level('contact', _('оформить заказ'))
        deals = self.env['coop.deal']
        for owner, group in ready.grouped('owner_id').items():
            deals |= group._coop_make_deal(me, owner)
        ready.sudo().unlink()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Заказ из корзины'),
            'res_model': 'coop.deal',
            'view_mode': 'list,form',
            'domain': [('id', 'in', deals.ids)],
            'context': {'create': False},
        }

    def _coop_make_deal(self, buyer, owner):
        """Одна сделка на владельца: строки — позиции, платёж — обязательство."""
        today = fields.Date.context_today(self)
        first = self[:1].resource_id
        many = len(self) > 1
        name = first.name if not many else _('%(first)s и ещё %(n)s', first=first.name,
                                               n=len(self) - 1)
        amount = sum(self.mapped('subtotal'))
        # Сделку заводим через sudo: вторая сторона чужая, и права
        # заводить запись, где она стоит стороной, у покупателя нет — как в
        # окне отклика (`coop.resource.respond`).
        deal = self.env['coop.deal'].sudo().create({
            'name': name,
            'subject': 'resource',
            'way': 'sale',
            'party_a_id': owner.id,
            'party_b_id': buyer.id,
            'role_a': _('Продавец'),
            'role_b': _('Покупатель'),
            'author_id': self.env.user.partner_id.id,
            # Ресурс у сделки один — только если позиция одна: по нему
            # сделка снимает доли совладельцев (решение 529) и считает
            # покупателей. У заказа из нескольких позиций предмет — строки.
            'resource_id': first.id if not many else False,
            'city': first.city or '',
            'amount': amount,
            'from_cart': True,
            'state': 'lead',
            'line_ids': [(0, 0, {
                'name': line.resource_id.name,
                'quantity': line.quantity,
                'uom_name': line.uom_name,
                'price_unit': line.subtotal / line.quantity if line.quantity else 0.0,
            }) for line in self],
        })
        if amount:
            self.env['coop.deal.payment'].sudo().create({
                'deal_id': deal.id,
                'name': _('Оплата заказа из корзины'),
                'payer_id': buyer.id,
                'payee_id': owner.id,
                'due_on': today + timedelta(days=PAY_DAYS),
                'amount': amount,
            })
        deal.message_post(body=_(
            'Заказ из корзины: %(n)s поз. на %(sum)s. Оплата — обязательством: '
            'деньги уходят, когда %(owner)s отметит получение.',
            n=len(self), sum=('{:,.0f} ₽'.format(amount)).replace(',', ' '),
            owner=owner.display_name))
        return deal

    def action_open_resource(self):
        self.ensure_one()
        if not self.available:
            raise UserError(_('Объявление снято с публикации — открыть его '
                              'нельзя. Уберите строку из корзины.'))
        return self.resource_id.get_formview_action()


class CoopDealFromCart(models.Model):
    _inherit = 'coop.deal'

    from_cart = fields.Boolean(
        string='Из корзины', readonly=True, index=True,
        help='Сделка заведена оформлением корзины — по одной на владельца.')


class CoopResourceCart(models.Model):
    _inherit = 'coop.resource'

    coop_in_cart = fields.Boolean(
        string='В корзине', compute='_compute_coop_cart')
    coop_cart_count = fields.Integer(
        string='Позиций в корзине', compute='_compute_coop_cart')
    can_add_to_cart = fields.Boolean(
        string='Можно в корзину', compute='_compute_coop_cart')

    @api.depends_context('uid')
    def _compute_coop_cart(self):
        me = self.env.user._coop_acting_partner()
        Line = self.env['coop.cart.line']
        mine = Line.search([('partner_id', '=', me.id)])
        in_cart = set(mine.resource_id.ids)
        for record in self:
            record.coop_in_cart = record.id in in_cart
            record.coop_cart_count = len(mine)
            # В корзину — то, что продают: предложение со способом
            # «продажа». Аренду, обмен и дар оформляют откликом — у них
            # сроки и условия, которых у позиции корзины нет.
            record.can_add_to_cart = bool(
                record.can_respond and record.listing_type == 'offer'
                and 'sale' in record.method_ids.mapped('code'))

    def action_add_to_cart(self):
        self.ensure_one()
        if not self.can_add_to_cart:
            raise UserError(_('Это объявление в корзину не кладут: '
                              'его берут откликом.'))
        me = self.env.user._coop_acting_partner()
        Line = self.env['coop.cart.line']
        line = Line.search([('partner_id', '=', me.id), ('resource_id', '=', self.id)])
        if line:
            line.quantity += 1
        else:
            Line.create({'partner_id': me.id, 'resource_id': self.id})
        self.invalidate_recordset(['coop_in_cart', 'coop_cart_count'])
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': _('«%s» в корзине.') % self.name,
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    def action_open_cart(self):
        return self.env['ir.actions.act_window']._for_xml_id(
            'coop_deals.action_coop_cart')
