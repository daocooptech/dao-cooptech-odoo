# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestTokenSale(TransactionCase):
    """Продажа токенов за рубли: блокировка, оплата, срок (решение 715)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base = [(4, cls.env.ref('base.group_user').id)]
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.seller_user = Users.create({
            'name': 'Продавец проверочный', 'login': 'sale_seller', 'group_ids': base})
        cls.buyer_user = Users.create({
            'name': 'Покупатель проверочный', 'login': 'sale_buyer', 'group_ids': base})
        cls.stranger_user = Users.create({
            'name': 'Посторонний проверочный', 'login': 'sale_stranger', 'group_ids': base})
        cls.seller = cls.seller_user.partner_id
        cls.buyer = cls.buyer_user.partner_id
        cls.env['coop.token.transaction'].create({
            'partner_id': cls.seller.id, 'amount': 1000, 'kind': 'grant'})
        cls.org = cls.env['res.partner'].create({'name': 'Пекарня проверочная', 'is_company': True})
        cls.project = cls.env['coop.project'].create({
            'name': 'Пекарня — продажа', 'partner_id': cls.org.id,
            'coop_token_name': 'Токен пекарни', 'coop_token_symbol': 'BRDS'})
        cls.env['coop.project.token.move'].create({
            'project_id': cls.project.id, 'partner_id': cls.seller.id, 'amount': 200})
        cls.service = cls.env.ref('coop_token_sale.payment_service_main')
        cls.Sale = cls.env['coop.token.sale']

    def _sale(self, qty=300, price=1.2, **extra):
        values = {'quantity': qty, 'price_per_token': price}
        values.update(extra)
        return self.Sale.with_user(self.seller_user).create(values)

    def test_buy_locks_then_pay_moves_tokens(self):
        sale = self._sale()
        deal = sale.with_user(self.buyer_user).action_buy(100)
        self.assertEqual(deal.state, 'awaiting')
        self.assertTrue(deal.payment_ref)
        self.assertEqual(deal.my_role, 'buy')
        self.assertIn(deal, self.env['coop.token.sale.deal'].with_user(
            self.buyer_user).search([('is_mine', '=', True)]))
        self.assertAlmostEqual(deal.amount, 120.0)
        self.assertAlmostEqual(deal.fee_amount, 0.6)
        self.assertAlmostEqual(deal.seller_amount, 119.4)
        self.assertEqual(self.seller._coop_tokens_free('platform'), 900)
        self.assertEqual(sale.quantity_left, 200)
        # Заблокированное не потратить на услуги платформы.
        with self.assertRaises(UserError):
            self.seller.coop_token_spend(950, 'promotion')
        with self.assertRaises(UserError):
            deal.with_user(self.seller_user).action_pay()
        deal.with_user(self.buyer_user).action_pay()
        self.assertEqual(deal.state, 'paid')
        self.assertEqual(self.seller.coop_token_balance, 900)
        self.assertEqual(self.buyer.coop_token_balance, 100)
        self.assertEqual(self.seller._coop_tokens_free('platform'), 900)

    def test_cannot_list_more_than_free(self):
        with self.assertRaises(ValidationError):
            self._sale(qty=1500)
        self._sale(qty=700)
        with self.assertRaises(ValidationError):
            self._sale(qty=400)

    def test_expiry_releases_lock(self):
        sale = self._sale()
        deal = sale.with_user(self.buyer_user).action_buy(300)
        self.assertEqual(sale.state, 'open')
        self.assertEqual(sale.quantity_left, 0)
        deal.sudo().payment_due = fields.Datetime.now() - timedelta(minutes=1)
        self.assertEqual(self.env['coop.token.sale.deal']._cron_expire(), 1)
        self.assertEqual(deal.state, 'expired')
        self.assertEqual(self.seller._coop_tokens_free('platform'), 1000)
        self.assertEqual(sale.quantity_left, 300)
        self.assertEqual(self.buyer.coop_token_balance, 0)

    def test_paid_after_notify_not_expired(self):
        """Оплата прошла, уведомление потерялось: срок не отнимет токены."""
        sale = self._sale()
        deal = sale.with_user(self.buyer_user).action_buy(50)
        deal.sudo().demo_payment_state = 'succeeded'
        deal.sudo().payment_due = fields.Datetime.now() - timedelta(minutes=1)
        self.env['coop.token.sale.deal']._cron_expire()
        self.assertEqual(deal.state, 'paid')
        self.assertEqual(self.buyer.coop_token_balance, 50)

    def test_notify_checks_service(self):
        sale = self._sale()
        deal = sale.with_user(self.buyer_user).action_buy(50)
        # Уведомление без оплаты у сервиса ничего не меняет.
        self.env['coop.token.sale.deal']._coop_payment_notify(deal.payment_ref)
        self.assertEqual(deal.state, 'awaiting')

    def test_buyer_cancel_and_sold_state(self):
        sale = self._sale(qty=100)
        deal = sale.with_user(self.buyer_user).action_buy(100)
        with self.assertRaises(UserError):
            deal.with_user(self.stranger_user).action_cancel()
        deal.with_user(self.buyer_user).action_cancel()
        self.assertEqual(deal.state, 'cancelled')
        deal2 = sale.with_user(self.buyer_user).action_buy(100)
        deal2.with_user(self.buyer_user).action_demo_pay()
        self.assertEqual(sale.state, 'sold')

    def test_own_sale_and_min_quantity(self):
        sale = self._sale(qty=100, min_quantity=20)
        with self.assertRaises(UserError):
            sale.with_user(self.seller_user).action_buy(10)
        with self.assertRaises(UserError):
            sale.with_user(self.buyer_user).action_buy(10)

    def test_belarus_resident_closed(self):
        """Решение 668 п. 3: резиденту РБ прямая продажа закрыта — и
        выставить, и купить."""
        sale = self._sale(qty=100)
        by = self.env.ref('base.by')
        self.buyer.country_id = by
        with self.assertRaises(UserError):
            sale.with_user(self.buyer_user).action_buy(10)
        self.buyer.country_id = False
        self.seller.country_id = by
        with self.assertRaises(UserError):
            self._sale(qty=10)

    def test_belarus_resident_sees_region_page(self):
        """Резиденту РБ раздел открывается пустым с объяснением, без
        «Создать»; остальным — как был."""
        action = self.env.ref('coop_token_sale.action_coop_p2p_sale')
        plain = action.with_user(self.buyer_user)._get_action_dict()
        self.assertNotIn("'create': False", plain['context'])
        self.buyer.country_id = self.env.ref('base.by')
        closed = action.with_user(self.buyer_user)._get_action_dict()
        self.assertEqual(closed['domain'], [('id', '=', 0)])
        self.assertIn("'create': False", closed['context'])
        self.assertIn('недоступны в вашем регионе', str(closed['help']))

    def test_deal_visible_to_parties_only(self):
        sale = self._sale()
        deal = sale.with_user(self.buyer_user).action_buy(10)
        Deal = self.env['coop.token.sale.deal']
        self.assertTrue(Deal.with_user(self.seller_user).search([('id', '=', deal.id)]))
        self.assertFalse(Deal.with_user(self.stranger_user).search([('id', '=', deal.id)]))
        with self.assertRaises(AccessError):
            sale.with_user(self.stranger_user).write({'price_per_token': 2})

    def test_project_tokens(self):
        sale = self._sale(qty=150, price=10, token_kind='project', project_id=self.project.id)
        self.assertEqual(sale.token_unit, 'BRDS')
        deal = sale.with_user(self.buyer_user).action_buy(150)
        self.assertEqual(self.seller._coop_tokens_free('project', self.project), 50)
        deal.with_user(self.buyer_user).action_demo_pay()
        self.assertEqual(self.project._coop_holder_balance(self.buyer), (150, 150))
        self.assertEqual(self.project._coop_holder_balance(self.seller), (50, 50))
        with self.assertRaises(ValidationError):
            self._sale(qty=100, token_kind='project', project_id=self.project.id)
