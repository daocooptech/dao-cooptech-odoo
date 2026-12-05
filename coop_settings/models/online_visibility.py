# -*- coding: utf-8 -*-
"""Кто видит, что человек «в сети» (решение 521).

Переключатель в настройках приватности: всем, друзьям или никому; по
умолчанию — друзьям. Кому видеть не положено, тот получает «не в сети» —
и при загрузке карточек и чатов (поле `im_status` в данных клиента), и
при обновлениях по шине: на канал присутствия такого человека его не
подписывают. Свой статус человек видит всегда.
"""
import re

from odoo import api, fields, models

from odoo.addons.mail.models.ir_websocket import PRESENCE_CHANNEL_PREFIX, PRESENCE_CHANNEL_REGEX

ONLINE_VISIBILITY = [
    ('all', 'Всем'),
    ('friends', 'Друзьям'),
    ('nobody', 'Никому'),
]


class ResPartner(models.Model):
    _inherit = 'res.partner'

    coop_show_online = fields.Selection(
        ONLINE_VISIBILITY, string='Кто видит, что вы в сети', default='friends',
        required=True,
        help='Остальные видят вас «не в сети». Свой статус вы видите всегда.')

    def _coop_online_visible_to(self, viewer):
        """Видит ли `viewer` (партнёр), что этот человек в сети."""
        self.ensure_one()
        if not viewer or viewer == self:
            return True
        mode = self.sudo().coop_show_online or 'friends'
        if mode == 'all':
            return True
        if mode == 'nobody':
            return False
        return viewer in self.sudo().coop_friend_ids


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _coop_online_hidden(self):
        """Скрыт ли статус этого пользователя от текущего."""
        self.ensure_one()
        viewer = self.env.user.partner_id if not self.env.user._is_public() else False
        return not self.sudo().partner_id._coop_online_visible_to(viewer)

    def _store_im_status_fields(self, res):
        res.attr('im_status', lambda u: 'offline' if u.im_status and u._coop_online_hidden()
                 else u.im_status)
        res.attr('im_status_access_token', lambda u: u._get_im_status_access_token())
        res.one('partner_id', '_store_im_status_fields')


class IrWebsocket(models.AbstractModel):
    _inherit = 'ir.websocket'

    @api.model
    def _build_bus_channel_list(self, channels):
        """Каналы присутствия скрывших статус — мимо подписки."""
        hidden = set()
        for channel in channels:
            if not isinstance(channel, str) or not channel.startswith(PRESENCE_CHANNEL_PREFIX):
                continue
            match = re.match(PRESENCE_CHANNEL_REGEX, channel)
            if match and match.group(1) == 'res.users':
                user = self.env['res.users'].sudo().browse(int(match.group(2))).exists()
                if user and user.with_env(self.env)._coop_online_hidden():
                    hidden.add(channel)
        if hidden:
            channels = [c for c in channels if c not in hidden]
        return super()._build_bus_channel_list(channels)
