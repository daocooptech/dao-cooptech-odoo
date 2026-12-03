# -*- coding: utf-8 -*-
"""Вклады вещью — ресурс из каталога вкладчика (владелец 02.12.2026). Идемпотентно."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import link_contribution_resources

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Вклады вещью — привязано ресурсов: %s',
                 link_contribution_resources.link_contribution_resources(env))
