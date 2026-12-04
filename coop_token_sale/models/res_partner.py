# -*- coding: utf-8 -*-
"""Блокировка токенов продавца на время оплаты (решение 715).

Заблокированное — сумма сделок «ждёт оплаты», где участник продавец.
Списать заблокированное на услуги платформы нельзя: иначе покупатель
заплатил бы за токены, которых у продавца уже нет.
"""
from odoo import _, fields, models
from odoo.exceptions import UserError


class CoopTokenTransactionSale(models.Model):
    _inherit = 'coop.token.transaction'

    kind = fields.Selection(selection_add=[
        ('sale', 'Продажа за рубли'),
        ('purchase', 'Покупка за рубли'),
    ], ondelete={'sale': lambda recs: recs._coop_kind_to_correction(),
                 'purchase': lambda recs: recs._coop_kind_to_correction()})

    def _coop_kind_to_correction(self):
        # История не удаляется и не правится через ORM: при удалении модуля
        # основание становится «Корректировкой», сумма и участник остаются.
        if self.ids:
            self.env.cr.execute(
                "UPDATE coop_token_transaction SET kind = 'correction' WHERE id IN %s",
                [tuple(self.ids)])


class CoopProjectTokenMoveSale(models.Model):
    _inherit = 'coop.project.token.move'

    sale_deal_id = fields.Many2one(
        'coop.token.sale.deal', string='Сделка продажи', index=True,
        ondelete='restrict', readonly=True)


class ResPartnerTokenSale(models.Model):
    _inherit = 'res.partner'

    def _coop_tokens_locked(self, kind, project=None):
        """Сколько токенов участника ждут оплаты по его продажам."""
        self.ensure_one()
        domain = [('seller_id', '=', self.id), ('state', '=', 'awaiting'),
                  ('token_kind', '=', kind)]
        if kind == 'project':
            domain.append(('project_id', '=', project.id if project else False))
        deals = self.env['coop.token.sale.deal'].sudo().search(domain)
        return sum(deals.mapped('quantity'))

    def _coop_tokens_free(self, kind, project=None):
        """Сколько токенов участник может продать или потратить прямо сейчас."""
        self.ensure_one()
        if kind == 'platform':
            have = self.sudo().coop_token_balance
        else:
            if not project:
                return 0
            have = project.sudo()._coop_holder_balance(self)[1]
        return max(have - self._coop_tokens_locked(kind, project), 0)

    def coop_token_spend(self, amount, kind, description=None, record=None):
        amount_abs = abs(int(amount))
        locked = self._coop_tokens_locked('platform')
        if locked and self.coop_token_balance - locked < amount_abs:
            raise UserError(_(
                'Не хватает свободных токенов: нужно %(need)s, на балансе '
                '%(have)s, из них %(locked)s заблокированы до оплаты ваших '
                'продаж.', need=amount_abs, have=self.coop_token_balance,
                locked=locked))
        return super().coop_token_spend(amount, kind, description=description, record=record)
