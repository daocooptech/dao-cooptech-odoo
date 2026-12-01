# -*- coding: utf-8 -*-
"""Голосования ДАО о смене веса голоса и порога (задача 500, решение 711):
цепочка голосований по каждому ДАО-проекту во всех исходах."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.coop_demo.data import load_dao_polls

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _logger.info('Голосования ДАО заведены: %s', load_dao_polls.load_dao_polls(env))
