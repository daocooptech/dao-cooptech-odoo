# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestRegistry520(TransactionCase):
    """Решение 520: реестр сделок участника — всем, без сумм."""

    def setUp(self):
        super().setUp()
        group = self.env.ref('base.group_user').id
        self.user_a, self.user_b, self.stranger = [self.env['res.users'].create({
            'name': name, 'login': login, 'group_ids': [(6, 0, [group])],
        }) for name, login in (('Сторона А 520', 'reg520-a'), ('Сторона Б 520', 'reg520-b'),
                               ('Посторонний 520', 'reg520-c'))]
        self.org = self.env['res.partner'].create({'name': 'Артель 520', 'is_company': True})
        self.deal = self.env['coop.deal'].create({
            'name': 'Поставка досок 520', 'party_a_id': self.org.id,
            'party_b_id': self.user_b.partner_id.id, 'amount': 120000,
        })
        today = fields.Date.context_today(self.deal)
        self.deal.write({'state': 'done', 'closed_on': today - timedelta(days=15)})
        self.env['coop.deal.review'].create({
            'deal_id': self.deal.id, 'author_id': self.user_b.partner_id.id,
            'target_id': self.org.id, 'rating': '4'})
        self.env['coop.deal']._cron_open_single_reviews()
        self.draft = self.env['coop.deal'].create({
            'name': 'Переговоры 520', 'party_a_id': self.org.id,
            'party_b_id': self.user_a.partner_id.id})

    def test_postoronniy_vidit_reestr_bez_summ(self):
        with self.assertRaises(AccessError):
            self.deal.with_user(self.stranger).read(['amount'])
        rows = self.env['coop.deal.registry'].with_user(self.stranger).search(
            [('partner_id', '=', self.org.id)])
        self.assertEqual(len(rows), 1, 'переговоры в реестр не входят')
        self.assertEqual(rows.counterparty_id, self.user_b.partner_id)
        self.assertEqual(rows.state, 'done')
        self.assertEqual(rows.rating_about, '4')
        self.assertNotIn('amount', rows._fields)
        self.assertEqual(self.org.with_user(self.stranger).coop_registry_count, 1)

    def test_deystvie_reestra(self):
        action = self.org.with_user(self.stranger).action_coop_deal_registry()
        self.assertEqual(action['res_model'], 'coop.deal.registry')
        self.assertIn(('partner_id', '=', self.org.id), action['domain'])
