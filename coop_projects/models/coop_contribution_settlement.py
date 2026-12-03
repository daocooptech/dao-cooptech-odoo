# -*- coding: utf-8 -*-
"""Расчёт по снятому вкладу (решение 712, задача № 501).

Вклад сняли по итогу спора (медиана 0 или отклонена независимая оценка),
а ресурс уже у проекта. Вещь возвращается вкладчику, и стороны
рассчитываются за время, пока проект ею пользовался.

Исход спора (710) решает только долю, а не рыночную цену вещи: компенсация
считается от рынка, иначе голосованием «0» можно было бы бесплатно
пользоваться чужой вещью. Порядок (владелец 01.12.2026, по разбору
coop-economist, проверено legal-counsel по ГК):

1. Сальдо = плата за пользование + ущерб сверх нормального износа −
   полученное вкладчиком по доле за время спора. Нормальный износ входит
   в плату за пользование.
2. Стоимость вещи (Б) — независимая оценка вкладчика, иначе медиана
   аналогов продажи, иначе оценка, принятая проектом до спора.
3. Спор о сумме — независимая оценка, платит проигравшая сторона.
4. Неотделимые улучшения без согласия вкладчика не взыскиваются,
   отделимые проект забирает.
6. Трудовой вклад — платится только за принятое.
8. Отрицательное сальдо — долг вкладчика только между коммерческими
   организациями (ст. 575 ГК), в остальных случаях обнуляется.
9. Полученное по доле токенами возвращается токенами, рубли — рублями,
   без зачёта (ст. 410 ГК).

Формула: С — месяцы от акта приёма до акта возврата; А — ставка аренды
(из карточки, медиана аналогов или Б / СПИ × 1,2); пользование =
min(А × С, Б). Утрачена — Б × (1 − С / СПИ), не меньше 10 % Б;
потреблена или неделимо вошла в результат — Б.

Срок оплаты — 30 дней после утверждения; на возражение — 7 дней,
молчание — согласие.
"""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

OBJECTION_DAYS = 7
PAY_DAYS = 30
RENT_MARKUP = 1.2          # Б / СПИ × 1,2 — ставка, если аналогов нет
LOST_FLOOR = 0.10          # утраченная вещь — не меньше 10 % Б

SETTLEMENT_STATES = [
    ('objection', 'На возражении'),
    ('contested', 'Оспаривается'),
    ('approved', 'Утверждён'),
    ('paid', 'Оплачен'),
]

OUTCOMES = [
    ('returned', 'Вещь возвращена'),
    ('damaged', 'Возвращена с повреждением'),
    ('lost', 'Утрачена'),
    ('consumed', 'Потреблена'),
    ('embedded', 'Вошла в результат'),
    ('money', 'Деньги — возврат суммой'),
    ('labour', 'Труд — оплата принятого'),
]

# Срок полезного использования по умолчанию, месяцев — по виду вклада.
# Вкладчик может уточнить в карточке.
DEFAULT_LIFE = {
    'resource': 84, 'space': 360, 'material': 60, 'knowledge': 36,
    'intangible': 36, 'labour': 0, 'money': 0,
}


def months_between(start, end):
    """Месяцы между датами с долей неполного месяца."""
    if not start or not end or end <= start:
        return 0.0
    delta = relativedelta(end, start)
    whole = delta.years * 12 + delta.months
    rest = (end - (start + relativedelta(months=whole))).days
    return round(whole + rest / 30.0, 2)


class CoopContributionSettlement(models.Model):
    _name = 'coop.project.contribution.settlement'
    _description = 'Расчёт по снятому вкладу'
    _inherit = ['mail.thread']
    _order = 'create_date desc, id desc'

    contribution_id = fields.Many2one(
        'coop.project.contribution', string='Вклад', required=True,
        index=True, ondelete='cascade')
    dispute_id = fields.Many2one(
        'coop.project.contribution.dispute', string='Спор', index=True,
        ondelete='set null')
    project_id = fields.Many2one(
        related='contribution_id.project_id', store=True, index=True)
    project_kind = fields.Selection(related='project_id.kind')
    contributor_id = fields.Many2one(
        related='contribution_id.partner_id', store=True, index=True,
        string='Вкладчик')
    initiator_id = fields.Many2one(
        related='project_id.partner_id', store=True, string='Инициатор проекта')
    kind = fields.Selection(related='contribution_id.kind', store=True)
    resource_id = fields.Many2one(
        related='contribution_id.resource_id', string='Ресурс')
    currency_id = fields.Many2one(related='contribution_id.currency_id')

    outcome = fields.Selection(
        OUTCOMES, string='Что с ресурсом', required=True, default='returned',
        tracking=True)

    # ── Срок пользования (С) ─────────────────────────────────────────────
    received_on = fields.Date(
        string='Акт приёма', required=True,
        help='Когда проект получил ресурс. Без отдельного акта — дата '
             'принятия вклада.')
    received_note = fields.Char(string='Состояние при приёме')
    returned_on = fields.Date(
        string='Акт возврата', tracking=True,
        help='Пока вещь не вернули, срок считается по сегодняшний день. '
             'Тянет с приёмкой вкладчик — до решения по спору плюс 14 дней.')
    returned_note = fields.Char(string='Состояние при возврате')
    photo_ids = fields.Many2many(
        'ir.attachment', 'coop_settlement_photo_rel', 'settlement_id',
        'attachment_id', string='Фото и акты')
    months = fields.Float(
        string='Срок, мес.', compute='_compute_amounts', store=True,
        digits=(8, 2))
    useful_life = fields.Integer(
        string='Срок полезного использования, мес.',
        help='По справочнику категорий; вкладчик может уточнить.')

    # ── Стоимость (Б) и ставка (А) ───────────────────────────────────────
    base_value = fields.Monetary(
        string='Стоимость вещи', currency_field='currency_id',
        required=True, tracking=True)
    base_source = fields.Selection([
        ('appraisal', 'Независимая оценка вкладчика'),
        ('market', 'Медиана аналогов продажи'),
        ('accepted', 'Оценка, принятая проектом до спора'),
    ], string='Источник стоимости', required=True, default='accepted')
    rent_source = fields.Selection([
        ('card', 'Ставка из карточки ресурса'),
        ('market', 'Медиана аналогов аренды'),
        ('formula', 'Стоимость ÷ срок × 1,2'),
    ], string='Источник ставки', required=True, default='formula')
    rent_rate_set = fields.Monetary(
        string='Ставка из карточки или аналогов', currency_field='currency_id')
    rent_rate = fields.Monetary(
        string='Ставка, ₽/мес.', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    analogs_note = fields.Text(
        string='Аналоги', help='Ссылки на объявления, по которым взяты '
                               'медианы стоимости и ставки.')

    # ── Составляющие ─────────────────────────────────────────────────────
    damage_amount = fields.Monetary(
        string='Ущерб сверх износа', currency_field='currency_id',
        help='Смета ремонта или потеря стоимости сверх нормального износа.')
    damage_doc_ids = fields.Many2many(
        'ir.attachment', 'coop_settlement_damage_rel', 'settlement_id',
        'attachment_id', string='Документ об ущербе')
    accepted_work = fields.Monetary(
        string='Принятая работа', currency_field='currency_id',
        help='Трудовой вклад: то, что проект фактически использовал в '
             'результате (решение 712 п. 6).')
    improvements_amount = fields.Monetary(
        string='Улучшения проекта', currency_field='currency_id')
    improvements_separable = fields.Boolean(
        string='Отделимые', help='Отделимые улучшения проект забирает.')
    improvements_consent = fields.Boolean(
        string='Вкладчик согласен их оплатить',
        help='Неотделимые улучшения без согласия вкладчика не взыскиваются '
             '(решение 712 п. 4).')
    paid_rub = fields.Monetary(
        string='Получено по доле, ₽', currency_field='currency_id',
        help='Выплаты вкладчику по доле за время спора.')
    paid_tokens = fields.Float(
        string='Получено по доле, токенов', digits=(16, 2),
        help='Возвращается токенами, отдельно от рублей (решение 712 п. 9).')

    use_amount = fields.Monetary(
        string='Плата за пользование', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    loss_amount = fields.Monetary(
        string='Возмещение стоимости', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    improvements_charge = fields.Monetary(
        string='Улучшения к зачёту', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    saldo = fields.Monetary(
        string='Сальдо', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    amount_due = fields.Monetary(
        string='Проект платит вкладчику', currency_field='currency_id',
        compute='_compute_amounts', store=True, tracking=True)
    debt_amount = fields.Monetary(
        string='Вкладчик должен проекту', currency_field='currency_id',
        compute='_compute_amounts', store=True)
    both_commercial = fields.Boolean(
        string='Обе стороны — коммерческие организации',
        compute='_compute_amounts', store=True)

    # ── Этапы ────────────────────────────────────────────────────────────
    state = fields.Selection(
        SETTLEMENT_STATES, string='Состояние', default='objection',
        required=True, index=True, tracking=True)
    deadline = fields.Date(string='Возразить до')
    objector = fields.Selection([
        ('contributor', 'Вкладчик'), ('project', 'Проект'),
    ], string='Возразил')
    claimed_amount = fields.Monetary(
        string='Сумма по возражению', currency_field='currency_id')
    objection_reason = fields.Text(string='Почему расчёт неверен')
    appraisal_amount = fields.Monetary(
        string='Независимая оценка суммы', currency_field='currency_id',
        tracking=True)
    appraisal_cost = fields.Monetary(
        string='Стоимость оценки', currency_field='currency_id')
    appraisal_payer = fields.Selection([
        ('contributor', 'Вкладчик'), ('project', 'Проект'),
    ], string='Оценку оплачивает',
        help='Проигравшая сторона — чья сумма дальше от оценки.')
    final_amount = fields.Monetary(
        string='К оплате', currency_field='currency_id',
        compute='_compute_final_amount', store=True,
        help='Независимая оценка суммы, если была, иначе расчёт платформы.')
    approved_on = fields.Date(string='Утверждён', readonly=True)
    due_date = fields.Date(string='Оплатить до', readonly=True)
    paid_on = fields.Date(string='Оплачен', readonly=True)
    pay_method = fields.Selection([
        ('rub', 'Рубли'), ('offset', 'Зачёт'), ('tokens', 'Токены'),
    ], string='Чем платит проект', default='rub',
        help='По выбору вкладчика (решение 662).')
    is_overdue = fields.Boolean(
        string='Просрочен', compute='_compute_is_overdue',
        search='_search_is_overdue')

    me_contributor = fields.Boolean(compute='_compute_me')
    me_project = fields.Boolean(compute='_compute_me')

    # ── Расчёт ───────────────────────────────────────────────────────────

    @api.depends('outcome', 'received_on', 'returned_on', 'useful_life',
                 'base_value', 'rent_source', 'rent_rate_set',
                 'damage_amount', 'accepted_work', 'improvements_amount',
                 'improvements_separable', 'improvements_consent',
                 'paid_rub', 'contributor_id.is_company',
                 'initiator_id.is_company', 'project_id.kind')
    def _compute_amounts(self):
        today = fields.Date.context_today(self)
        for rec in self:
            base = rec.base_value or 0.0
            life = rec.useful_life or 0
            months = months_between(rec.received_on, rec.returned_on or today)
            if rec.rent_source in ('card', 'market') and rec.rent_rate_set:
                rate = rec.rent_rate_set
            else:
                rate = base / life * RENT_MARKUP if life else 0.0
            use = loss = 0.0
            if rec.outcome in ('returned', 'damaged', 'lost'):
                use = min(rate * months, base)
            if rec.outcome == 'lost':
                left = 1 - months / life if life else 0.0
                loss = max(base * left, base * LOST_FLOOR)
            elif rec.outcome in ('consumed', 'embedded', 'money'):
                loss = base
            elif rec.outcome == 'labour':
                loss = rec.accepted_work
            damage = rec.damage_amount if rec.outcome == 'damaged' else 0.0
            charge = 0.0
            if rec.improvements_amount and not rec.improvements_separable \
                    and rec.improvements_consent:
                charge = rec.improvements_amount
            saldo = use + damage + loss - (rec.paid_rub or 0.0) - charge
            both = bool(rec.contributor_id.is_company
                        and rec.initiator_id.is_company
                        and rec.project_id.kind == 'commercial')
            rec.months = months
            rec.rent_rate = round(rate, 2)
            rec.use_amount = round(use, 2)
            rec.loss_amount = round(loss, 2)
            rec.improvements_charge = charge
            rec.saldo = round(saldo, 2)
            rec.both_commercial = both
            rec.amount_due = round(max(saldo, 0.0), 2)
            rec.debt_amount = round(-saldo, 2) if saldo < 0 and both else 0.0

    @api.depends('amount_due', 'appraisal_amount')
    def _compute_final_amount(self):
        for rec in self:
            rec.final_amount = rec.appraisal_amount or rec.amount_due

    def _final_amount(self):
        """Сумма к оплате: независимая оценка, если была, иначе расчёт."""
        self.ensure_one()
        return self.appraisal_amount or self.amount_due

    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_overdue = bool(rec.state == 'approved' and rec.due_date
                                  and rec.due_date < today)

    def _search_is_overdue(self, operator, value):
        today = fields.Date.context_today(self)
        domain = [('state', '=', 'approved'), ('due_date', '<', today)]
        # Движок 20 приводит «= True» к «not in [False]» и т. п.
        if operator in ('in', 'not in'):
            values = {bool(v) for v in (value if isinstance(
                value, (list, tuple, set)) else [value])}
            wanted = values if operator == 'in' else {True, False} - values
            positive = True in wanted
        else:
            positive = bool(value) == (operator == '=')
        return domain if positive else ['!', '&'] + domain

    def _compute_me(self):
        actors = self.env.user.coop_actor_partner_ids
        user = self.env.user
        for rec in self:
            rec.me_contributor = rec.contributor_id in actors
            # Сторона проекта — инициатор (или кому организация поручила
            # сделки), а у вклада на потребность — ещё её ответственный.
            initiator = rec.initiator_id
            mine = initiator in actors or (
                initiator and user.coop_has_power('deal', initiator))
            if not mine:
                try:
                    rec.contribution_id._check_can_decide()
                    mine = True
                except UserError:
                    mine = False
            rec.me_project = bool(mine)

    @api.depends('contribution_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = _('Возврат: %s') % (rec.contribution_id.name or '')

    # ── Создание по итогу спора ──────────────────────────────────────────

    @api.model
    def _coop_open_for(self, dispute, old_value):
        """Расчёт для вклада, снятого спором. Один на вклад."""
        contribution = dispute.contribution_id.sudo()
        if self.sudo().search_count([('contribution_id', '=', contribution.id)]):
            return self.browse()
        kind = contribution.kind
        outcome = {'money': 'money', 'labour': 'labour'}.get(kind, 'returned')
        if kind == 'material':
            outcome = 'consumed'
        if dispute.appraisal_value:
            base, source = dispute.appraisal_value, 'appraisal'
        else:
            base, source = old_value, 'accepted'
        vals = {
            'contribution_id': contribution.id,
            'dispute_id': dispute.id,
            'outcome': outcome,
            'received_on': contribution.delivered_on
            or contribution.accepted_on or contribution.offered_on
            or fields.Date.context_today(self),
            'useful_life': DEFAULT_LIFE.get(kind, 60),
            'base_value': base,
            'base_source': source,
            'accepted_work': old_value if kind == 'labour' else 0.0,
            'deadline': fields.Date.context_today(self)
            + timedelta(days=OBJECTION_DAYS),
        }
        rate = contribution.resource_id.price if (
            contribution.resource_id and contribution.ownership_kind == 'use') else 0.0
        if rate:
            vals.update(rent_source='card', rent_rate_set=rate)
        record = self.sudo().create(vals)
        record._notify(_('По снятому вкладу «%(what)s» посчитан возврат: '
                         'проект платит %(sum)s ₽. Возразить можно 7 дней.',
                         what=contribution.name,
                         sum='{:,.0f}'.format(record.amount_due).replace(',', ' ')))
        return record

    def _parties(self):
        self.ensure_one()
        return self.contributor_id | self.initiator_id

    def _notify(self, body):
        if self.env.context.get('coop_no_notify'):
            return  # наполнение демо — без извещений
        for rec in self:
            self.env['coop.notification'].sudo()._notify(
                rec._parties(), body, record=rec.contribution_id, kind='project')
            rec.sudo().message_post(body=body)

    # ── Действия ─────────────────────────────────────────────────────────

    def _check_state(self, *states):
        for rec in self:
            if rec.state not in states:
                raise UserError(_('Расчёт уже «%s».') % dict(
                    SETTLEMENT_STATES)[rec.state])

    def _check_party(self):
        if self.env.su:
            return
        for rec in self:
            if not (rec.me_contributor or rec.me_project):
                raise UserError(_('Это решают стороны расчёта: вкладчик и '
                                  'проект.'))

    def action_approve(self):
        """Согласиться с расчётом — он утверждается, срок оплаты 30 дней."""
        self._check_state('objection')
        self._check_party()
        for rec in self:
            rec._approve()

    def _approve(self):
        today = fields.Date.context_today(self)
        self.sudo().write({'state': 'approved', 'approved_on': today,
                           'due_date': today + timedelta(days=PAY_DAYS),
                           'deadline': False})
        self._notify(_('Расчёт по возврату утверждён: %s ₽, оплатить в '
                       'течение 30 дней.') % '{:,.0f}'.format(
                           self._final_amount()).replace(',', ' '))

    def action_object(self, amount, reason):
        """Возразить — спор о сумме решает независимая оценка."""
        self.ensure_one()
        self._check_state('objection')
        self._check_party()
        side = 'contributor' if self.me_contributor or self.env.su else 'project'
        self.sudo().write({'state': 'contested', 'objector': side,
                           'claimed_amount': amount,
                           'objection_reason': reason, 'deadline': False})
        self._notify(_('Расчёт оспорен: %(who)s называет %(sum)s ₽. Сумму '
                       'определит независимая оценка, её оплатит проигравшая '
                       'сторона.', who=dict(self._fields['objector'].selection)[side],
                       sum='{:,.0f}'.format(amount).replace(',', ' ')))

    def action_set_appraisal(self, amount, cost=0.0):
        """Итог независимой оценки: сумма к оплате и кто платит за оценку."""
        self.ensure_one()
        self._check_state('contested')
        self._check_party()
        calc_gap = abs(amount - self.amount_due)
        claim_gap = abs(amount - (self.claimed_amount or 0.0))
        objector_lost = claim_gap > calc_gap
        other = 'project' if self.objector == 'contributor' else 'contributor'
        payer = self.objector if objector_lost else other
        self.sudo().write({'appraisal_amount': amount, 'appraisal_cost': cost,
                           'appraisal_payer': payer})
        self._approve()

    def action_mark_paid(self):
        self._check_state('approved')
        if not self.env.su and not all(self.mapped('me_project')):
            raise UserError(_('Оплату отмечает проект.'))
        self.sudo().write({'state': 'paid',
                           'paid_on': fields.Date.context_today(self)})
        self._notify(_('Возврат по снятому вкладу оплачен.'))

    def action_open_objection(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Возразить против расчёта'),
            'res_model': 'coop.project.contribution.settlement.wizard',
            'view_mode': 'form', 'target': 'new',
            'context': {'default_settlement_id': self.id, 'default_mode': 'object',
                        'default_amount': self.amount_due},
        }

    def action_open_appraisal(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Независимая оценка суммы'),
            'res_model': 'coop.project.contribution.settlement.wizard',
            'view_mode': 'form', 'target': 'new',
            'context': {'default_settlement_id': self.id,
                        'default_mode': 'appraisal',
                        'default_amount': self.claimed_amount},
        }

    @api.model
    def _cron_deadlines(self):
        """Молчание 7 дней — согласие с расчётом."""
        today = fields.Date.context_today(self)
        for rec in self.sudo().search([('state', '=', 'objection'),
                                       ('deadline', '<', today)]):
            rec._approve()


class CoopContributionSettlementWizard(models.TransientModel):
    _name = 'coop.project.contribution.settlement.wizard'
    _description = 'Возражение или оценка по расчёту возврата'

    settlement_id = fields.Many2one(
        'coop.project.contribution.settlement', string='Расчёт', required=True)
    mode = fields.Selection([('object', 'Возражение'),
                             ('appraisal', 'Оценка')], required=True)
    currency_id = fields.Many2one(related='settlement_id.currency_id')
    amount_due = fields.Monetary(related='settlement_id.amount_due',
                                 string='По расчёту платформы')
    amount = fields.Monetary(string='Сумма, ₽', currency_field='currency_id')
    cost = fields.Monetary(string='Стоимость оценки, ₽',
                           currency_field='currency_id')
    reason = fields.Text(string='Почему расчёт неверен')

    def action_confirm(self):
        self.ensure_one()
        if self.mode == 'object':
            if not self.reason:
                raise UserError(_('Объясните, почему расчёт неверен.'))
            self.settlement_id.action_object(self.amount, self.reason)
        else:
            self.settlement_id.action_set_appraisal(self.amount, self.cost)
        return {'type': 'ir.actions.act_window_close'}


class CoopContributionDispute(models.Model):
    _inherit = 'coop.project.contribution.dispute'

    has_settlement = fields.Boolean(related='contribution_id.has_settlement')

    def action_open_settlement(self):
        return self.contribution_id.action_open_settlement()


class CoopProjectContribution(models.Model):
    _inherit = 'coop.project.contribution'

    settlement_ids = fields.One2many(
        'coop.project.contribution.settlement', 'contribution_id',
        string='Возврат')
    has_settlement = fields.Boolean(compute='_compute_has_settlement')

    def _compute_has_settlement(self):
        for record in self:
            record.has_settlement = bool(record.sudo().settlement_ids)

    def action_open_settlement(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Возврат снятого вклада'),
            'res_model': 'coop.project.contribution.settlement',
            'res_id': self.sudo().settlement_ids[:1].id,
            'view_mode': 'form', 'target': 'current',
        }
