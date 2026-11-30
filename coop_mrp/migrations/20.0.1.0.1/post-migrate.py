# -*- coding: utf-8 -*-
"""Префикс выпусков «/MO/» → «/ПР/» у существующих складов и номеров (задача 381)."""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    cr.execute("""
        UPDATE ir_sequence s SET prefix = replace(s.prefix, '/MO/', '/ПР/')
          FROM stock_picking_type t
         WHERE t.sequence_id = s.id AND t.code = 'mrp_operation'
           AND s.prefix LIKE '%%/MO/'
    """)
    seqs = cr.rowcount
    cr.execute("UPDATE mrp_production SET name = replace(name, '/MO/', '/ПР/') WHERE name LIKE '%%/MO/%%'")
    _logger.info('Префикс выпусков ПР: последовательностей %s, заказов %s', seqs, cr.rowcount)
