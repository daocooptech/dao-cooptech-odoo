# -*- coding: utf-8 -*-
"""Рыночный курс цифровых валют к рублю, раз в час (решение 531).

Владелец 26.10.2026: «Рыночный, токен — узел». Рубль ↔ криптовалюта —
по внешнему источнику раз в час; курс токенов и ЦФА платформы назначает
выпустивший их узел (цена выпуска у токена и ЦФА), сюда он не попадает.

Источник — открытый агрегатор бирж CoinGecko: одна просьба на все четыре
монеты, без ключа. Курс — только справочно: сделки на DEX идут по цене,
о которой договорились стороны. Сбой источника — запись в журнал, а не
исключение: экран покажет последний курс с его временем.
"""
import json
import logging
import urllib.request
from datetime import timedelta

from odoo import api, fields, models

from .coop_crypto import ASSETS

_logger = logging.getLogger(__name__)

SOURCE_URL = ('https://api.coingecko.com/api/v3/simple/price'
              '?ids=bitcoin,ethereum,tether,the-open-network&vs_currencies=rub')
SOURCE_IDS = {'bitcoin': 'BTC', 'ethereum': 'ETH', 'tether': 'USDT',
              'the-open-network': 'TON'}
# Курс старше суток — «устарел»: раз в час он должен обновляться, сутки
# без обновления — источник лежит.
STALE_AFTER = timedelta(hours=24)
# Почасовые строки держим 90 дней — на графики хватает, база не пухнет.
KEEP_DAYS = 90


class CoopCryptoRate(models.Model):
    _name = 'coop.crypto.rate'
    _description = 'Рыночный курс цифровой валюты к рублю'
    _order = 'fetched_at desc, id desc'
    _rec_name = 'asset'

    asset = fields.Selection(ASSETS, string='Цифровая валюта', required=True, index=True)
    rub_per_unit = fields.Float(string='Рублей за единицу', digits=(16, 6), required=True)
    fetched_at = fields.Datetime(string='Получен', required=True, index=True,
                                 default=fields.Datetime.now)
    source = fields.Selection([
        ('coingecko', 'CoinGecko'),
        ('manual', 'Вручную'),
    ], string='Источник', default='coingecko', required=True)

    _positive = models.Constraint(
        'check(rub_per_unit > 0)', 'Курс должен быть больше нуля.')

    @api.model
    def coop_market_rate(self, asset):
        """(рублей за единицу, когда получен, устарел) или None."""
        row = self.sudo().search([('asset', '=', asset)], limit=1)
        if not row:
            return None
        stale = fields.Datetime.now() - row.fetched_at > STALE_AFTER
        return row.rub_per_unit, row.fetched_at, stale

    @api.model
    def _parse_source(self, payload):
        data = json.loads(payload)
        rates = {}
        for key, asset in SOURCE_IDS.items():
            value = (data.get(key) or {}).get('rub')
            if value:
                rates[asset] = float(value)
        return rates

    @api.model
    def coop_store_rates(self, rates, source='coingecko'):
        now = fields.Datetime.now()
        self.sudo().create([
            {'asset': asset, 'rub_per_unit': value, 'fetched_at': now, 'source': source}
            for asset, value in rates.items() if value > 0])
        return len(rates)

    @api.model
    def _cron_fetch_rates(self):
        """Раз в час: курс с рынка; старше 90 дней — убрать."""
        try:
            request = urllib.request.Request(
                SOURCE_URL, headers={'User-Agent': 'cooptech-node'})
            with urllib.request.urlopen(request, timeout=20) as response:
                rates = self._parse_source(response.read())
        except Exception as error:  # noqa: BLE001 — любой сбой сети или разбора
            _logger.warning('Курс цифровых валют не получен: %s', error)
            rates = {}
        made = self.coop_store_rates(rates) if rates else 0
        self.sudo().search([
            ('fetched_at', '<', fields.Datetime.now() - timedelta(days=KEEP_DAYS))]).unlink()
        return made
