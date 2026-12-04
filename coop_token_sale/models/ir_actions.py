# -*- coding: utf-8 -*-
from markupsafe import Markup

from odoo import _, models

from .coop_token_sale import coop_is_by_resident

REGION_MODELS = ('coop.token.sale', 'coop.token.sale.deal')


class IrActionsActWindow(models.Model):
    """Продажа токенов резиденту Беларуси — страница с объяснением, а не
    каталог (решение 668 п. 3; владелец 05.12.2026: «на странице просто
    пишем: данные операции недоступны в вашем регионе по таким-то
    причинам»).

    Подменяется словарь действия, а не запись: отбор пустой, создание
    выключено, а пояснение — в блоке пустой страницы движка. Кнопки
    «Купить» и «Выставить» в модели закрыты тоже — на случай прямой ссылки.
    """

    _inherit = 'ir.actions.act_window'

    def _get_action_dict(self):
        result = super()._get_action_dict()
        if len(self) == 1 and result.get('res_model') in REGION_MODELS:
            partner = self.env.user._coop_acting_partner()
            if coop_is_by_resident(partner):
                result['domain'] = [('id', '=', 0)]
                # Контекст действия — строка-выражение; создание
                # выключается дописанным ключом, остальное не трогаем.
                ctx_expr = (result.get('context') or '{}').strip()
                inner = ctx_expr[1:-1].strip().rstrip(',')
                result['context'] = '{%s}' % ', '.join(filter(None, [inner, "'create': False"]))
                result['help'] = Markup(
                    '<p class="o_view_nocontent_empty_folder">%s</p><p>%s</p><p>%s</p>') % (
                    _('Эти операции недоступны в вашем регионе'),
                    _('В профиле указано, что вы живёте в Беларуси. Резиденты Беларуси '
                      'продают и покупают токены за деньги только через оператора Парка '
                      'высоких технологий — так требует Указ № 367.'),
                    _('Оператор пока не подключён к платформе, поэтому прямая продажа '
                      'между участниками для вас закрыта. Токены остаются у вас — ими '
                      'можно оплачивать услуги платформы.'))
        return result
