# -*- coding: utf-8 -*-
"""Доли совладельцев в заказе у продавца — решения 718 и 529.

Проверяем то, что нельзя увидеть глазами: по каждой позиции делится её
собственная сумма, копейки остаются владельцу этой позиции, а суммы блока
сходятся с суммой сделки.
"""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestOrderShares(TransactionCase):
    """Заказ у продавца: у каждой позиции свои совладельцы."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.seller = Partner.create({'name': 'Продавец заказа'})
        cls.buyer = Partner.create({'name': 'Покупатель заказа'})
        cls.vasya = Partner.create({'name': 'Совладелец Василий'})
        cls.petya = Partner.create({'name': 'Совладелец Пётр'})

    def _resource(self, name, price, shares=()):
        resource = self.env['coop.resource'].create({
            'name': name, 'listing_type': 'offer',
            'owner_id': self.seller.id, 'price': price,
        })
        if shares:
            resource.share_ids = [(0, 0, {'partner_id': partner.id,
                                          'share_pct': pct})
                                  for partner, pct in shares]
        return resource

    def _order(self, lines):
        """Позиции заказа → одна сделка с продавцом, как при отправке."""
        cart = self.env['coop.cart.line']
        for resource, quantity in lines:
            cart |= cart.create({'partner_id': self.buyer.id,
                                 'resource_id': resource.id,
                                 'quantity': quantity})
        deal = cart._coop_make_deal(self.buyer, self.seller)
        cart.unlink()
        return deal

    def test_split_by_position(self):
        """Позиция делится своей суммой, а не долей от всей сделки."""
        # 6 000 — 60/40, 2 000 — 50/50, 2 000 — целиком продавцу.
        first = self._resource('Генератор', 6000.0, [(self.seller, 60.0),
                                                     (self.vasya, 40.0)])
        second = self._resource('Пушка', 2000.0, [(self.seller, 50.0),
                                                  (self.petya, 50.0)])
        whole = self._resource('Электростанция', 2000.0)
        deal = self._order([(first, 1.0), (second, 1.0), (whole, 1.0)])
        self.assertEqual(deal.amount, 10000.0)
        line_first = deal.line_ids.filtered(lambda l: l.resource_id == first)
        line_whole = deal.line_ids.filtered(lambda l: l.resource_id == whole)
        self.assertTrue(line_first and line_whole)
        # Сумма блока равна сумме сделки до копейки.
        self.assertAlmostEqual(sum(deal.share_ids.mapped('amount')), 10000.0, 2)
        # По позициям: 6 000 и 2 000 и 2 000.
        by_line = {}
        for share in deal.share_ids:
            by_line.setdefault(share.line_id, 0.0)
            by_line[share.line_id] += share.amount
        self.assertAlmostEqual(by_line[line_first], 6000.0, 2)
        self.assertAlmostEqual(by_line[line_whole], 2000.0, 2)
        # По людям: продавец 3 600 (60 % генератора) + 1 000 (половина
        # пушки) + 2 000 (станция целиком).
        totals = {}
        for share in deal.share_ids:
            totals[share.partner_id] = totals.get(share.partner_id, 0.0) + share.amount
        self.assertAlmostEqual(totals[self.seller], 6600.0, 2)
        self.assertAlmostEqual(totals[self.vasya], 2400.0, 2)
        self.assertAlmostEqual(totals[self.petya], 1000.0, 2)

    def test_share_keeps_rounding_owner(self):
        """Копейки округления — владельцу этой позиции, не соседней."""
        # Треть на троих: 100 / 3 = 33,33 + 33,33 + 33,34.
        shared = self._resource('Участок', 100.0, [(self.seller, 33.34),
                                                   (self.vasya, 33.33),
                                                   (self.petya, 33.33)])
        deal = self._order([(shared, 1.0)])
        self.assertAlmostEqual(sum(deal.share_ids.mapped('amount')), 100.0, 2)
        own = deal.share_ids.filtered(lambda s: s.partner_id == self.seller)
        self.assertAlmostEqual(own.amount, 33.34, 2)

    def test_paid_part_follows_position(self):
        """«Из полученного» делится по сумме позиции, а не поровну."""
        shared = self._resource('Склад', 3000.0, [(self.seller, 50.0),
                                                  (self.vasya, 50.0)])
        other = self._resource('Стеллаж', 1000.0, [(self.seller, 50.0),
                                                   (self.petya, 50.0)])
        deal = self._order([(shared, 1.0), (other, 1.0)])
        deal.payment_ids[:1].write({'state': 'paid'})
        deal.invalidate_recordset(['amount_paid', 'share_ids'])
        self.assertAlmostEqual(deal.amount_paid, 4000.0, 2)
        # Позиция 3 000: по 1 500; позиция 1 000: по 500.
        for share in deal.share_ids:
            expected = 1500.0 if share.line_id.resource_id == shared else 500.0
            self.assertAlmostEqual(share.amount_paid, expected, 2)
