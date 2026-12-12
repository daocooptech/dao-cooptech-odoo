# -*- coding: utf-8 -*-
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestDisputeOutcome(TransactionCase):
    """Спор по сделке: всё или ничего (решение 488).

    Исход спора — выбор стороны, которой уходит вся сумма. Деления нет,
    поэтому в сделке рядом с текстом решения стоит сам исход, а без него
    спор не закрыть.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.side_a = cls._user('Сторона исхода спора')
        cls.side_b = cls._user('Вторая сторона исхода спора')
        cls.stranger = cls.env['res.partner'].create(
            {'name': 'Посторонний исход спора'})

    @classmethod
    def _user(cls, name):
        return cls.env['res.users'].create({
            'name': name, 'login': name.replace(' ', '-').lower(),
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })

    def _disputed_deal(self):
        deal = self.env['coop.deal'].create({
            'name': 'Поставка зерна по спору',
            'party_a_id': self.side_a.partner_id.id,
            'party_b_id': self.side_b.partner_id.id,
            'state': 'active',
        })
        deal.with_user(self.side_a).action_open_dispute()
        return deal

    def test_outcome_is_required_to_close(self):
        deal = self._disputed_deal()
        deal.dispute_resolution = 'Поставка не состоялась.'
        with self.assertRaises(UserError):
            deal.with_user(self.admin).action_resolve_dispute()
        self.assertEqual(deal.state, 'disputed', 'спор без исхода не закрыт')

    def test_outcome_names_a_party_only(self):
        deal = self._disputed_deal()
        with self.assertRaises(ValidationError):
            deal.with_user(self.admin).write({
                'dispute_outcome_partner_id': self.stranger.id})

    def test_outcome_closes_dispute_for_one_side(self):
        deal = self._disputed_deal()
        deal.dispute_resolution = 'Поставка не состоялась, деньги возвращаются.'
        deal.with_user(self.admin).write({
            'dispute_outcome_partner_id': self.side_b.partner_id.id})
        deal.with_user(self.admin).action_resolve_dispute()
        self.assertEqual(deal.state, 'done')
        self.assertEqual(deal.dispute_outcome_partner_id, self.side_b.partner_id)

    def test_side_does_not_choose_for_itself(self):
        """Кому уходит сумма, решает разбирающий, а не сторона (решение 488)."""
        deal = self._disputed_deal()
        with self.assertRaises(UserError):
            deal.with_user(self.side_a).write({
                'dispute_outcome_partner_id': self.side_a.partner_id.id})
