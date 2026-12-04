# -*- coding: utf-8 -*-
"""Единицы демо-выпусков токенов — по виду ресурса (владелец 04.12.2026).
Утеплитель «в сутках», станок «в тоннах» — переписать. Идемпотентно."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_tokens

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Единицы демо-выпусков по ресурсу — исправлено: %s',
                 load_tokens.fix_claim_units(env))
