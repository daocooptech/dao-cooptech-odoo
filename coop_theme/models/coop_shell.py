# -*- coding: utf-8 -*-
import json

from odoo import api, models
from odoo.tools.misc import hmac


class CoopShell(models.AbstractModel):
    """Разрешение внешних идентификаторов действий для бокового меню.

    Меню собирается на клиенте по списку разделов, а ссылаться на действия
    приходится по внешним идентификаторам: числовые в разных базах разные.
    Разрешать их из браузера напрямую нельзя — на `ir.model.data` у
    участника нет прав, и не должно быть.

    Отсутствующий идентификатор не ошибка: узел может стоять без части
    модулей, и пункт меню тогда просто не откроется, а не уронит оболочку.
    """
    _name = 'coop.shell'
    _description = 'Оболочка платформы'

    @api.model
    def boot(self):
        """Всё, что оболочке нужно при запуске, — одним запросом.

        Измерено 15 сентября 2026: при открытии страницы оболочка делала
        четыре отдельных вызова — боковое меню, колокольчик,
        переключатель «действую от имени» и признак управляющего. Все
        четыре уходят до того, как начнёт грузиться сам раздел, и занимают
        те же соединения: браузер держит их к одному узлу шесть штук.
        На боевой установке, где обращение стоит триста миллисекунд, это
        секунда с лишним впереди содержимого — при том, что ответы
        умещаются в пару килобайт.

        Части может не быть: узел ставится не всеми модулями сразу.
        Отсутствующий кусок возвращается пустым, а не роняет запуск.
        """
        env = self.env
        Users = env['res.users']
        data = {'acting': self.acting_options(),
                'menu': env.user._coop_menu_state()}

        if 'coop.sidebar.item' in env:
            data['sidebar'] = env['coop.sidebar.item'].items_for_current_user()
        if 'coop.notification' in env:
            data['unread'] = env['coop.notification'].unread_count()
        if hasattr(Users, 'coop_admin_state'):
            data['admin'] = Users.coop_admin_state()
        return data

    @api.model
    def resolve_actions(self, xmlids):
        resolved = {}
        for xmlid in xmlids or []:
            record = self.env.ref(xmlid, raise_if_not_found=False)
            # Только действия. Внешний идентификатор может указывать на что
            # угодно — на пункт меню, на представление, на запись справочника,
            # — и число оттуда откроет не тот экран или не откроет никакой.
            if record and record._name.startswith('ir.actions.'):
                resolved[xmlid] = record.id
        return resolved

    @api.model
    def resolve_paths(self, paths):
        """Номера действий по коротким адресам.

        Через свой метод, а не запросом к `ir.actions.actions` из
        браузера: читать эту модель участнику не положено, и прямой
        `search_read` отвечает «Odoo Server Error» — без объяснения, что
        именно не так. Подсветка открытого раздела от этого молча
        пропадала на всех коротких адресах, то есть на всей платформе.
        """
        resolved = {}
        if not paths:
            return resolved
        actions = self.env['ir.actions.actions'].sudo().search(
            [('path', 'in', list(paths))])
        for action in actions:
            resolved[action.path] = action.id
        return resolved

    # ── Переключатель «действую от имени…» ───────────────────────────────
    #
    # Организация — сторона обязательства, но кнопку всегда нажимает
    # человек. Переключатель хранится на сервере: при разборе спора надо
    # восстановить, от чьего имени была нажата кнопка, а не поверить тому,
    # что осталось в чужом браузере.

    @api.model
    def acting_options(self):
        user = self.env.user
        return {
            'current': user.coop_acting_as_id.id or user.partner_id.id,
            'self': user.partner_id.id,
            'options': [
                {'id': partner.id,
                 'name': partner.display_name,
                 'isCompany': partner.is_company}
                for partner in user.coop_actor_partner_ids
            ],
        }

    @api.model
    def registry_hash(self):
        """Метка версии модулей — та же, что `session.registry_hash` клиента.

        Меняется при каждом обновлении модулей (выкатке). Клиент сверяет
        её со своей и, если разошлись, перезагружает страницу: иначе
        открытая вкладка держит старые описания форм и меню, пока
        пользователь не обновит страницу сам (владелец 02.12.2026).
        """
        return hmac(self.env(su=True), 'webclient-cache',
                    self.env.registry.registry_sequence)

    @api.model
    def set_acting(self, partner_id):
        """Переключиться на организацию или обратно на себя.

        Свой партнёр в списке есть наравне с организациями — это и есть
        «действую от себя», и отдельного пункта «выключить» не нужно.
        """
        user = self.env.user
        partner_id = int(partner_id or 0)
        if partner_id == user.partner_id.id:
            partner_id = False
        user.action_coop_act_as(partner_id)
        return True

    @api.model
    def set_menu_state(self, rail_wide=None, sub_collapsed=None):
        """Запомнить вид меню за участником (дизайн-система, решение 459).

        Пишется под sudo: поле служебное, участнику его не видно, а права
        писать в свою учётную запись у него нет.
        """
        user = self.env.user
        state = user._coop_menu_state()
        if rail_wide is not None:
            state['rail_wide'] = bool(rail_wide)
        if sub_collapsed is not None:
            state['sub_collapsed'] = bool(sub_collapsed)
        user.sudo().coop_menu_state = json.dumps(state)
        return state
