# -*- coding: utf-8 -*-
"""Вес голоса в ДАО-проекте и голосование о его смене (решение 711, № 500).

Владелец 30.11.2026: вес голоса в ДАО выбирается при создании проекта —
по доле или «один участник — один голос». Сменить его можно
переголосованием: решение принято, если «за» больше порога, по умолчанию
75 %. Порог у проекта свой и тоже меняется голосованием, но для смены
самого порога «за» всегда должно быть больше 75 % (владелец 01.12.2026),
иначе порог можно было бы снизить тем же меньшинством, которое он
сдерживает.

Пока в проекте нет ни одного принятого вклада, голосовать некому — вес
и порог инициатор правит прямо в карточке. С первым принятым вкладом
поля закрываются, дальше — только голосованием.

Голосуют вкладчики (у кого есть принятый вклад) — те же, что в споре
о вкладе (решение 710). Вес голоса в самом голосовании — нынешний вес
проекта. Срок — 7 дней; итог наступает раньше, как только «за» перевалило
порог или «против» набрало столько, что порог уже не взять.
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

POLL_DAYS = 7
DEFAULT_THRESHOLD = 75
# Порог, которым меняется сам порог, — неизменный (владелец 01.12.2026).
THRESHOLD_CHANGE_PERCENT = 75

WEIGHTINGS = [
    ('share', 'По доле'),
    ('head', 'Один участник — один голос'),
]
POLL_STATES = [
    ('voting', 'Голосование'),
    ('accepted', 'Принято'),
    ('rejected', 'Не принято'),
    ('withdrawn', 'Снято'),
]


class CoopProject(models.Model):
    _inherit = 'coop.project'

    dao_weighting = fields.Selection(
        WEIGHTINGS, string='Вес голоса', default='share', required=True,
        tracking=True,
        help='Как считается голос вкладчика в ДАО-проекте: по доле в проекте '
             'или один участник — один голос. Выбирается при создании, '
             'потом меняется только голосованием вкладчиков.')
    dao_threshold = fields.Integer(
        string='Порог смены, %', default=DEFAULT_THRESHOLD, required=True,
        tracking=True,
        help='Сколько голосов «за» должно быть больше, чтобы сменить вес '
             'голоса. Сам порог меняется голосованием, где «за» больше 75 %.')
    dao_poll_ids = fields.One2many(
        'coop.project.dao.poll', 'project_id', string='Голосования')
    dao_locked = fields.Boolean(
        compute='_compute_dao_locked',
        help='Есть принятые вклады — вес и порог меняются только голосованием.')
    dao_can_propose = fields.Boolean(compute='_compute_dao_can_propose')

    @api.constrains('dao_threshold')
    def _check_dao_threshold(self):
        for record in self:
            if not 50 <= record.dao_threshold <= 99:
                raise ValidationError(_(
                    'Порог смены — от 50 до 99 %: решение принято, если «за» '
                    'больше порога.'))

    @api.depends('contribution_ids.state')
    def _compute_dao_locked(self):
        for record in self:
            record.dao_locked = bool(record.sudo().contribution_ids.filtered(
                lambda c: c.state == 'accepted'))

    def _compute_dao_can_propose(self):
        me = self.env.user._coop_acting_partner()
        for record in self:
            record.dao_can_propose = (
                record.kind == 'dao' and record.dao_locked
                and me in record._dao_voters()
                and not record.sudo().dao_poll_ids.filtered(
                    lambda p: p.state == 'voting'))

    def _dao_voters(self):
        """Вкладчики проекта: у кого есть принятый вклад."""
        self.ensure_one()
        return self.sudo().contribution_ids.filtered(
            lambda c: c.state == 'accepted').mapped('partner_id')

    def _dao_weight_of(self, partner, weighting=None):
        self.ensure_one()
        if (weighting or self.dao_weighting) == 'head':
            return 1.0
        return sum(self.sudo().contribution_ids.filtered(
            lambda c: c.state == 'accepted' and c.partner_id == partner
        ).mapped('share_percent'))

    def write(self, vals):
        if ({'dao_weighting', 'dao_threshold'} & set(vals)
                and not self.env.context.get('coop_dao_poll')
                and not self.env.su):
            for record in self:
                if record.kind == 'dao' and record.dao_locked:
                    raise UserError(_(
                        'В проекте уже есть принятые вклады: вес голоса и порог '
                        'смены меняются только голосованием вкладчиков.'))
        return super().write(vals)

    def action_open_dao_poll_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Предложить смену'),
            'res_model': 'coop.project.dao.poll.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_project_id': self.id},
        }


class CoopProjectDaoPoll(models.Model):
    _name = 'coop.project.dao.poll'
    _description = 'Голосование о смене веса голоса в ДАО-проекте'
    _inherit = ['mail.thread']
    _order = 'create_date desc, id desc'

    project_id = fields.Many2one(
        'coop.project', string='Проект', required=True, ondelete='cascade',
        index=True)
    subject = fields.Selection([
        ('weighting', 'Вес голоса'),
        ('threshold', 'Порог смены'),
    ], string='Что меняем', required=True)
    initiator_id = fields.Many2one(
        'res.partner', string='Предложил', required=True, index=True)
    reason = fields.Text(string='Зачем')
    old_weighting = fields.Selection(WEIGHTINGS, string='Вес голоса сейчас',
                                     readonly=True)
    new_weighting = fields.Selection(WEIGHTINGS, string='Новый вес голоса')
    old_threshold = fields.Integer(string='Порог сейчас, %', readonly=True)
    new_threshold = fields.Integer(string='Новый порог, %')
    required_percent = fields.Integer(
        string='Нужно «за» больше, %', readonly=True,
        help='Для смены веса — порог проекта на момент начала голосования; '
             'для смены порога — всегда 75 %.')
    state = fields.Selection(POLL_STATES, string='Состояние', default='voting',
                             required=True, tracking=True, index=True)
    deadline = fields.Date(string='Голосование до', readonly=True)
    closed_date = fields.Date(string='Итог подведён', readonly=True)
    vote_ids = fields.One2many('coop.project.dao.poll.vote', 'poll_id',
                               string='Голоса')
    yes_percent = fields.Float(string='За, %', compute='_compute_tally',
                               digits=(5, 1))
    no_percent = fields.Float(string='Против, %', compute='_compute_tally',
                              digits=(5, 1))
    voter_count = fields.Integer(string='Вкладчиков', compute='_compute_tally')
    vote_count = fields.Integer(string='Проголосовали', compute='_compute_tally')
    me_voter = fields.Boolean(compute='_compute_me')
    me_initiator = fields.Boolean(compute='_compute_me')
    my_choice = fields.Selection([('yes', 'За'), ('no', 'Против')],
                                 compute='_compute_me', string='Мой голос')

    @api.depends('subject', 'new_weighting', 'new_threshold', 'project_id.name')
    def _compute_display_name(self):
        names = dict(WEIGHTINGS)
        for record in self:
            if record.subject == 'threshold':
                what = _('порог смены — %s %%') % record.new_threshold
            else:
                what = _('вес голоса — %s') % (
                    names.get(record.new_weighting, '') or '').lower()
            record.display_name = _('Сменить %s') % what

    def _total_weight(self):
        self.ensure_one()
        project = self.project_id
        return sum(project._dao_weight_of(p, self.old_weighting)
                   for p in project._dao_voters())

    @api.depends('vote_ids.choice', 'vote_ids.weight')
    def _compute_tally(self):
        for record in self:
            total = record._total_weight() if record.project_id else 0.0
            yes = sum(record.vote_ids.filtered(
                lambda v: v.choice == 'yes').mapped('weight'))
            no = sum(record.vote_ids.filtered(
                lambda v: v.choice == 'no').mapped('weight'))
            record.yes_percent = 100.0 * yes / total if total else 0.0
            record.no_percent = 100.0 * no / total if total else 0.0
            record.voter_count = len(record.project_id._dao_voters()) \
                if record.project_id else 0
            record.vote_count = len(record.vote_ids)

    def _compute_me(self):
        me = self.env.user._coop_acting_partner()
        actors = self.env.user.coop_actor_partner_ids
        for record in self:
            record.me_voter = me in record.project_id._dao_voters()
            record.me_initiator = record.initiator_id in actors
            vote = record.vote_ids.filtered(lambda v: v.partner_id == me)
            record.my_choice = vote.choice if vote else False

    # ── Начало ──────────────────────────────────────────────────────────

    @api.model
    def _coop_start(self, project, subject, value, reason=False):
        """Открыть голосование. Проверки — здесь, а не в окне ввода."""
        project.ensure_one()
        if project.kind != 'dao':
            raise UserError(_('Голосование о весе голоса — только в ДАО-проекте.'))
        me = self.env.user._coop_acting_partner()
        if me not in project._dao_voters():
            raise UserError(_(
                'Предложить смену может вкладчик проекта — тот, у кого есть '
                'принятый вклад.'))
        if project.sudo().dao_poll_ids.filtered(lambda p: p.state == 'voting'):
            raise UserError(_(
                'В проекте уже идёт голосование — дождитесь итога.'))
        vals = {
            'project_id': project.id, 'subject': subject, 'reason': reason,
            'initiator_id': me.id,
            'old_weighting': project.dao_weighting,
            'old_threshold': project.dao_threshold,
            'deadline': fields.Date.context_today(self) + timedelta(days=POLL_DAYS),
        }
        if subject == 'weighting':
            if not value or value == project.dao_weighting:
                raise UserError(_('Выберите вес голоса, отличный от нынешнего.'))
            vals.update(new_weighting=value,
                        required_percent=project.dao_threshold)
        else:
            if not value or value == project.dao_threshold:
                raise UserError(_('Укажите порог, отличный от нынешнего.'))
            if not 50 <= value <= 99:
                raise UserError(_('Порог смены — от 50 до 99 %.'))
            vals.update(new_threshold=value,
                        required_percent=THRESHOLD_CHANGE_PERCENT)
        poll = self.sudo().create(vals)
        poll._notify(project._dao_voters(), _(
            'Голосование в проекте «%(project)s»: %(what)s. Решение принято, '
            'если «за» больше %(need)s %% голосов. Голосовать до %(date)s.',
            project=project.name, what=poll.display_name.lower(),
            need=poll.required_percent, date=poll.deadline))
        # Голос предложившего сам не ставится: выбор у каждого, и у него
        # тоже (владелец 01.12.2026).
        return poll

    def _notify(self, partners, body):
        self.env['coop.notification'].sudo()._notify(
            partners, body, record=self.project_id, kind='project')
        self.sudo().message_post(body=body)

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
        """Голос вкладчика. Повторный голос заменяет прежний."""
        self.ensure_one()
        if self.state != 'voting':
            raise UserError(_('Голосование уже закрыто.'))
        me = self.env.user._coop_acting_partner()
        project = self.project_id
        if me not in project._dao_voters():
            raise UserError(_(
                'Голосуют вкладчики проекта — те, у кого есть принятый вклад.'))
        Vote = self.env['coop.project.dao.poll.vote'].sudo()
        vote = Vote.search([('poll_id', '=', self.id), ('partner_id', '=', me.id)])
        vals = {'choice': choice,
                'weight': project._dao_weight_of(me, self.old_weighting)}
        if vote:
            vote.write(vals)
        else:
            Vote.create(dict(vals, poll_id=self.id, partner_id=me.id))
        self.invalidate_recordset(['yes_percent', 'no_percent', 'vote_count'])
        self._check_early_result()
        return True

    def _check_early_result(self):
        """Итог раньше срока: «за» уже больше порога или его уже не набрать."""
        self.ensure_one()
        if self.yes_percent > self.required_percent:
            self._close()
        elif self.no_percent >= 100 - self.required_percent:
            self._close()
        elif not (self.project_id._dao_voters()
                  - self.vote_ids.mapped('partner_id')):
            self._close()

    def action_withdraw(self):
        for record in self:
            if record.state != 'voting':
                raise UserError(_('Снять можно только идущее голосование.'))
            if not record.me_initiator and not self.env.su:
                raise UserError(_('Снять голосование может тот, кто его предложил.'))
            record.sudo().write({'state': 'withdrawn',
                                 'closed_date': fields.Date.context_today(record)})
            record._notify(record.project_id._dao_voters(), _(
                'Голосование в проекте «%(project)s» снято: %(what)s — без изменений.',
                project=record.project_id.name, what=record.display_name.lower()))
        return True

    # ── Итог ────────────────────────────────────────────────────────────

    def _close(self):
        self.ensure_one()
        accepted = self.yes_percent > self.required_percent
        self.sudo().write({'state': 'accepted' if accepted else 'rejected',
                           'closed_date': fields.Date.context_today(self)})
        project = self.project_id.sudo().with_context(coop_dao_poll=True)
        if accepted:
            if self.subject == 'weighting':
                project.write({'dao_weighting': self.new_weighting})
            else:
                project.write({'dao_threshold': self.new_threshold})
            text = _('Принято: %(what)s. «За» %(yes).1f %% при пороге %(need)s %%.')
        else:
            text = _('Не принято: %(what)s. «За» %(yes).1f %% — нужно больше '
                     '%(need)s %%. Всё остаётся как было.')
        self._notify(project._dao_voters(), _('Проект «%s». ') % project.name
                     + text % {'what': self.display_name.lower(),
                               'yes': self.yes_percent,
                               'need': self.required_percent})

    @api.model
    def _cron_deadlines(self):
        today = fields.Date.context_today(self)
        for poll in self.sudo().search([('state', '=', 'voting'),
                                        ('deadline', '<', today)]):
            poll._close()


class CoopProjectDaoPollVote(models.Model):
    _name = 'coop.project.dao.poll.vote'
    _description = 'Голос о смене веса голоса в ДАО-проекте'
    _order = 'id'

    poll_id = fields.Many2one('coop.project.dao.poll', required=True,
                              ondelete='cascade', index=True)
    partner_id = fields.Many2one('res.partner', string='Вкладчик', required=True)
    choice = fields.Selection([('yes', 'За'), ('no', 'Против')], string='Голос',
                              required=True)
    weight = fields.Float(string='Вес голоса', digits=(16, 4))

    _uniq_voter = models.Constraint(
        'unique(poll_id, partner_id)',
        'Один вкладчик — один голос в голосовании.')


class CoopProjectDaoPollWizard(models.TransientModel):
    _name = 'coop.project.dao.poll.wizard'
    _description = 'Предложить смену веса голоса или порога'

    project_id = fields.Many2one('coop.project', string='Проект', required=True,
                                 readonly=True)
    subject = fields.Selection([
        ('weighting', 'Вес голоса'),
        ('threshold', 'Порог смены'),
    ], string='Что меняем', required=True, default='weighting')
    current_weighting = fields.Selection(related='project_id.dao_weighting',
                                         string='Сейчас')
    current_threshold = fields.Integer(related='project_id.dao_threshold',
                                       string='Сейчас, %')
    new_weighting = fields.Selection(WEIGHTINGS, string='Новый вес голоса')
    new_threshold = fields.Integer(string='Новый порог, %')
    reason = fields.Text(string='Зачем')

    def action_confirm(self):
        self.ensure_one()
        value = self.new_weighting if self.subject == 'weighting' \
            else self.new_threshold
        poll = self.env['coop.project.dao.poll']._coop_start(
            self.project_id, self.subject, value, self.reason)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'coop.project.dao.poll',
            'res_id': poll.id,
            'view_mode': 'form',
            'target': 'current',
        }
