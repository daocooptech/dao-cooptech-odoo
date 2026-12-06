# -*- coding: utf-8 -*-
"""Интерес к проектам у ресурсов «Участие в проекте» — регионы, города,
направления (решение 530, № 345). Один прогон."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_project_interest

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"tracking_disable": True})
    _logger.info('Интерес к проектам — строк: %s',
                 load_project_interest.load_project_interest(env))
