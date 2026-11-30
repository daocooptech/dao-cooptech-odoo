# -*- coding: utf-8 -*-
from odoo import models


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    def _get_sequence_values(self, name=False, code=False):
        """Номера выпусков — «СКЛ/ПР/00001», а не «СКЛ/MO/» (задача 381).

        Движок берёт префикс `MO` (Manufacturing Order) латиницей; в
        русском интерфейсе он читался как опечатка рядом со «СКЛ».
        """
        values = super()._get_sequence_values(name=name, code=code)
        manu = values.get('manu_type_id')
        if manu and manu.get('prefix', '').endswith('/MO/'):
            manu['prefix'] = manu['prefix'][:-len('/MO/')] + '/ПР/'
        return values
