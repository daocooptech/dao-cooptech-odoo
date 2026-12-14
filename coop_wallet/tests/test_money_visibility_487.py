# -*- coding: utf-8 -*-
"""Решение 487: суммы видны только сторонам.

Сальдо кошелька, паевые счета, взаимный кредит, остатки токенов — сам
человек и стороны записи, а по записям организации — держатель казны
(полномочие «Казна»). Публикация денег не открывает: пока у денежных
правил был общий список «от чьего имени действую», издатель без кассы
видел паевые счета, линии и круги взаимного кредита своей организации —
та же ошибка, что раньше давала специалисту по маркетингу доступ к счетам.

Вклад в проект — единственное исключение (решение 365): он открыт всем,
правило `rule_contribution_read_all` в `coop_projects`.
"""
from odoo.tests import tagged

from odoo.addons.coop_base.tests.common import CoopCase


@tagged('post_install', '-at_install')
class TestMoneyVisibility(CoopCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.coop = cls._make_org('Кредитный кооператив «Проба»')
        cls.org = cls._make_org('ПК «Закрытая касса»')
        cls.owner = cls._make_person('Хозяин сумм')
        cls.publisher = cls._make_person('Издатель без кассы')
        cls.treasurer = cls._make_person('Казначей')
        cls.stranger = cls._make_person('Посторонний')
        cls.third = cls._make_person('Третий')
        cls._join(cls.publisher, cls.org, powers=('publish',))
        cls._join(cls.treasurer, cls.org, powers=('treasury',))

        cls.org_wallet = cls.env['coop.wallet'].wallet_for(cls.org)
        cls.movement = cls.env['coop.wallet.movement'].create({
            'wallet_id': cls.org_wallet.id,
            'name': 'По сделке',
            'amount': 7000,
            'kind': 'deal',
        })
        cls.share = cls.env['coop.share.account'].create({
            'wallet_id': cls.org_wallet.id,
            'cooperative_id': cls.coop.id,
        })
        cls.share_move = cls.env['coop.share.move'].create({
            'account_id': cls.share.id,
            'name': 'entry',
            'kind': 'entry',
            'amount': 500,
            'basis': 'Протокол № 1',
        })
        cls.line = cls.env['coop.credit.line'].create({
            'partner_id': cls.org.id,
            'counterparty_id': cls.owner.partner_id.id,
        })
        # Вторая линия: с другой стороны — сама организация, чтобы
        # проверить и ветку `counterparty_id`.
        cls.line_in = cls.env['coop.credit.line'].create({
            'partner_id': cls.third.partner_id.id,
            'counterparty_id': cls.org.id,
        })
        cls.credit_move = cls.env['coop.credit.movement'].create({
            'line_id': cls.line.id,
            'name': 'Помощь с монтажом',
            'amount': 3,
        })
        cls.clearing = cls.env['coop.credit.clearing'].create({
            'name': 'Круг пробы',
            'amount': 10,
            'participant_ids': [(6, 0, [cls.org.id, cls.owner.partner_id.id])],
        })
        cls.token = cls.env['coop.token.transaction'].create({
            'partner_id': cls.org.id,
            'amount': 500,
            'kind': 'topup',
        })

    def _money_of_org(self):
        """Записи с суммами организации: (модель, отбор)."""
        org = self.org.id
        return [
            ('coop.wallet', [('partner_id', '=', org)]),
            ('coop.wallet.movement', [('wallet_id', '=', self.org_wallet.id)]),
            ('coop.share.account', [('partner_id', '=', org)]),
            ('coop.share.move', [('account_id', '=', self.share.id)]),
            ('coop.credit.line', [('partner_id', '=', org)]),
            ('coop.credit.line', [('counterparty_id', '=', org)]),
            ('coop.credit.movement', [('line_id', '=', self.line.id)]),
            ('coop.credit.clearing', [('participant_ids', 'in', [org])]),
            ('coop.token.transaction', [('partner_id', '=', org)]),
        ]

    def test_izdatel_ne_vidit_deneg_organizacii(self):
        """Полномочие «Публикации» денег организации не открывает."""
        for model, domain in self._money_of_org():
            seen = self.env[model].with_user(self.publisher).search(domain)
            self.assertFalse(
                seen, 'Издатель без казны видит %s организации: %s'
                % (model, seen))

    def test_kaznachey_vidit_dengi_organizacii(self):
        """У держателя казны записи организации видны все."""
        for model, domain in self._money_of_org():
            seen = self.env[model].with_user(self.treasurer).search(domain)
            self.assertTrue(
                seen, 'Казначей не видит %s организации' % model)

    def test_postoronniy_ne_vidit_chuzhogo(self):
        """Участник не сторона не видит ни одной записи с суммами."""
        for model, domain in self._money_of_org():
            seen = self.env[model].with_user(self.stranger).search(domain)
            self.assertFalse(
                seen, 'Посторонний видит %s организации: %s' % (model, seen))

    def test_svoyu_kassu_vidit_sam(self):
        """Свои деньги человек видит без всяких полномочий."""
        wallet = self.env['coop.wallet'].wallet_for(self.owner.partner_id)
        seen = self.env['coop.wallet'].with_user(self.owner).search(
            [('id', '=', wallet.id)])
        self.assertEqual(seen, wallet)

    def test_balans_tokenov_ne_viden_chuzhomu(self):
        """Остаток токенов читается только там, где видны его движения.

        Пока баланс лежал в карточке участника хранимым полем, любой
        участник получал чужую сумму запросом к `res.partner` — правило
        движений обходилось одной строкой. Теперь сумма считается на чтение
        и при закрытых движениях отдаётся нулём.
        """
        Partner = self.env['res.partner']
        org = Partner.browse(self.org.id)
        # Кэш вычисленных полей в Odoo общий на транзакцию, а не на
        # пользователя: после чтения под одним человеком сбрасываем
        # значение, как это и бывает в новом запросе.
        for who, expected in ((self.stranger, 0), (self.publisher, 0),
                              (self.treasurer, 500)):
            org.invalidate_recordset(['coop_token_balance'])
            self.assertEqual(
                org.with_user(who).coop_token_balance, expected)
