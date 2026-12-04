# -*- coding: utf-8 -*-
"""Продажа токенов за рубли (решение 715): объявления и сделки. Идемпотентно."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_token_sale

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Продажа токенов за рубли — сделок: %s', load_token_sale.load_token_sale(env))
