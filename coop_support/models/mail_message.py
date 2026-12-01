# -*- coding: utf-8 -*-
"""Внутренние заметки обращения видит только поддержка (№ 478, решение владельца 02.12.2026).

Авторы обращений — внутренние пользователи, поэтому движок показал бы им
заметки поддержки. В переписке обращения не-поддержке отдаём всё, кроме
заметок; кнопку «Внутренняя заметка» ей же прячет `chatter_note.js`.
"""
from odoo import models
from odoo.fields import Domain


class MailMessage(models.Model):
    _inherit = 'mail.message'

    def _message_fetch(self, domain, *, thread=None, **kwargs):
        if thread is not None and thread._name == 'coop.support.ticket' \
                and not self.env.su and not thread._user_is_support():
            note = (Domain('message_type', '=', 'comment')
                    & (Domain('is_internal', '=', True) | Domain('subtype_id.internal', '=', True)))
            domain = Domain(True if domain is None else domain) & ~note
        return super()._message_fetch(domain, thread=thread, **kwargs)
