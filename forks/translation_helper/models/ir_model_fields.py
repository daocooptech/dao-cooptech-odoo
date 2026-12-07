from odoo import api, models
from odoo.http import request


class IrModelFields(models.Model):
    _inherit = "ir.model.fields"

    @api.model
    def get_field_string(self, model_name):
        """В режиме переводчика (?translate=1) сбрасываем кэш, чтобы новый перевод
        подписи поля был виден без перезапуска. Вне режима — штатное поведение."""
        if request and request.session.get("translate") and self.env.user._is_system():
            self.env.transaction.invalidate_ormcache('stable')
        return super().get_field_string(model_name)
