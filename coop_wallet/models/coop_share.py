# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

# Сбережения в КПК — не пай, а долг кооператива перед членом по договору
# передачи личных сбережений (решение 512): в размер пая не входят.
SAVINGS_KINDS = ('savings_in', 'savings_interest', 'savings_out')
# Пай за помещение — у жилищных и гаражных кооперативов: квартира или
# бокс переходят в собственность после полной выплаты пая.
PREMISES_FORMS = ('zhsk', 'zhk', 'gsk')


class CoopShareAccount(models.Model):
    """Паевой счёт в одном кооперативе.

    Паевой счёт — не кошелёк: пай нельзя потратить внутри платформы. Он
    показывает долю участника в кооперативе — сколько внесено, что
    начислено по итогам работы и что выплачено на руки.

    Счёт свой в каждом кооперативе, и это не техническая подробность: у
    каждого свой устав, свои правила начисления и свой порядок возврата
    пая при выходе. Сводить их в одну сумму можно только справочно —
    вынуть её одним действием нельзя.

    Счёт не прячется при выходе из кооператива. По уставам пай
    возвращается в течение года после утверждения годового отчёта: экран
    нужен ровно тогда, когда членство уже закончилось.
    """
    _name = 'coop.share.account'
    _description = 'Паевой счёт'
    _inherit = ['mail.thread']
    _order = 'state, id'
    _rec_name = 'display_name'

    wallet_id = fields.Many2one(
        'coop.wallet', string='Кошелёк', required=True, index=True,
        ondelete='cascade')
    partner_id = fields.Many2one(
        related='wallet_id.partner_id', store=True, index=True, string='Пайщик')
    cooperative_id = fields.Many2one(
        'res.partner', string='Кооператив', required=True, index=True,
        ondelete='restrict', domain=[('is_company', '=', True)])
    membership_id = fields.Many2one(
        'coop.membership', string='Членство', index=True,
        help='Пай существует, пока есть членство: счёт без него — запись '
             'ни о чём.')
    display_name = fields.Char(compute='_compute_display_name', store=True)

    joined_on = fields.Date(string='Пайщик с')
    currency_id = fields.Many2one(related='wallet_id.currency_id', store=True)

    move_ids = fields.One2many('coop.share.move', 'account_id', string='Движения')

    # Четыре величины из макета. Считаются по виду операции, а не
    # хранятся: текущий пай — их сумма, и вторая копия разошлась бы с
    # историей при первой же правке.
    contributed = fields.Monetary(
        string='Паевые взносы', currency_field='currency_id',
        compute='_compute_totals', store=True)
    accrued = fields.Monetary(
        string='Начислено', currency_field='currency_id',
        compute='_compute_totals', store=True)
    paid_out = fields.Monetary(
        string='Выплачено на руки', currency_field='currency_id',
        compute='_compute_totals', store=True)
    balance = fields.Monetary(
        string='Текущий пай', currency_field='currency_id',
        compute='_compute_totals', store=True)
    # Вступительный взнос — не пай (решение 427, владелец 28.09.2026: «да
    # убрать вступительный из пая, он невозвратный»). В учёте это целевое
    # поступление (счёт 86), а не паевой фонд: при выходе не возвращается.
    # Раньше входил и в «Паевые взносы», и в «Текущий пай» — пай и сумма к
    # возврату были завышены.
    entry_fee = fields.Monetary(
        string='Вступительный взнос', currency_field='currency_id',
        compute='_compute_totals', store=True,
        help='Невозвратный: в пай не входит и при выходе не возвращается.')
    savings = fields.Monetary(
        string='Сбережения', currency_field='currency_id',
        compute='_compute_totals', store=True,
        help='Личные сбережения, переданные кредитному кооперативу по '
             'договору. Это долг кооператива перед вами, а не пай.')

    state = fields.Selection([
        ('open', 'Действующий'),
        ('closing', 'К возврату'),
        ('closed', 'Возвращён'),
    ], string='Состояние', default='open', required=True, index=True,
        tracking=True,
        help='«К возврату» — членство прекращается, а пай ещё не выплачен. '
             'Именно в этом состоянии счёт нужнее всего.')

    # Правило начисления берётся из устава кооператива, а не из настроек
    # платформы. У трёх кооперативов в макете три разные механики — по
    # труду, по обороту через кооператив и по размеру вклада, — и это не
    # разнообразие ради разнообразия, а разные виды кооперации.
    charter_note = fields.Text(
        string='Правило устава',
        help='Как в этом кооперативе начисляется выплата и как возвращается '
             'пай при выходе.')

    _one_per_coop = models.Constraint(
        'unique(wallet_id, cooperative_id)',
        'Паевой счёт в этом кооперативе уже есть.',
    )

    @api.depends('cooperative_id', 'partner_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = record.cooperative_id.display_name or ''

    @api.depends('move_ids.amount', 'move_ids.kind', 'move_ids.state')
    def _compute_totals(self):
        for record in self:
            done = record.move_ids.filtered(lambda m: m.state == 'confirmed')
            record.savings = sum(done.filtered(
                lambda m: m.kind in SAVINGS_KINDS).mapped('amount'))
            confirmed = done.filtered(lambda m: m.kind not in SAVINGS_KINDS)
            record.entry_fee = sum(confirmed.filtered(
                lambda m: m.kind == 'entry').mapped('amount'))
            record.contributed = sum(confirmed.filtered(
                lambda m: m.kind in ('share', 'extra', 'in_kind')).mapped('amount'))
            record.accrued = sum(confirmed.filtered(
                lambda m: m.kind == 'accrual').mapped('amount'))
            record.paid_out = -sum(confirmed.filtered(
                lambda m: m.kind in ('payout', 'return')).mapped('amount'))
            record.balance = sum(confirmed.filtered(
                lambda m: m.kind != 'entry').mapped('amount'))

    # Задолженность и приращённый пай «позже» не хранятся: размер
    # обязательного взноса лежит у кооператива (`coop_orgs`) и меняется
    # решением общего собрания — сохранённая копия устарела бы молча.
    share_due = fields.Monetary(
        string='Задолженность по обязательному паю', currency_field='currency_id',
        compute='_compute_exit',
        help='Обязательный паевой взнос кооператива минус проведённые '
             'взносы в обязательный пай. Ноль — внесено полностью или '
             'размер задан только уставом.')
    exit_later = fields.Monetary(
        string='Из них позже', currency_field='currency_id',
        compute='_compute_exit',
        help='Приращённый пай, который кооператив гасит не раньше даты '
             'из решения общего собрания.')

    @api.depends('move_ids.amount', 'move_ids.state', 'move_ids.share_kind',
                 'move_ids.redeem_from', 'state', 'cooperative_id')
    def _compute_exit(self):
        today = fields.Date.context_today(self)
        for record in self:
            done = record.move_ids.filtered(lambda m: m.state == 'confirmed')
            coop = record.cooperative_id
            minimum = coop.coop_min_share_fee if 'coop_min_share_fee' in coop._fields else 0.0
            main = sum(done.filtered(
                lambda m: m.share_kind == 'main' and m.kind in ('share', 'in_kind')
            ).mapped('amount'))
            due = (minimum or 0.0) - main
            record.share_due = due if record.state == 'open' and due > 0.005 else 0.0
            record.exit_later = sum(done.filtered(
                lambda m: m.share_kind == 'increment' and m.redeem_from
                and m.redeem_from > today).mapped('amount'))

    def _request_move(self, title, kind, basis, amount=0.0, share_kind=False):
        self.ensure_one()
        if self.state != 'open':
            raise UserError(_('Счёт закрывается — новые взносы не принимаются.'))
        context = {
            'default_account_id': self.id,
            'default_kind': kind,
            'default_state': 'requested',
            'default_basis': basis,
            'default_name': title,
        }
        if amount:
            context['default_amount'] = amount
        if share_kind:
            context['default_share_kind'] = share_kind
        return {
            'type': 'ir.actions.act_window',
            'name': title,
            'res_model': 'coop.share.move',
            'view_mode': 'form',
            'target': 'new',
            'context': context,
        }

    def action_request_extra(self):
        """Довзнос — дополнительный паевой взнос. Как и выплата, это
        заявление: в пай входит после проведения кооперативом."""
        return self._request_move(
            _('Дополнительный паевой взнос'), 'extra', _('Заявление участника'))

    def action_pay_due(self):
        """Погасить задолженность по обязательному паю — на всю сумму."""
        self.ensure_one()
        if not self.share_due:
            raise UserError(_('Задолженности по обязательному паю нет.'))
        return self._request_move(
            _('Доплата обязательного пая'), 'share', _('Заявление участника'),
            amount=self.share_due, share_kind='main')

    def action_request_payout(self):
        """Подать заявление на выплату.

        Заявление — не сама выплата: её решает орган управления по уставу.
        Кнопка заводит движение в состоянии «заявлено», и оно не входит в
        пай, пока решение не принято.
        """
        self.ensure_one()
        self.partner_id.coop_require_level('identity', _('подать заявление на выплату'))
        if self.state == 'closed':
            raise UserError(_('Пай уже возвращён — заявлять не о чем.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Заявление на выплату'),
            'res_model': 'coop.share.move',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_account_id': self.id,
                'default_kind': 'payout',
                'default_state': 'requested',
                'default_basis': _('Заявление участника'),
            },
        }


class CoopShareMove(models.Model):
    """Движение по паевому счёту.

    У каждого движения есть основание, и это не формальность: размер пая
    меняется решением органа управления. Запись без ссылки на решение не
    значит ничего, и обнаружится это ровно тогда, когда пайщик придёт за
    возвратом пая.

    Взноса трудом не бывает: пай — имущественный взнос. Труд участника
    учитывается отдельно и влияет на начисление по итогам работы, а не на
    размер пая.
    """
    _name = 'coop.share.move'
    _description = 'Движение по паевому счёту'
    _inherit = ['mail.thread']
    _order = 'date, id'

    account_id = fields.Many2one(
        'coop.share.account', string='Паевой счёт', required=True, index=True,
        ondelete='cascade')
    date = fields.Date(
        string='Дата', required=True, default=fields.Date.context_today, index=True)
    name = fields.Char(string='Операция', required=True)

    kind = fields.Selection([
        ('entry', 'Вступительный взнос (не входит в пай)'),
        ('share', 'Паевой взнос'),
        ('extra', 'Дополнительный паевой взнос'),
        ('in_kind', 'Взнос имуществом'),
        ('accrual', 'Начисление по итогам работы'),
        ('payout', 'Выплата на руки'),
        ('return', 'Возврат пая при выходе'),
        ('savings_in', 'Передача личных сбережений'),
        ('savings_interest', 'Компенсация за сбережения'),
        ('savings_out', 'Возврат сбережений'),
    ], string='Вид', required=True, default='share', index=True)

    # Решение 512: в портфеле — строки по видам пая с фактом начислений.
    share_kind = fields.Selection([
        ('main', 'Обязательный пай'),
        ('extra', 'Дополнительный пай'),
        ('increment', 'Приращённый пай'),
        ('premises', 'Пай за помещение'),
        ('savings', 'Сбережения в КПК'),
    ], string='Вид пая', compute='_compute_share_kind', store=True, readonly=False,
        precompute=True, index=True,
        help='К какому паю относится движение. Начисление по '
             'дополнительному паю — дивиденды по нему; приращённый пай — '
             'начисление, оставленное в паевом фонде до срока погашения.')
    redeem_from = fields.Date(
        string='Гасится с',
        help='Для приращённого пая: с какой даты кооператив его выплачивает '
             '(по решению общего собрания).')

    amount = fields.Monetary(
        string='Сумма', currency_field='currency_id', required=True,
        help='Плюс — пай вырос, минус — уменьшился.')
    currency_id = fields.Many2one(related='account_id.currency_id', store=True)

    basis = fields.Char(
        string='Основание', required=True,
        help='Протокол общего собрания № 4, решение правления, заявление '
             'участника.')
    valuation_basis = fields.Char(
        string='Основание оценки',
        help='Для взноса имуществом: чем подтверждена его стоимость. Без '
             'этого доля вносящего берётся с его слов.')

    state = fields.Selection([
        ('requested', 'Заявлено'),
        ('confirmed', 'Проведено'),
        ('declined', 'Отклонено'),
    ], string='Состояние', default='confirmed', required=True, index=True,
        tracking=True)

    balance_after = fields.Monetary(
        string='Пай после операции', currency_field='currency_id',
        compute='_compute_balance_after',
        help='Считается по порядку дат. Хранить отдельно нельзя: '
             'вставленная задним числом операция сдвинет весь столбец.')

    @api.depends('kind', 'account_id.cooperative_id.coop_legal_form_id')
    def _compute_share_kind(self):
        for record in self:
            if record.kind in SAVINGS_KINDS:
                record.share_kind = 'savings'
            elif record.share_kind == 'increment':
                # Приращённым пай делает решение собрания — его не угадать.
                continue
            elif record.kind == 'extra':
                record.share_kind = 'extra'
            elif record.account_id.cooperative_id.coop_legal_form_id.code in PREMISES_FORMS:
                record.share_kind = 'premises'
            else:
                record.share_kind = 'main'

    _amount_not_zero = models.Constraint(
        'check(amount != 0)',
        'Движение на ноль не имеет смысла.',
    )

    @api.depends('account_id.move_ids.amount', 'date', 'state')
    def _compute_balance_after(self):
        for record in self:
            if not record.account_id:
                record.balance_after = 0
                continue
            # Вступительный взнос в пай не входит (решение 427).
            earlier = record.account_id.move_ids.filtered(
                lambda m: m.state == 'confirmed' and m.kind != 'entry'
                and (m.kind in SAVINGS_KINDS) == (record.kind in SAVINGS_KINDS)
                and (m.date or fields.Date.today(), m.id)
                <= (record.date or fields.Date.today(), record.id))
            record.balance_after = sum(earlier.mapped('amount'))

    @api.constrains('kind', 'valuation_basis', 'state')
    def _check_in_kind(self):
        for record in self:
            if record.kind == 'in_kind' and record.state == 'confirmed' \
                    and not record.valuation_basis:
                raise ValidationError(_(
                    'У взноса имуществом должно быть указано основание '
                    'оценки. Иначе доля вносящего берётся с его слов, а её '
                    'оплачивают все остальные размытием своих долей.'))

    def action_confirm(self):
        self.write({'state': 'confirmed'})
        return True

    def action_decline(self):
        self.write({'state': 'declined'})
        return True

    def unlink(self):
        confirmed = self.filtered(lambda m: m.state == 'confirmed')
        if confirmed:
            raise UserError(_(
                'Проведённое движение по паю не удаляется: это история '
                'членских отношений. Ошибку исправляют встречным движением '
                'с указанием основания.'))
        return super().unlink()
