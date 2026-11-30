# -*- coding: utf-8 -*-
"""Споры об оценке вкладов (задача 499, решение 710): ~120 споров во всех
этапах и исходах, часть — с участием dashkevich."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_disputes

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _logger.info('Споры о вкладах заведены: %s', load_disputes.load_disputes(env))
