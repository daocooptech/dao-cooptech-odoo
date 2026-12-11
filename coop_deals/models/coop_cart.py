# -*- coding: utf-8 -*-
"""Заказ у продавца — решение владельца 718 от 06.12.2026 (уточняет 527).

Была общая корзина на всех продавцов (решение 527): человек складывал
объявления разных владельцев, оформление резало её на сделки по
владельцам. Владелец спросил, нужна ли корзина вообще; по заключению
продукт-менеджера выбрал «Заказ у продавца»: общей корзины нет, есть
заказ, который участник собирает у одного продавца, — несколько его
позиций одной сделкой. Одну позицию берут кнопкой «Купить».

Строки заказа — те же `coop.cart.line` (имя модели осталось от корзины,
чтобы не переносить таблицу): заказ у продавца — это строки участника
с одним `owner_id`, отдельной записи «заказ» не нужно. Отправленный
заказ — сделка в состоянии «Обращение» с позициями; дальше переговоры в
той же сделке. Продавец видит заказ только отправленным.

Оплата — обязательством, как у одиночной покупки (решение 323): у сделки
платёж «ожидается» от покупателя продавцу; деньги считаются ушедшими,
когда получатель отметил получение.
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Срок платежа по обязательству заказа — как договорятся стороны;
# неделя — отправная точка, правится в «Графике платежей».
PAY_DAYS = 7


class CoopCartLine(models.Model):
    _name = 'coop.cart.line'
    _description = 'Позиция заказа у продавца'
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
             'заказе серым, но отправить его нельзя.')
    # Снятое с публикации чужое объявление участнику уже не видно
    # (правило чтения `coop.resource`), а строка заказа остаётся: всё,
    # что строка берёт из объявления, — с `compute_sudo`, и название —
    # своим полем, иначе одна серая строка роняла бы весь заказ.
    resource_name = fields.Char(
        related='resource_id.name', string='Что', compute_sudo=True)

    _resource_once = models.Constraint(
        'UNIQUE(partner_id, resource_id)',
        'Это объявление уже в заказе — поменяйте количество.')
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

    # ── Отправка ────────────────────────────────────────────────────────

    def action_send_order(self):
        """Отправить заказ продавцу: одна сделка с его позициями.

        Продавец — из контекста (`coop_order_owner_id`, экран заказа у
        него) или из выбранных строк; без того и другого — все собранные
        заказы участника, по сделке на продавца. Снятые с публикации
        позиции остаются в заказе серыми. Отправленные строки уходят:
        дальше это сделка."""
        me = self.env.user._coop_acting_partner()
        domain = [('partner_id', '=', me.id)]
        owner_id = self.env.context.get('coop_order_owner_id')
        if owner_id:
            domain.append(('owner_id', '=', owner_id))
        lines = self.filtered(lambda l: l.partner_id == me) if self else self.search(domain)
        lines = lines.sudo()
        ready = lines.filtered('available')
        if not ready:
            raise UserError(_(
                'Отправлять нечего: заказ пуст или все его объявления сняты '
                'с публикации.'))
        me.coop_require_level('contact', _('отправить заказ'))
        deals = self.env['coop.deal']
        for owner, group in ready.grouped('owner_id').items():
            deals |= group._coop_make_deal(me, owner)
        ready.sudo().unlink()
        if len(deals) == 1:
            return {
                'type': 'ir.actions.act_window',
                'name': deals.display_name,
                'res_model': 'coop.deal',
                'res_id': deals.id,
                'view_mode': 'form',
                'views': [(False, 'form')],
            }
        return {
            'type': 'ir.actions.act_window',
            'name': _('Отправленные заказы'),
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
                'resource_id': line.resource_id.id,
                'name': line.resource_id.name,
                'quantity': line.quantity,
                'uom_name': line.uom_name,
                'price_unit': line.subtotal / line.quantity if line.quantity else 0.0,
            }) for line in self],
        })
        if amount:
            self.env['coop.deal.payment'].sudo().create({
                'deal_id': deal.id,
                'name': _('Оплата заказа'),
                'payer_id': buyer.id,
                'payee_id': owner.id,
                'due_on': today + timedelta(days=PAY_DAYS),
                'amount': amount,
            })
        deal.message_post(body=_(
            'Заказ у продавца: %(n)s поз. на %(sum)s. Оплата — обязательством: '
            'деньги уходят, когда %(owner)s отметит получение.',
            n=len(self), sum=('{:,.0f} ₽'.format(amount)).replace(',', ' '),
            owner=owner.display_name))
        return deal

    def action_open_resource(self):
        self.ensure_one()
        if not self.available:
            raise UserError(_('Объявление снято с публикации — открыть его '
                              'нельзя. Уберите строку из заказа.'))
        # `get_formview_action` в Odoo 20 нет — окно собираем сами.
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'coop.resource',
            'res_id': self.resource_id.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
        }


class CoopDealFromCart(models.Model):
    _inherit = 'coop.deal'

    from_cart = fields.Boolean(
        string='Заказ у продавца', readonly=True, index=True,
        help='Сделка заведена отправкой заказа у продавца: несколько его '
             'позиций одной сделкой (решение 718).')


class CoopResourceCart(models.Model):
    _inherit = 'coop.resource'

    coop_in_cart = fields.Boolean(
        string='В заказе', compute='_compute_coop_cart')
    coop_order_count = fields.Integer(
        string='Позиций в заказе у продавца', compute='_compute_coop_cart',
        help='Сколько позиций участник уже собрал в заказ у владельца '
             'этого объявления.')
    can_add_to_cart = fields.Boolean(
        string='Можно в заказ', compute='_compute_coop_cart')

    @api.depends_context('uid')
    def _compute_coop_cart(self):
        me = self.env.user._coop_acting_partner()
        mine = self.env['coop.cart.line'].search([('partner_id', '=', me.id)])
        in_cart = set(mine.resource_id.ids)
        per_owner = {}
        for line in mine:
            per_owner[line.owner_id.id] = per_owner.get(line.owner_id.id, 0) + 1
        for record in self:
            record.coop_in_cart = record.id in in_cart
            record.coop_order_count = per_owner.get(record.owner_id.id, 0)
            # В заказ — то, что продают: предложение со способом
            # «продажа». Аренду, обмен и дар оформляют откликом — у них
            # сроки и условия, которых у позиции заказа нет.
            record.can_add_to_cart = bool(
                record.can_respond and record.listing_type == 'offer'
                and 'sale' in record.method_ids.mapped('code'))

    def action_add_to_cart(self):
        self.ensure_one()
        if not self.can_add_to_cart:
            raise UserError(_('Это объявление в заказ не кладут: '
                              'его берут откликом.'))
        me = self.env.user._coop_acting_partner()
        Line = self.env['coop.cart.line']
        line = Line.search([('partner_id', '=', me.id), ('resource_id', '=', self.id)])
        if line:
            line.quantity += 1
        else:
            Line.create({'partner_id': me.id, 'resource_id': self.id})
        self.invalidate_recordset(['coop_in_cart', 'coop_order_count', 'way_cards'])
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': _('«%(name)s» — в заказе у %(owner)s.',
                             name=self.name, owner=self.owner_id.display_name),
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    def action_open_cart(self):
        """Заказ у владельца этого объявления — его позиции и «Отправить»."""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coop_deals.action_coop_cart')
        action.update({
            'name': _('Заказ у продавца: %s') % self.owner_id.display_name,
            'domain': [('owner_id', '=', self.owner_id.id)],
            'context': {'coop_order_owner_id': self.owner_id.id},
        })
        return action

    # Кнопка под ценой (владелец 06.12.2026: «вместо кнопки купить кнопка
    # добавить к заказу»): у способа «продажа» — заказ у продавца, а не
    # отклик. Уже в заказе — та же кнопка открывает заказ.
    @api.depends_context('uid')
    @api.depends('term_ids.price', 'term_ids.price_kind', 'term_ids.price_unit_label',
                 'term_ids.summary', 'method_ids', 'listing_type', 'price_display',
                 'state', 'owner_id')
    def _compute_way_cards(self):
        super()._compute_way_cards()
        for record in self:
            if not record.can_add_to_cart:
                continue
            cards = []
            for card in record.way_cards or []:
                card = dict(card)
                if card.get('code') == 'sale':
                    if record.coop_in_cart:
                        card['cta'] = _('Открыть заказ · %s') % record.coop_order_count
                        card['action'] = 'action_open_cart'
                    else:
                        card['cta'] = _('Добавить к заказу')
                        card['action'] = 'action_add_to_cart'
                cards.append(card)
            record.way_cards = cards
