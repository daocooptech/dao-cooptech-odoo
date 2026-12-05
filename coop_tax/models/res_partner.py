# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Решение 513 (владелец 26.10.2026: «Выбирает каждый узел»). Агент —
    # кооператив, и штраф за неудержание (20 %, п. 1 ст. 123 НК) платит
    # он, поэтому и выбор его. По умолчанию — позиция Минфина (письмо
    # 30.10.2020 № 03-04-05/94934): вся стоимость пая — доход.
    coop_ndfl_share_base = fields.Selection([
        ('full', 'Со всей суммы пая'),
        ('excess', 'Только сверх внесённого'),
    ], string='НДФЛ при возврате пая', default='full', required=True,
        help='Со всей суммы — как велит Минфин, кооператив защищён его '
             'письмом. Только сверх внесённого — пайщик получает больше, '
             'но кооператив рискует штрафом 20 % от недоудержанного и пени.')

    # Ставка по соглашению об избежании двойного налогообложения (К1).
    # Пусто — нерезиденту 30 % (п. 3 ст. 224 НК).
    coop_tax_treaty_rate = fields.Float(
        string='Ставка НДФЛ по соглашению, %', digits=(5, 2),
        help='Для налогового нерезидента из страны, с которой у России '
             'действует соглашение об избежании двойного налогообложения: '
             'ставка из соглашения при подтверждённом резидентстве. Пусто — '
             '30 %.')

    # Решение 517 (владелец 26.10.2026: «Выбирает узел»). П. 2 ст. 24
    # 3085-1 ограничивает выплаты 20 % «от доходов», не определяя их. По
    # умолчанию — осторожная база: чистая прибыль.
    coop_payout_limit_base = fields.Selection([
        ('net_profit', 'Чистая прибыль предпринимательской части'),
        ('income_after_taxes', 'Доходы после обязательных платежей'),
    ], string='База лимита кооперативных выплат', default='net_profit', required=True,
        help='От чего считать потолок 20 %. Чистая прибыль — потолок ниже, '
             'оспорить решение собрания труднее. Доходы после обязательных '
             'платежей — буквально по закону, потолок выше, но выплатить '
             'больше нераспределённой прибыли после фондов всё равно нельзя.')

    # Решение 514 (владелец 26.10.2026: «Каждый кооператив решает сам»).
    # Членов артели нет в п. 1 ст. 5 125-ФЗ, но ст. 19 41-ФЗ даёт им
    # социальное страхование наравне с наёмными.
    coop_injury_insurance = fields.Boolean(
        string='Взносы на травматизм с выплат членам',
        help='Платить ли взносы на страхование от несчастных случаев с '
             'выплат членам за трудовое участие. Не платя, кооператив '
             'рискует недоимкой и пенями, если СФР признает это '
             'страхование обязательным.')
    coop_injury_rate = fields.Float(
        string='Тариф по классу риска, %', digits=(5, 2), default=0.2,
        help='От 0,2 до 8,5 % — по классу профессионального риска '
             'основного вида деятельности.')
    coop_tax_sme = fields.Boolean(
        string='МСП из перечня — пониженный тариф взносов',
        help='П. 2.4 ст. 427 НК: 15 % с части выплат сверх 1,5 МРОТ в месяц, '
             'если кооператив в реестре МСП и основной вид деятельности — '
             'из перечня.')

    # Решение 542 (владелец 26.10.2026: «Настраиваемое правило»). Устав
    # говорит, по чему делится прибыль между членами — по труду, по
    # обороту с кооперативом, по паям или смесью; кооператив переносит
    # это сюда числами, а платформа сама раскладывает сумму года по
    # членам (решение 703). Текст пункта устава — рядом, чтобы член видел
    # не только числа, но и то, откуда они.
    coop_rule_pct_labor = fields.Float(
        string='По труду, %', digits=(5, 2),
        help='Доля суммы к распределению пропорционально часам личного '
             'трудового участия.')
    coop_rule_pct_turnover = fields.Float(
        string='По обороту, %', digits=(5, 2),
        help='Пропорционально покупкам, услугам и поставкам члена через '
             'кооператив за год.')
    coop_rule_pct_share = fields.Float(
        string='По паям, %', digits=(5, 2),
        help='Пропорционально паевым взносам на конец года. У '
             'производственного кооператива — не больше 50 % (ст. 12 '
             'закона 41-ФЗ).')
    coop_rule_charter = fields.Html(
        string='Пункт устава о распределении', sanitize=True,
        help='Текст пункта устава, из которого взяты доли.')
    coop_rule_set = fields.Boolean(
        string='Правило задано', compute='_compute_coop_rule')
    coop_rule_summary = fields.Char(
        string='Правило', compute='_compute_coop_rule')

    @api.depends('coop_rule_pct_labor', 'coop_rule_pct_turnover', 'coop_rule_pct_share')
    def _compute_coop_rule(self):
        for partner in self:
            parts = [(label, pct) for label, pct in (
                ('по труду', partner.coop_rule_pct_labor),
                ('по обороту', partner.coop_rule_pct_turnover),
                ('по паям', partner.coop_rule_pct_share)) if pct]
            partner.coop_rule_set = bool(parts)
            partner.coop_rule_summary = ' · '.join(
                '%s %s %%' % (label, ('%g' % pct).replace('.', ','))
                for label, pct in parts) if parts else 'Не задано'

    @api.constrains('coop_rule_pct_labor', 'coop_rule_pct_turnover', 'coop_rule_pct_share')
    def _check_coop_rule(self):
        for partner in self:
            pcts = (partner.coop_rule_pct_labor, partner.coop_rule_pct_turnover,
                    partner.coop_rule_pct_share)
            if any(p < 0 or p > 100 for p in pcts):
                raise ValidationError(_('Доля базы — от 0 до 100 %.'))
            if any(pcts) and abs(sum(pcts) - 100) > 0.005:
                raise ValidationError(_(
                    'Доли по труду, обороту и паям вместе должны дать 100 %%. '
                    'Сейчас — %s %%.') % ('%g' % sum(pcts)).replace('.', ','))
            if partner.coop_cooperative_kind == 'production' \
                    and partner.coop_rule_pct_share > 50 + 0.005:
                raise ValidationError(_(
                    'У производственного кооператива по паям распределяют не '
                    'больше 50 %% прибыли, подлежащей распределению (ст. 12 '
                    'закона 41-ФЗ).'))

    def _coop_rule_values(self):
        """Доли года по правилу устава; пусто — правила нет."""
        self.ensure_one()
        if not self.coop_rule_set:
            return {}
        return {'pct_labor': self.coop_rule_pct_labor,
                'pct_turnover': self.coop_rule_pct_turnover,
                'pct_share': self.coop_rule_pct_share}

    @api.constrains('coop_injury_insurance', 'coop_injury_rate')
    def _check_coop_injury_rate(self):
        for partner in self.filtered('coop_injury_insurance'):
            if not 0.2 <= partner.coop_injury_rate <= 8.5:
                raise ValidationError(_(
                    'Тариф на травматизм — от 0,2 до 8,5 % по классу '
                    'профессионального риска.'))
