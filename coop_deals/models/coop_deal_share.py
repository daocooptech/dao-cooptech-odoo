# -*- coding: utf-8 -*-
"""Выручка сделки по долям совладельцев ресурса — решение 529.

Сделка по совместному ресурсу (общая техника, склад) снимает доли
совладельцев в момент заведения. Снимок, а не ссылка на текущие доли:
совладельцы могут перераспределить доли завтра, а выручка по вчерашней
сделке уже причитается по вчерашним — иначе продажа доли задним числом
переписывала бы чужие деньги.

Деньги через платформу не ходят (см. «График платежей»): здесь записано,
кому сколько причитается из суммы сделки и из полученного по ней.
Копейки округления — владельцу объявления (`coop_revenue_split`), чтобы
части сходились с суммой сделки до копейки.
"""
from markupsafe import Markup

from odoo import _, api, fields, models


class CoopDealShare(models.Model):
    _name = 'coop.deal.share'
    _description = 'Доля совладельца в выручке сделки'
    _order = 'deal_id, share_pct desc, id'

    deal_id = fields.Many2one(
        'coop.deal', string='Сделка', required=True, index=True, ondelete='cascade')
    partner_id = fields.Many2one(
        'res.partner', string='Совладелец', required=True, index=True)
    share_pct = fields.Float(string='Доля, %', digits=(5, 2), required=True)
    currency_id = fields.Many2one(related='deal_id.currency_id', store=True)
    amount = fields.Monetary(
        string='Причитается', currency_field='currency_id',
        compute='_compute_amounts', store=True,
        help='Доля от суммы сделки.')
    amount_paid = fields.Monetary(
        string='Из полученного', currency_field='currency_id',
        compute='_compute_amounts', store=True,
        help='Доля от уже полученных платежей.')

    @api.depends('share_pct', 'deal_id.amount', 'deal_id.amount_paid')
    def _compute_amounts(self):
        for deal, shares in self.grouped('deal_id').items():
            for field, total in (('amount', deal.amount), ('amount_paid', deal.amount_paid)):
                parts = [round((total or 0.0) * s.share_pct / 100.0, 2) for s in shares]
                rest = round((total or 0.0) - sum(parts), 2)
                if rest and parts:
                    # Остаток округления — первой строке: это доля владельца
                    # объявления, если она крупнейшая, и в любом случае одна.
                    owner = deal.resource_id.owner_id
                    idx = next((i for i, s in enumerate(shares) if s.partner_id == owner), 0)
                    parts[idx] = round(parts[idx] + rest, 2)
                for share, value in zip(shares, parts):
                    share[field] = value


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

    def _coop_snapshot_shares(self):
        """Снять доли совладельцев, если сделка продаёт совместный ресурс.

        Делим, только когда владелец объявления — сторона сделки: если
        сделка заведена по чужой «ищу»-заявке или ресурс в ней лишь
        упомянут, выручка не его и делить нечего."""
        for deal in self.sudo():
            resource = deal.resource_id
            if deal.share_ids or not resource or not resource.co_owned:
                continue
            if resource.owner_id not in (deal.party_a_id | deal.party_b_id):
                continue
            deal.share_ids = [(0, 0, {'partner_id': p.id, 'share_pct': pct})
                              for p, pct, _amount in resource.coop_revenue_split(deal.amount)]
            names = ', '.join('%s — %s %%' % (s.partner_id.display_name,
                                              ('%g' % s.share_pct).replace('.', ','))
                              for s in deal.share_ids)
            if self.env.context.get('coop_demo_quiet'):
                continue
            deal.message_post(body=Markup('%s') % _(
                'Ресурс в совместной собственности. Выручка делится по долям: %s.') % names)
