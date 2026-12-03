# -*- coding: utf-8 -*-
"""Адреса объявлениям, заведённым демо-загрузчиками этого обновления.

`coop_geo` раздаёт адреса при своей загрузке данных, а загрузчики
`coop_demo` работают позже — в своих миграциях. Объявления, заведённые
ими, оставались без улицы и точки на карте до следующего `-u coop_geo`.
Папка 0.0.0, стадия end: после каждого обновления `coop_demo`, когда
загружено всё. Уже заполненное не трогается.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if 'coop.geo.mixin' in env:
        env['coop.geo.mixin']._coop_fill_demo_addresses()
