# -*- coding: utf-8 -*-
"""Дополнительный выпуск токенов услуг платформы (решение 714 пп. 3, 6).

Под задачи нашего проекта токены выпускаются сами — в момент приёмки
работы, без предела. Выпуск сверх этого — только решением рабочей группы
платформы: и сам выпуск, и его сумму утверждают не менее 75 % её членов.
Сумма в голосовании одна: её и утверждают; другая сумма — другое
предложение.
"""
import math
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .coop_bounty_p2 import _tokens

EMISSION_PERCENT = 75
EMISSION_DAYS = 7


class CoopBountyFundEmission(models.Model):
    _name = 'coop.bounty.emission'
    _description = 'Предложение дополнительного выпуска токенов'
    _inherit = ['mail.thread']
    _order = 'create_date desc, id desc'

    amount = fields.Integer(string='Сумма, токенов', required=True, tracking=True)
    purpose = fields.Text(string='На что', required=True,
                          help='Зачем нужен выпуск сверх выпущенного под задачи.')
    proposer_id = fields.Many2one(
        'res.partner', string='Предложил', required=True, readonly=True, index=True,
        default=lambda self: self.env.user.partner_id)
    state = fields.Selection([
        ('voting', 'Голосование'),
        ('accepted', 'Выпущено'),
        ('rejected', 'Не принято'),
        ('withdrawn', 'Снято'),
    ], string='Состояние', default='voting', required=True, tracking=True, index=True)
    deadline = fields.Date(
        string='Голосование до', readonly=True,
        default=lambda self: fields.Date.context_today(self) + timedelta(days=EMISSION_DAYS))
    closed_date = fields.Date(string='Итог подведён', readonly=True)
    vote_ids = fields.One2many('coop.bounty.emission.vote', 'emission_id', string='Голоса')
    member_count = fields.Integer(
        string='В рабочей группе', readonly=True,
        help='Состав группы на момент предложения: от него считается порог.')
    required_count = fields.Integer(
        string='Нужно «за»', readonly=True,
        help='Не менее 75 % членов рабочей группы (решение 714).')
    yes_count = fields.Integer(string='За', compute='_compute_tally')
    no_count = fields.Integer(string='Против', compute='_compute_tally')
    me_voter = fields.Boolean(compute='_compute_me')
    my_choice = fields.Selection([('yes', 'За'), ('no', 'Против')], string='Мой голос',
                                 compute='_compute_me')

    _amount_positive = models.Constraint('check(amount > 0)', 'Сумма выпуска — больше нуля.')

    @api.depends('amount')
    def _compute_display_name(self):
        for record in self:
            record.display_name = _('Дополнительный выпуск %s COOP') % _tokens(record.amount)

    @api.depends('vote_ids.choice')
    def _compute_tally(self):
        for record in self:
            record.yes_count = len(record.vote_ids.filtered(lambda v: v.choice == 'yes'))
            record.no_count = len(record.vote_ids.filtered(lambda v: v.choice == 'no'))

    @api.depends_context('uid')
    def _compute_me(self):
        me = self.env.user.partner_id
        members = self._coop_members()
        for record in self:
            record.me_voter = me in members
            vote = record.vote_ids.filtered(lambda v: v.partner_id == me)
            record.my_choice = vote.choice if vote else False

    @api.model
    def _coop_members(self):
        """Рабочая группа платформы — действующие членства с ролью «платформа»."""
        return self.env['coop.membership'].sudo().search(
            [('role', '=', 'platform'), ('state', '=', 'active')]).partner_id

    @api.model_create_multi
    def create(self, vals_list):
        members = self._coop_members()
        if not self.env.su and self.env.user.partner_id not in members:
            raise UserError(_('Предложить дополнительный выпуск может член рабочей группы платформы.'))
        if not members:
            raise UserError(_('В рабочей группе платформы никого нет — голосовать некому.'))
        for vals in vals_list:
            vals.setdefault('member_count', len(members))
            vals.setdefault('required_count', math.ceil(len(members) * EMISSION_PERCENT / 100))
        records = super().create(vals_list)
        for record in records.sudo().filtered(lambda r: r.state == 'voting'):
            record.message_post(
                body=_('Предложен дополнительный выпуск %(amount)s COOP: %(purpose)s. Выпуск и '
                       'сумму утверждают не менее %(need)s из %(total)s членов рабочей группы; '
                       'голосовать до %(date)s.',
                       amount=_tokens(record.amount), purpose=record.purpose,
                       need=record.required_count, total=record.member_count,
                       date=record.deadline.strftime('%d.%m.%Y')),
                partner_ids=members.ids, subtype_xmlid='mail.mt_comment')
        return records

    def write(self, vals):
        if {'amount', 'purpose'} & set(vals) and not self.env.su:
            raise UserError(_('Предложение на голосовании не меняют: снимите и внесите новое.'))
        return super().write(vals)

    def action_submit(self):
        """Кнопка окна: запись уже сохранена и вынесена на голосование."""
        return {'type': 'ir.actions.act_window_close'}

    # ── Голоса ──────────────────────────────────────────────────────────

    def action_vote_yes(self):
        for record in self:
            record._vote('yes')
        return True

    def action_vote_no(self):
        for record in self:
            record._vote('no')
        return True

    def _vote(self, choice):
        """Голос члена рабочей группы. Повторный голос заменяет прежний."""
        self.ensure_one()
        if self.state != 'voting':
            raise UserError(_('Голосование уже закрыто.'))
        me = self.env.user.partner_id
        if me not in self._coop_members():
            raise UserError(_('Голосуют члены рабочей группы платформы.'))
        Vote = self.env['coop.bounty.emission.vote'].sudo()
        vote = Vote.search([('emission_id', '=', self.id), ('partner_id', '=', me.id)])
        if vote:
            vote.choice = choice
        else:
            Vote.create({'emission_id': self.id, 'partner_id': me.id, 'choice': choice})
        self.invalidate_recordset(['yes_count', 'no_count'])
        self._check_result()
        return True

    def _check_result(self):
        """Итог раньше срока: «за» набрано, его уже не набрать или все проголосовали."""
        self.ensure_one()
        if self.yes_count >= self.required_count \
                or self.member_count - self.no_count < self.required_count \
                or not (self._coop_members() - self.vote_ids.partner_id):
            self._close()

    def action_withdraw(self):
        for record in self:
            if record.state != 'voting':
                raise UserError(_('Снять можно только идущее голосование.'))
            if record.proposer_id != self.env.user.partner_id and not self.env.su:
                raise UserError(_('Снять предложение может тот, кто его внёс.'))
            record.sudo().write({'state': 'withdrawn',
                                 'closed_date': fields.Date.context_today(record)})
            record.message_post(body=_('Предложение снято — выпуска нет.'))
        return True

    def _close(self):
        self.ensure_one()
        accepted = self.yes_count >= self.required_count
        self.sudo().write({'state': 'accepted' if accepted else 'rejected',
                           'closed_date': fields.Date.context_today(self)})
        if accepted:
            text = _('Выпуск утверждён: «за» %(yes)s из %(total)s при пороге %(need)s. '
                     'Выпущено %(amount)s COOP.')
        else:
            text = _('Не принято: «за» %(yes)s из %(total)s, нужно %(need)s. Выпуска нет.')
        self.sudo().message_post(body=text % {
            'yes': self.yes_count, 'total': self.member_count, 'need': self.required_count,
            'amount': _tokens(self.amount)})

    @api.model
    def _cron_deadlines(self):
        today = fields.Date.context_today(self)
        for record in self.sudo().search([('state', '=', 'voting'), ('deadline', '<', today)]):
            record._close()


class CoopBountyFundEmissionVote(models.Model):
    _name = 'coop.bounty.emission.vote'
    _description = 'Голос о дополнительном выпуске'
    _order = 'id'

    emission_id = fields.Many2one('coop.bounty.emission', required=True,
                                  ondelete='cascade', index=True)
    partner_id = fields.Many2one('res.partner', string='Член рабочей группы', required=True)
    choice = fields.Selection([('yes', 'За'), ('no', 'Против')], string='Голос', required=True)

    _uniq_voter = models.Constraint('unique(emission_id, partner_id)',
                                    'Один член группы — один голос.')


class CoopProjectEmission(models.Model):
    """Дополнительный выпуск — с карточки нашего проекта (фонда нет, 714 п. 7)."""
    _inherit = 'coop.project'

    coop_wg_member = fields.Boolean(compute='_compute_coop_wg_member')

    @api.depends_context('uid')
    def _compute_coop_wg_member(self):
        member = self.env.user.partner_id in self.env['coop.bounty.emission']._coop_members()
        for project in self:
            project.coop_wg_member = member

    def action_coop_emissions(self):
        return self.env['ir.actions.act_window']._for_xml_id('coop_bounty.action_coop_bounty_emission')

    def action_coop_propose_emission(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Предложить дополнительный выпуск'),
            'res_model': 'coop.bounty.emission',
            'view_mode': 'form',
            'views': [(self.env.ref('coop_bounty.view_coop_bounty_emission_propose').id, 'form')],
            'target': 'new',
        }
