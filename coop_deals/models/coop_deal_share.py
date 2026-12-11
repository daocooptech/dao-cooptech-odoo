# -*- coding: utf-8 -*-
"""Выручка сделки по долям совладельцев ресурса — решения 529 и 718.

Сделка по совместному ресурсу (общая техника, склад) снимает доли
совладельцев в момент заведения. Снимок, а не ссылка на текущие доли:
совладельцы могут перераспределить доли завтра, а выручка по вчерашней
сделке уже причитается по вчерашним — иначе продажа доли задним числом
переписывала бы чужие деньги.

У заказа у продавца (решение 718) в одной сделке несколько позиций, и у
каждой позиции свои совладельцы с долями. Поэтому доля считается **по
позиции**, а не от всей суммы сделки: сумма позиции × доля её совладельца,
и только потом части складываются по человеку. Общий котёл на всю сделку
поделил бы выручку чужих объявлений между совладельцами одного — так
делать нельзя.

Деньги через платформу не ходят (см. «График платежей»): здесь записано,
кому сколько причитается из суммы сделки и из полученного по ней. Копейки
округления — владельцу объявления этой позиции (`coop_revenue_split`),
чтобы каждая позиция сходилась со своей суммой до копейки, а сделка — с
суммой позиций. Через позиции копейки не переносим: иначе одна позиция
«дарила» бы другой.
"""
from markupsafe import Markup

from odoo import _, api, fields, models


class CoopDealShare(models.Model):
    _name = 'coop.deal.share'
    _description = 'Доля совладельца в выручке сделки'
    _order = 'deal_id, line_id, share_pct desc, id'

    deal_id = fields.Many2one(
        'coop.deal', string='Сделка', required=True, index=True, ondelete='cascade')
    # Позиция заказа. Пусто — сделка по одному объявлению (отклик, «Купить»):
    # тогда делится вся сумма сделки.
    line_id = fields.Many2one(
        'coop.deal.line', string='Позиция', index=True, ondelete='cascade',
        help='Позиция заказа, из которой причитается эта доля. Пусто — '
             'сделка по одному объявлению.')
    partner_id = fields.Many2one(
        'res.partner', string='Совладелец', required=True, index=True)
    share_pct = fields.Float(string='Доля, %', digits=(5, 2), required=True)
    currency_id = fields.Many2one(related='deal_id.currency_id', store=True)
    amount = fields.Monetary(
        string='Причитается', currency_field='currency_id',
        compute='_compute_amounts', store=True,
        help='Доля от суммы позиции, а если позиции нет — от суммы сделки.')
    amount_paid = fields.Monetary(
        string='Из полученного', currency_field='currency_id',
        compute='_compute_amounts', store=True,
        help='Доля от уже полученных платежей.')

    @api.depends('share_pct', 'line_id.subtotal',
                 'line_id.deal_id.amount', 'line_id.deal_id.amount_paid',
                 'deal_id.amount', 'deal_id.amount_paid')
    def _compute_amounts(self):
        # Позиция заказа: своя сумма и своя доля полученного по ней.
        for line, shares in self.filtered('line_id').grouped('line_id').items():
            self._coop_split(shares, line.subtotal or 0.0, 'amount')
            self._coop_split(shares, line._coop_paid(), 'amount_paid')
        # Сделка по одному объявлению: делится вся её сумма.
        for deal, shares in self.filtered(lambda s: not s.line_id).grouped('deal_id').items():
            self._coop_split(shares, deal.amount or 0.0, 'amount')
            self._coop_split(shares, deal.amount_paid or 0.0, 'amount_paid')

    def _coop_split(self, shares, total, field):
        """Разложить сумму по долям; остаток округления — владельцу позиции."""
        parts = [round((total or 0.0) * share.share_pct / 100.0, 2) for share in shares]
        rest = round((total or 0.0) - sum(parts), 2)
        if rest and parts:
            # Это доля владельца объявления этой позиции: у него же
            # считается и остаток в `coop_revenue_split`.
            owner = shares[0]._coop_position_owner()
            idx = next((i for i, share in enumerate(shares)
                        if share.partner_id == owner), 0)
            parts[idx] = round(parts[idx] + rest, 2)
        for share, value in zip(shares, parts):
            share[field] = value

    def _coop_position_owner(self):
        self.ensure_one()
        if self.line_id:
            return self.line_id.resource_id.owner_id
        return self.deal_id.resource_id.owner_id


class CoopDealRevenueShares(models.Model):
    _inherit = 'coop.deal'

    share_ids = fields.One2many(
        'coop.deal.share', 'deal_id', string='Выручка по долям',
        help='Снимок долей совладельцев ресурса на момент сделки.')
    co_owned = fields.Boolean(
        string='Совместный ресурс', compute='_compute_co_owned', store=True)

    @api.depends('share_ids')
    def _compute_co_owned(self):
        for deal in self:
            deal.co_owned = len(deal.share_ids) > 1

    @api.model_create_multi
    def create(self, vals_list):
        deals = super().create(vals_list)
        deals._coop_snapshot_shares()
        return deals

    def _coop_line_paid(self, line):
        """Сколько из полученного приходится на позицию.

        Полученное по сделке делится между позициями по их сумме: платёж
        один на весь заказ, а позиции — его слагаемые."""
        self.ensure_one()
        if not self.amount:
            return 0.0
        return (self.amount_paid or 0.0) * (line.subtotal or 0.0) / self.amount

    def _coop_snapshot_shares(self):
        """Снять доли совладельцев — по каждой позиции отдельно.

        Делим, только когда владелец объявления — сторона сделки: если
        сделка заведена по чужой «ищу»-заявке или ресурс в ней лишь
        упомянут, выручка не его и делить нечего."""
        for deal in self.sudo():
            if deal.share_ids:
                continue
            pairs = deal._coop_share_pairs()
            if not pairs:
                continue
            deal.share_ids = [(0, 0, {
                'line_id': line.id if line else False,
                'partner_id': partner.id,
                'share_pct': pct,
            }) for line, partner, pct in pairs]
            if self.env.context.get('coop_demo_quiet'):
                continue
            names = ', '.join('%s — %s %%' % (partner.display_name,
                                              ('%g' % pct).replace('.', ','))
                              for _line, partner, pct in pairs)
            body = _('Ресурс в совместной собственности. Выручка делится '
                     'по долям: %s.') % names
            if deal.line_ids:
                body = _('Позиции в совместной собственности. Выручка '
                         'делится по долям каждой позиции: %s.') % names
            deal.message_post(body=Markup('%s') % body)

    def _coop_share_pairs(self):
        """[(позиция или пусто, совладелец, доля %)] для снимка долей.

        Позиция — только у заказа у продавца: у сделки по одному
        объявлению предмет стоит в `resource_id`, и позиция не нужна."""
        self.ensure_one()
        parties = self.party_a_id | self.party_b_id
        pairs = []
        if self.line_ids:
            # Показываем блок, только если делить есть что: хоть одна
            # позиция — совместный ресурс. Иначе «Выручка по долям» у
            # обычного заказа не нужна.
            shared = [line for line in self.line_ids
                      if line.resource_id.co_owned
                      and line.resource_id.owner_id in parties]
            if not shared:
                return []
            for line in self.line_ids:
                resource = line.resource_id
                if not resource:
                    continue
                if resource.co_owned and resource.owner_id in parties:
                    for partner, pct, _amount in resource.coop_revenue_split(line.subtotal):
                        pairs.append((line, partner, pct))
                elif not resource.co_owned:
                    # Позиция целиком у владельца объявления — строкой на
                    # 100 %, чтобы сумма блока сходилась с суммой сделки:
                    # иначе человек видит половину и не понимает, где вторая.
                    pairs.append((line, resource.owner_id, 100.0))
            return pairs
        resource = self.resource_id
        if resource and resource.co_owned and resource.owner_id in parties:
            for partner, pct, _amount in resource.coop_revenue_split(self.amount):
                pairs.append((None, partner, pct))
        return pairs
