# -*- coding: utf-8 -*-
"""Возврат снятых вкладов — ~125 расчётов (№ 501, решение 712). Идемпотентно."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_settlements

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Расчёты возврата снятых вкладов: %s',
                 load_settlements.load_settlements(env))
