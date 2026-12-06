# -*- coding: utf-8 -*-
"""Паевой счёт: задолженность по обязательному паю, довзнос и
«что будет при выходе» (техдолг № 356, разбор кошелька)."""
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestShareExit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.coop = self.env['res.partner'].create(
            {'name': 'Кооператив пробы выхода', 'is_company': True})
        person = self.env['res.partner'].create({'name': 'Пайщик пробы выхода'})
        wallet = self.env['coop.wallet'].wallet_for(person)
        self.account = self.env['coop.share.account'].create(
            {'wallet_id': wallet.id, 'cooperative_id': self.coop.id})

    def _move(self, kind, amount, **vals):
        return self.env['coop.share.move'].create(dict({
            'account_id': self.account.id, 'name': kind, 'kind': kind,
            'amount': amount, 'basis': 'Протокол № 1'}, **vals))

    def test_exit_later_and_balance(self):
        self._move('entry', 500)
        self._move('share', 3000, share_kind='main')
        self._move('extra', 2000)
        self._move('accrual', 700, share_kind='increment', redeem_from='2999-01-01')
        self._move('savings_in', 10000)
        self.assertEqual(self.account.balance, 5700)
        self.assertEqual(self.account.savings, 10000)
        self.assertEqual(self.account.exit_later, 700)

    def test_share_due_and_pay_due(self):
        if 'coop_min_share_fee' not in self.coop._fields:
            self.skipTest('размер обязательного взноса — в coop_orgs')
        self.coop.coop_min_share_fee = 5000
        self._move('share', 3000, share_kind='main')
        self._move('extra', 4000)  # довзнос долг по обязательному не гасит
        self.assertEqual(self.account.share_due, 2000)
        action = self.account.action_pay_due()
        ctx = action['context']
        self.assertEqual((ctx['default_kind'], ctx['default_amount'],
                          ctx['default_share_kind'], ctx['default_state']),
                         ('share', 2000, 'main', 'requested'))
        request = self.env['coop.share.move'].with_context(ctx).create(
            {'name': 'Доплата', 'basis': 'Заявление'})
        self.assertEqual(self.account.share_due, 2000, 'заявление долг не гасит')
        request.state = 'confirmed'
        self.assertEqual(self.account.share_due, 0)
        with self.assertRaises(UserError):
            self.account.action_pay_due()

    def test_no_contribution_on_closing_account(self):
        self.account.state = 'closing'
        with self.assertRaises(UserError):
            self.account.action_request_extra()
