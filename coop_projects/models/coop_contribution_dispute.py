# -*- coding: utf-8 -*-
"""Спор об оценке вклада в проект (решение 710, задача № 499).

Доля — это вклад, делённый на сумму вкладов (решение 157), поэтому
завышенная оценка чужого вклада уменьшает долю каждого. До спора оценку
принятого вклада оспорить было нельзя никак.

Порядок (владелец 30.11.2026):

1. Оспорить может любой вкладчик проекта с принятым вкладом — в течение
   7 дней после принятия оспариваемого вклада.
2. 7 дней сторонам договориться: вкладчик соглашается с предложенной
   оценкой — спор закрыт.
3. Не договорились — голосование вкладчиков, 7 дней. Каждый называет
   оценку в рублях (0 — снять вклад). Вес голоса: в коммерческом проекте —
   по доле, в кооперативном и некоммерческом — один участник (человек или
   организация) — один голос, в ДАО — как выбрано у проекта (решение 711).
   Итог — медиана по весу.
4. Вкладчик согласен с медианой (или молчит 7 дней) — она становится
   оценкой. Не согласен — заказывает оценку за свой счёт, и принимающая
   сторона её утверждает или отклоняет вклад.

На время спора доля считается по прежней оценке; вклад помечен
«оспаривается».
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

DISPUTE_DAYS = 7

DISPUTE_STATES = [
    ('talks', 'Переговоры'),
    ('voting', 'Голосование'),
    ('decided', 'Итог голосования'),
    ('appraisal', 'Независимая оценка'),
    ('closed', 'Закрыт'),
    ('withdrawn', 'Снят'),
]
OPEN_STATES = ('talks', 'voting', 'decided', 'appraisal')


def money(value):
    """«1 362 917» — рубли без копеек, с пробелами по разрядам."""
    return '{:,.0f}'.format(value or 0).replace(',', ' ')


def weighted_median(pairs):
    """Медиана по весу: значение, на котором набирается половина веса.

    `pairs` — [(оценка, вес)]. При ровно половине веса на границе берётся
    середина двух соседних значений, как у обычной медианы чётного ряда.
    """
    pairs = sorted((v, w) for v, w in pairs if w > 0)
    if not pairs:
        return None
    total = sum(w for _v, w in pairs)
    half = total / 2.0
    acc = 0.0
    for i, (value, weight) in enumerate(pairs):
        acc += weight
        if abs(acc - half) < 1e-9 and i + 1 < len(pairs):
            return (value + pairs[i + 1][0]) / 2.0
        if acc > half:
            return value
    return pairs[-1][0]


class CoopContributionDispute(models.Model):
    _name = 'coop.project.contribution.dispute'
    _description = 'Спор об оценке вклада'
    _inherit = ['mail.thread']
    _order = 'create_date desc, id desc'

    contribution_id = fields.Many2one(
        'coop.project.contribution', string='Вклад', required=True,
        ondelete='cascade', index=True)
    project_id = fields.Many2one(
        related='contribution_id.project_id', store=True, index=True,
        string='Проект')
    contributor_id = fields.Many2one(
        related='contribution_id.partner_id', store=True, string='Вкладчик')
    currency_id = fields.Many2one(related='contribution_id.currency_id')
    resource_id = fields.Many2one(
        related='contribution_id.resource_id', string='Ресурс')
    challenger_id = fields.Many2one(
        'res.partner', string='Оспорил', required=True, index=True)
    reason = fields.Text(string='Обоснование', required=True)
    old_value = fields.Monetary(
        string='Оценка до спора', currency_field='currency_id', readonly=True)
    proposed_value = fields.Monetary(
        string='Предложенная оценка', currency_field='currency_id',
        required=True)
    state = fields.Selection(DISPUTE_STATES, string='Этап', default='talks',
                             required=True, tracking=True, index=True)
    deadline = fields.Date(
        string='Срок этапа', tracking=True,
        help='До какого дня идёт текущий этап. Срок вышел — этап закрывает '
             'ежедневная проверка.')
    weighting = fields.Selection([
        ('share', 'По доле'),
        ('head', 'Один участник — один голос'),
    ], string='Вес голоса', compute='_compute_weighting')
    vote_ids = fields.One2many(
        'coop.project.contribution.dispute.vote', 'dispute_id',
        string='Голоса')
    vote_count = fields.Integer(compute='_compute_vote_count', string='Голосов')
    median_value = fields.Monetary(
        string='Медиана голосования', currency_field='currency_id',
        readonly=True, tracking=True)
    appraisal_value = fields.Monetary(
        string='Независимая оценка', currency_field='currency_id',
        tracking=True)
    appraisal_attachment_ids = fields.Many2many(
        'ir.attachment', string='Отчёт об оценке')
    result_value = fields.Monetary(
        string='Итоговая оценка', currency_field='currency_id', readonly=True)
    outcome = fields.Selection([
        ('agreed', 'Договорились'),
        ('median', 'По медиане голосования'),
        ('appraisal', 'По независимой оценке'),
        ('removed', 'Вклад снят'),
        ('kept', 'Оценка оставлена'),
        ('withdrawn', 'Спор снят'),
    ], string='Исход', readonly=True, tracking=True)

    me_contributor = fields.Boolean(compute='_compute_me')
    me_challenger = fields.Boolean(compute='_compute_me')
    me_voter = fields.Boolean(compute='_compute_me')
    me_decider = fields.Boolean(compute='_compute_me')
    my_vote = fields.Monetary(compute='_compute_me', currency_field='currency_id',
                              string='Мой голос')

    def _compute_me(self):
        actors = self.env.user.coop_actor_partner_ids
        me = self.env.user._coop_acting_partner()
        for record in self:
            record.me_contributor = record.contributor_id in actors
            record.me_challenger = record.challenger_id in actors
            record.me_voter = me in record._voters()
            try:
                record.contribution_id._check_can_decide()
                record.me_decider = True
            except UserError:
                record.me_decider = False
            vote = record.vote_ids.filtered(lambda v: v.partner_id == me)
            record.my_vote = vote.value if vote else 0.0

    def _action_wizard(self, mode, title):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': title,
            'res_model': 'coop.project.contribution.dispute.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_mode': mode, 'default_dispute_id': self.id,
                        'default_contribution_id': self.contribution_id.id},
        }

    def action_open_vote(self):
        return self._action_wizard('vote', _('Ваша оценка вклада'))

    def action_open_appraisal(self):
        return self._action_wizard('appraisal', _('Независимая оценка'))

    @api.depends('contribution_id.name')
    def _compute_display_name(self):
        for record in self:
            record.display_name = _('Спор об оценке: %s') % (
                record.contribution_id.name or '')

    @api.depends('project_id.kind', 'project_id.dao_weighting')
    def _compute_weighting(self):
        for record in self:
            project = record.project_id
            if project.kind == 'dao':
                # ДАО — вес выбран у проекта (решение 711).
                record.weighting = project.dao_weighting
            else:
                record.weighting = 'head' if project.kind in (
                    'cooperative', 'nonprofit') else 'share'

    @api.depends('vote_ids')
    def _compute_vote_count(self):
        for record in self:
            record.vote_count = len(record.vote_ids)

    # ── Кто здесь кто ───────────────────────────────────────────────────

    def _me(self):
        return self.env.user._coop_acting_partner()

    def _voters(self):
        """Вкладчики проекта: у кого есть принятый вклад."""
        self.ensure_one()
        return self.project_id.sudo().contribution_ids.filtered(
            lambda c: c.state == 'accepted').mapped('partner_id')

    def _weight_of(self, partner):
        self.ensure_one()
        if self.weighting == 'head':
            return 1.0
        return sum(self.project_id.sudo().contribution_ids.filtered(
            lambda c: c.state == 'accepted' and c.partner_id == partner
        ).mapped('share_percent'))

    def _notify(self, partners, body):
        self.env['coop.notification'].sudo()._notify(
            partners, body, record=self.contribution_id, kind='project')
        self.sudo().message_post(body=body)

    def _parties(self):
        """Стороны спора: вкладчик, оспоривший и принимающая сторона."""
        self.ensure_one()
        contribution = self.contribution_id
        deciders = contribution.need_id._need_deciders() \
            if contribution.need_id else contribution.project_id.partner_id
        return self.contributor_id | self.challenger_id | deciders

    def _next(self, state, **vals):
        vals.update(state=state, deadline=fields.Date.context_today(self)
                    + timedelta(days=DISPUTE_DAYS)
                    if state in OPEN_STATES else False)
        self.sudo().write(vals)

    # ── Этапы ───────────────────────────────────────────────────────────

    def action_agree(self):
        """Вкладчик согласен с предложенной оценкой — спор закрыт."""
        for record in self:
            record._check_state('talks')
            record._check_is_contributor()
            record._finish(record.proposed_value, 'agreed')
        return True

    def action_withdraw(self):
        """Оспоривший снимает спор — оценка остаётся прежней."""
        for record in self:
            if record.state not in ('talks', 'voting'):
                raise UserError(_('Снять спор можно до итога голосования.'))
            if record._me() != record.challenger_id and not self.env.su:
                raise UserError(_('Снять спор может только тот, кто его открыл.'))
            record._next('withdrawn', outcome='withdrawn')
            record._notify(record._parties(), _(
                'Спор об оценке вклада «%s» снят — оценка остаётся прежней.'
            ) % record.contribution_id.name)
        return True

    def action_start_voting(self):
        """Переговоры не дали согласия — голосуют вкладчики."""
        for record in self:
            record._check_state('talks')
            record._next('voting')
            record._notify(record._voters() | record._parties(), _(
                'Голосование по оценке вклада «%(what)s» в проекте «%(project)s»: '
                'назовите свою оценку в рублях (0 — снять вклад) до %(date)s.',
                what=record.contribution_id.name,
                project=record.project_id.name, date=record.deadline))
        return True

    def action_vote(self, value):
        """Голос вкладчика — его оценка вклада в рублях. Повторный голос заменяет прежний."""
        self.ensure_one()
        self._check_state('voting')
        if value is None or value < 0:
            raise UserError(_('Оценка — число рублей, 0 и больше.'))
        me = self._me()
        if me not in self._voters():
            raise UserError(_(
                'Голосуют вкладчики проекта — те, у кого есть принятый вклад.'))
        Vote = self.env['coop.project.contribution.dispute.vote'].sudo()
        vote = Vote.search([('dispute_id', '=', self.id), ('partner_id', '=', me.id)])
        vals = {'value': value, 'weight': self._weight_of(me)}
        if vote:
            vote.write(vals)
        else:
            Vote.create(dict(vals, dispute_id=self.id, partner_id=me.id))
        if not (self._voters() - self.vote_ids.mapped('partner_id')):
            self._close_voting()
        return True

    def _close_voting(self):
        self.ensure_one()
        median = weighted_median([(v.value, v.weight) for v in self.vote_ids])
        if median is None:
            # Никто не проголосовал — оспаривание не поддержано.
            self._finish(self.old_value, 'kept')
            return
        self._next('decided', median_value=median)
        self._notify(self._parties(), _(
            'Итог голосования по вкладу «%(what)s»: %(median)s ₽ (медиана по %(n)s '
            'голосам). Вкладчик может согласиться или в течение 7 дней представить '
            'независимую оценку за свой счёт.',
            what=self.contribution_id.name, median=money(median), n=len(self.vote_ids)))

    def action_accept_median(self):
        for record in self:
            record._check_state('decided')
            record._check_is_contributor()
            record._apply_median()
        return True

    def _apply_median(self):
        self.ensure_one()
        if not self.median_value:
            self._finish(0.0, 'removed')
        else:
            self._finish(self.median_value, 'median')

    def action_request_appraisal(self):
        """Вкладчик не согласен с медианой — закажет оценку за свой счёт."""
        for record in self:
            record._check_state('decided')
            record._check_is_contributor()
            record._next('appraisal')
            record._notify(record._parties(), _(
                'Вкладчик не согласен с итогом голосования по вкладу «%s» и '
                'представит независимую оценку за свой счёт.'
            ) % record.contribution_id.name)
        return True

    def action_submit_appraisal(self, value, attachment_ids=None):
        self.ensure_one()
        self._check_state('appraisal')
        self._check_is_contributor()
        if not value or value <= 0:
            raise UserError(_('Укажите сумму из отчёта об оценке.'))
        vals = {'appraisal_value': value}
        if attachment_ids:
            vals['appraisal_attachment_ids'] = [(6, 0, attachment_ids)]
        self.sudo().write(vals)
        self._notify(self._parties(), _(
            'По вкладу «%(what)s» представлена независимая оценка: %(value)s ₽. '
            'Принимающая сторона утверждает её или отклоняет вклад.',
            what=self.contribution_id.name, value=money(value)))
        return True

    def action_approve_appraisal(self):
        for record in self:
            record._check_state('appraisal')
            record.contribution_id._check_can_decide()
            if not record.appraisal_value:
                raise UserError(_('Независимая оценка ещё не представлена.'))
            record._finish(record.appraisal_value, 'appraisal')
        return True

    def action_reject_appraisal(self):
        """Принимающая сторона не принимает оценку — вклад отклонён."""
        for record in self:
            record._check_state('appraisal')
            record.contribution_id._check_can_decide()
            record._finish(0.0, 'removed')
        return True

    # ── Итог ────────────────────────────────────────────────────────────

    def _finish(self, value, outcome):
        """Закрыть спор: записать оценку во вклад или снять вклад."""
        self.ensure_one()
        contribution = self.contribution_id.sudo()
        if outcome == 'removed':
            contribution.write({'state': 'declined'})
            text = _('Вклад «%s» снят по итогу спора.') % contribution.name
        else:
            if value != contribution.value:
                contribution._coop_revalue(value)
            text = _('Спор по вкладу «%(what)s» закрыт: оценка %(value)s ₽.',
                     what=contribution.name, value=money(value))
        self._next('closed', outcome=outcome, result_value=value)
        self._notify(self._parties() | self._voters(), text)
        if outcome == 'removed':
            # Ресурс уже у проекта — вернуть с расчётом (решение 712).
            self.env['coop.project.contribution.settlement']._coop_open_for(
                self, self.old_value or contribution.value)

    # ── Сроки (ежедневная проверка) ─────────────────────────────────────

    @api.model
    def _cron_deadlines(self):
        today = fields.Date.context_today(self)
        for record in self.sudo().search([('state', 'in', OPEN_STATES),
                                          ('deadline', '<', today)]):
            if record.state == 'talks':
                record.action_start_voting()
            elif record.state == 'voting':
                record._close_voting()
            elif record.state == 'decided':
                # Молчание вкладчика — согласие с итогом голосования.
                record._apply_median()
            elif record.state == 'appraisal':
                # Оценку не представили — действует итог голосования.
                if record.appraisal_value:
                    continue
                record._apply_median()

    # ── Проверки ────────────────────────────────────────────────────────

    def _check_state(self, state):
        if self.state != state:
            raise UserError(_('Спор уже на этапе «%s».') % dict(
                DISPUTE_STATES)[self.state])

    def _check_is_contributor(self):
        if self.env.su:
            return
        if self.contributor_id not in self.env.user.coop_actor_partner_ids:
            raise UserError(_('Это решает вкладчик, чей вклад оспорен.'))


class CoopContributionDisputeVote(models.Model):
    _name = 'coop.project.contribution.dispute.vote'
    _description = 'Голос в споре об оценке вклада'
    _order = 'value, id'

    dispute_id = fields.Many2one(
        'coop.project.contribution.dispute', required=True,
        ondelete='cascade', index=True)
    partner_id = fields.Many2one('res.partner', string='Вкладчик', required=True)
    currency_id = fields.Many2one(related='dispute_id.currency_id')
    value = fields.Monetary(string='Оценка', currency_field='currency_id')
    weight = fields.Float(string='Вес голоса', digits=(16, 4))

    _uniq_voter = models.Constraint(
        'unique(dispute_id, partner_id)',
        'Один вкладчик — один голос в споре.')


class CoopProjectContribution(models.Model):
    _inherit = 'coop.project.contribution'

    dispute_ids = fields.One2many(
        'coop.project.contribution.dispute', 'contribution_id', string='Споры')
    in_dispute = fields.Boolean(
        string='Оспаривается', compute='_compute_in_dispute', store=True,
        help='Доля пока считается по прежней оценке (решение 710).')

    coop_can_dispute = fields.Boolean(compute='_compute_coop_can_dispute')

    def _compute_coop_can_dispute(self):
        me = self.env.user._coop_acting_partner()
        today = fields.Date.context_today(self)
        for record in self:
            record.coop_can_dispute = bool(
                record.state == 'accepted' and not record.in_dispute
                and record.partner_id != me and record.accepted_on
                and (today - record.accepted_on).days <= DISPUTE_DAYS
                and me in record.project_id.sudo().contribution_ids.filtered(
                    lambda c: c.state == 'accepted').mapped('partner_id'))

    def action_open_dispute_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Оспорить оценку вклада'),
            'res_model': 'coop.project.contribution.dispute.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_mode': 'open', 'default_contribution_id': self.id,
                        'default_value': self.value},
        }

    def action_open_dispute(self):
        self.ensure_one()
        dispute = self.dispute_ids.filtered(lambda d: d.state in OPEN_STATES)[:1]             or self.dispute_ids[:1]
        return {
            'type': 'ir.actions.act_window',
            'name': _('Спор об оценке'),
            'res_model': 'coop.project.contribution.dispute',
            'res_id': dispute.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.depends('dispute_ids.state')
    def _compute_in_dispute(self):
        for record in self:
            record.in_dispute = any(d.state in OPEN_STATES for d in record.dispute_ids)

    def action_coop_dispute(self, reason, value):
        """Оспорить оценку принятого вклада (решение 710)."""
        self.ensure_one()
        if self.state != 'accepted':
            raise UserError(_('Оспорить можно только оценку принятого вклада.'))
        if self.in_dispute:
            raise UserError(_('По этому вкладу спор уже идёт.'))
        today = fields.Date.context_today(self)
        if not self.accepted_on or (today - self.accepted_on).days > DISPUTE_DAYS:
            raise UserError(_(
                'Оспорить оценку можно в течение %s дней после принятия вклада.'
            ) % DISPUTE_DAYS)
        if not (reason or '').strip():
            raise UserError(_('Напишите, почему оценка неверна.'))
        if value is None or value < 0:
            raise UserError(_('Предложите свою оценку в рублях.'))
        me = self.env.user._coop_acting_partner()
        Dispute = self.env['coop.project.contribution.dispute'].sudo()
        if me == self.partner_id:
            raise UserError(_('Свой вклад не оспаривают — его оценку меняют по соглашению.'))
        voters = self.project_id.sudo().contribution_ids.filtered(
            lambda c: c.state == 'accepted').mapped('partner_id')
        if me not in voters:
            raise UserError(_(
                'Оспорить оценку может вкладчик проекта — у кого есть принятый вклад.'))
        dispute = Dispute.create({
            'contribution_id': self.id,
            'challenger_id': me.id,
            'reason': reason,
            'old_value': self.value,
            'proposed_value': value,
            'deadline': today + timedelta(days=DISPUTE_DAYS),
        })
        dispute._notify(dispute._parties(), _(
            '%(who)s оспорил оценку вклада «%(what)s» (%(old)s ₽), предлагает '
            '%(new)s ₽: %(reason)s. Семь дней на то, чтобы договориться; дальше '
            '— голосование вкладчиков.',
            who=me.name, what=self.name, old=money(self.value), new=money(value),
            reason=reason.strip().rstrip('.')))
        return dispute

    def _coop_revalue(self, value):
        """Новая оценка по итогу спора; доли — пересчитать под неё."""
        self.ensure_one()
        vals = {'value': value}
        if 'share_tokens' in self._fields and self.share_tokens:
            vals['share_tokens'] = value * (self.share_factor_used or 1.0)
        self.sudo().write(vals)
        if 'share_minted' in self._fields and self.share_minted:
            self.sudo().message_post(body=_(
                'Доли по этому вкладу уже выпущены в сеть: после новой оценки '
                'выпуск нужно привести в соответствие.'))


class CoopContributionDisputeWizard(models.TransientModel):
    """Одно окно на три ввода: открыть спор, проголосовать, представить оценку."""
    _name = 'coop.project.contribution.dispute.wizard'
    _description = 'Спор об оценке вклада — ввод'

    mode = fields.Selection([('open', 'Оспорить'), ('vote', 'Голос'),
                             ('appraisal', 'Независимая оценка')],
                            required=True, default='open')
    contribution_id = fields.Many2one('coop.project.contribution', required=True)
    dispute_id = fields.Many2one('coop.project.contribution.dispute')
    currency_id = fields.Many2one(related='contribution_id.currency_id')
    current_value = fields.Monetary(related='contribution_id.value',
                                    string='Оценка сейчас')
    value = fields.Monetary(string='Ваша оценка, ₽', currency_field='currency_id',
                            help='0 — снять вклад.')
    reason = fields.Text(string='Почему оценка неверна')
    attachment_ids = fields.Many2many('ir.attachment', string='Отчёт об оценке')

    def action_confirm(self):
        self.ensure_one()
        if self.mode == 'open':
            dispute = self.contribution_id.action_coop_dispute(self.reason, self.value)
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'coop.project.contribution.dispute',
                'res_id': dispute.id, 'view_mode': 'form', 'target': 'current'}
        if self.mode == 'vote':
            self.dispute_id.action_vote(self.value)
        else:
            self.dispute_id.action_submit_appraisal(self.value, self.attachment_ids.ids)
        return {'type': 'ir.actions.act_window_close'}
