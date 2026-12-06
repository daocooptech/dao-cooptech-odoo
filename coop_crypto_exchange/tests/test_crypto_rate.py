# -*- coding: utf-8 -*-
"""Решение 531: рыночный курс цифровых валют к рублю."""
from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestCryptoRate(TransactionCase):

    def test_parse_and_latest(self):
        Rate = self.env['coop.crypto.rate']
        rates = Rate._parse_source(
            b'{"bitcoin":{"rub":3686909},"tether":{"rub":83.29},"the-open-network":{}}')
        self.assertEqual(rates, {'BTC': 3686909.0, 'USDT': 83.29})
        Rate.coop_store_rates(rates)
        price, _at, stale = Rate.coop_market_rate('USDT')
        self.assertEqual(price, 83.29)
        self.assertFalse(stale)

    def test_stale(self):
        Rate = self.env['coop.crypto.rate']
        Rate.search([('asset', '=', 'TON')]).unlink()
        Rate.create({'asset': 'TON', 'rub_per_unit': 60.0,
                     'fetched_at': fields.Datetime.now() - timedelta(hours=30)})
        self.assertTrue(Rate.coop_market_rate('TON')[2])
