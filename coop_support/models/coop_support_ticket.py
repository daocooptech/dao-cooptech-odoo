# -*- coding: utf-8 -*-
"""Обращение в поддержку платформы — «Сообщить об ошибке» (№ 478, решение 713).

Своя модель с перепиской: готового в Community нет, OCA `helpdesk_mgmt`
есть только для 19.0. Автор видит свои обращения, поддержка — все
(правила в `security/ir.access.csv`).

Статусов три — Новое, В работе, Закрыто — без подтверждения автором
(решение 713, п. 4). Ответ поддержки приходит автору в «Мои обращения»
и письмом: автор — подписчик своего обращения.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

SUPPORT_GROUPS = ('coop_support.group_coop_support', 'base.group_system')
# Что ведёт только поддержка: исполнитель и заметка, которую автор не видит.
SUPPORT_ONLY_FIELDS = {'assignee_id', 'internal_note'}


class CoopSupportTicket(models.Model):
    _name = 'coop.support.ticket'
    _description = 'Обращение в поддержку'
    _inherit = ['mail.thread']
    _order = 'id desc'
    _rec_name = 'name'

    name = fields.Char('Номер', readonly=True, copy=False, default='/', index=True)
    summary = fields.Char('Что случилось', required=True, tracking=True)
    description = fields.Text('Подробнее')
    section = fields.Char('Раздел', help='Раздел платформы, где случилась ошибка.')
    page_url = fields.Char('Страница')
    window_size = fields.Char('Окно')
    browser = fields.Char('Браузер')
    console_errors = fields.Text('Ошибки консоли')
    screenshot = fields.Binary('Снимок', attachment=True)
    state = fields.Selection([
        ('new', 'Новое'),
        ('work', 'В работе'),
        ('closed', 'Закрыто'),
    ], string='Статус', default='new', required=True, tracking=True, index=True)
    author_id = fields.Many2one(
        'res.users', string='Автор', required=True, readonly=True, index=True,
        default=lambda self: self.env.user, ondelete='restrict')
    author_partner_id = fields.Many2one(related='author_id.partner_id', string='Автор (контакт)')
    assignee_id = fields.Many2one(
        'res.users', string='Исполнитель', tracking=True, index=True,
        domain=lambda self: [('group_ids', 'in', self.env.ref('coop_support.group_coop_support').ids)])
    internal_note = fields.Text(
        'Внутренняя заметка', groups='coop_support.group_coop_support,base.group_system',
        help='Автор обращения её не видит.')
    closed_date = fields.Datetime('Закрыто', readonly=True, copy=False)
    answer_count = fields.Integer('Ответов', compute='_compute_answer_count')
    coop_is_mine = fields.Boolean('Моё', compute='_compute_coop_is_mine', search='_search_coop_is_mine')
    coop_is_support = fields.Boolean(compute='_compute_coop_is_support')

    # ------------------------------------------------------------------
    # Вычисляемые

    def _compute_answer_count(self):
        """Ответы — сообщения переписки не от автора обращения."""
        counts = {}
        if self.ids:
            rows = self.env['mail.message'].sudo()._read_group(
                [('model', '=', self._name), ('res_id', 'in', self.ids),
                 ('message_type', '=', 'comment')],
                ['res_id', 'author_id'], ['__count'])
            authors = {t.id: t.author_id.partner_id for t in self}
            for res_id, author, count in rows:
                if author != authors.get(res_id):
                    counts[res_id] = counts.get(res_id, 0) + count
        for ticket in self:
            ticket.answer_count = counts.get(ticket.id, 0)

    @api.depends_context('uid')
    def _compute_coop_is_mine(self):
        for ticket in self:
            ticket.coop_is_mine = ticket.author_id == self.env.user

    def _search_coop_is_mine(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(_('Отбор «Моё» — только «да» или «нет».'))
        positive = (operator == '=') == value
        return [('author_id', '=' if positive else '!=', self.env.uid)]

    @api.depends_context('uid')
    def _compute_coop_is_support(self):
        is_support = self._user_is_support()
        for ticket in self:
            ticket.coop_is_support = is_support

    def _user_is_support(self):
        user = self.env.user
        return any(user.has_group(group) for group in SUPPORT_GROUPS)

    # ------------------------------------------------------------------
    # Создание и правка

    @api.model_create_multi
    def create(self, vals_list):
        sequence = self.env['ir.sequence'].sudo()
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = sequence.next_by_code('coop.support.ticket') or '/'
        tickets = super().create(vals_list)
        # Автор — подписчик: ответ поддержки уходит ему письмом и в колокол,
        # даже если обращение завела не его сессия (демо, перенос).
        for ticket in tickets:
            ticket.message_subscribe(partner_ids=ticket.author_id.partner_id.ids)
        return tickets

    def write(self, vals):
        if not self.env.su and SUPPORT_ONLY_FIELDS & set(vals) and not self._user_is_support():
            raise AccessError(_('Исполнителя и внутреннюю заметку ведёт поддержка.'))
        if 'state' in vals:
            vals = dict(vals, closed_date=fields.Datetime.now() if vals['state'] == 'closed' else False)
        return super().write(vals)

    # ------------------------------------------------------------------
    # Действия

    def _check_support(self):
        if not self._user_is_support():
            raise AccessError(_('Это действие — для поддержки платформы.'))

    def action_take(self):
        """«Взять себе»: исполнитель — я, обращение — в работу."""
        self._check_support()
        self.write({'assignee_id': self.env.uid, 'state': 'work'})
        return True

    def action_start(self):
        self._check_support()
        self.filtered(lambda t: t.state == 'new').write({'state': 'work'})
        return True

    def action_close(self):
        """Закрыть может автор (своё) и поддержка (любое)."""
        for ticket in self:
            if not ticket.coop_is_mine:
                ticket._check_support()
        self.write({'state': 'closed'})
        return True

    def action_reopen(self):
        self._check_support()
        self.write({'state': 'work'})
        return True

    @api.model
    def coop_support_counts(self):
        """Счётчики меню учётной записи.

        `mine` — свои обращения с непрочитанным ответом; `queue` — для
        поддержки: открытые обращения без исполнителя.
        """
        is_support = self._user_is_support()
        mine = self.search_count([
            ('author_id', '=', self.env.uid), ('message_needaction', '=', True)])
        queue = self.search_count([
            ('state', '!=', 'closed'), ('assignee_id', '=', False)]) if is_support else 0
        return {'is_support': is_support, 'mine': mine, 'queue': queue}
