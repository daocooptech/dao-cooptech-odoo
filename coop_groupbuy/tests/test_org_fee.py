# -*- coding: utf-8 -*-
"""Решение 532: оргсбор 1–200 % наценкой, 5 % его — платформе (674)."""
from datetime import date

from psycopg2 import IntegrityError

from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestOrgFee(TransactionCase):

    def _buy(self, pct, price=330.0):
        return self.env['coop.groupbuy'].create({
            'name': 'Гречка', 'organizer_id': self.env.user.partner_id.id,
            'min_volume': 10, 'base_price': price, 'org_fee_percent': pct,
            'stop_date': date(2027, 1, 31),
        })

    def test_markup_and_platform_share(self):
        buy = self._buy(10.0)
        # 330 = 300 поставщику + 30 оргсбора (10 % к 300), из них 1,5 — платформе
        self.assertEqual(buy.supplier_price, 300.0)
        self.assertEqual(buy.org_fee_amount, 30.0)
        self.assertEqual(buy.platform_fee_amount, 1.5)
        order = self.env['coop.groupbuy.order'].create({
            'groupbuy_id': buy.id, 'partner_id': self.env.user.partner_id.id,
            'quantity': 2})
        self.assertEqual(order.fee_amount, 60.0)
        self.assertEqual(order.platform_fee_amount, 3.0)
        self.assertEqual(order.supplier_amount, 600.0)

    def test_two_hundred_percent_keeps_supplier_positive(self):
        buy = self._buy(200.0, price=300.0)
        self.assertEqual(buy.supplier_price, 100.0)
        self.assertEqual(buy.org_fee_amount, 200.0)

    def test_range(self):
        for pct in (0.5, 200.5):
            with self.subTest(pct=pct), mute_logger('odoo.sql_db'), \
                    self.assertRaises(IntegrityError), self.env.cr.savepoint():
                self._buy(pct)
