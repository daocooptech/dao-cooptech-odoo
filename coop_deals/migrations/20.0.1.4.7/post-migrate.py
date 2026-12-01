# -*- coding: utf-8 -*-
"""Открытые сделки по объявлению, навыку, вакансии или проекту без
спецификации получают первую строку из предмета: без неё сделку не
согласовать (владелец 01.12.2026, сделка СД-2026-001325)."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    deals = env['coop.deal'].search([('state', 'in', ('lead', 'draft')),
                                     ('line_ids', '=', False)])
    before = len(deals)
    deals._coop_fill_spec()
    filled = len(deals.filtered('line_ids'))
    _logger.info('Спецификация из предмета: открытых без строк %s, заполнено %s',
                 before, filled)
