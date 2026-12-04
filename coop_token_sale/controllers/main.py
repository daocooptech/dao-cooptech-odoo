# -*- coding: utf-8 -*-
"""Уведомления платёжного сервиса об оплате.

Тело уведомления не проверяем и ему не верим: берём из него только номер
платежа и спрашиваем сервис о состоянии сами (`_coop_payment_notify`).
"""
import json

from odoo import http
from odoo.http import request


class CoopTokenSaleController(http.Controller):

    @http.route('/coop/payment/notify', type='http', auth='public',
                methods=['POST'], csrf=False)
    def payment_notify(self, **kwargs):
        try:
            data = json.loads(request.httprequest.get_data() or b'{}')
        except ValueError:
            data = {}
        ref = (data.get('object') or {}).get('id') or data.get('payment_ref') \
            or kwargs.get('payment_ref')
        if ref:
            request.env['coop.token.sale.deal'].sudo()._coop_payment_notify(str(ref))
        # Сервису отвечаем «принято» всегда: повторять ему нечего, состояние
        # платежа мы узнаём сами.
        return request.make_response('', status=200)
