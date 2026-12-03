# -*- coding: utf-8 -*-
"""Валюта объявлений ресурсов — по стране города (владелец 02.12.2026). Идемпотентно."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import fix_resource_currency

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Объявления ресурсов — валюта по стране города: %s',
                 fix_resource_currency.fix_resource_currency(env))
