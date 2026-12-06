# -*- coding: utf-8 -*-
"""Решение 532: оргсбор — от 1 до 200 %. Старые значения за границами
прижимаются к ним до того, как движок поставит ограничение в базе."""


def migrate(cr, version):
    cr.execute("""
        UPDATE coop_groupbuy
           SET org_fee_percent = least(greatest(coalesce(org_fee_percent, 1), 1), 200)
         WHERE org_fee_percent IS NULL OR org_fee_percent < 1 OR org_fee_percent > 200
    """)
