# -*- coding: utf-8 -*-
"""Возврат снятых вкладов (решение 712, задача № 501) — наполнение.

Снятых по спору вкладов в демо было семь. Доводим до ~125: на принятых
вкладах проектов, где есть хотя бы три вкладчика, заводим закрытый спор
с исходом «вклад снят» (голоса, медиана 0) и по каждому — расчёт
возврата. Все исходы (возвращена, с повреждением, утрачена, потреблена,
в результате, деньги, труд), все этапы (на возражении, оспаривается,
утверждён, просрочен, оплачен), выплаты по доле рублями и токенами,
улучшения, долг вкладчика между коммерческими организациями. Часть — с
участием dashkevich.

Повторный запуск ничего не дублирует: при ста и более расчётах выходит.
"""
import random
from datetime import timedelta

from odoo import fields

TARGET = 125

STATES = (['objection'] * 28 + ['contested'] * 17 + ['contested_appraised'] * 8
          + ['approved'] * 24 + ['overdue'] * 10 + ['paid'] * 38)

OUTCOME_BY_KIND = {
    'resource': ['returned'] * 5 + ['damaged'] * 3 + ['lost'] * 2 + ['embedded'],
    'space': ['returned'] * 6 + ['damaged'] * 2,
    'material': ['consumed'] * 4 + ['returned'] * 2 + ['embedded'] * 2,
    'knowledge': ['embedded'] * 3 + ['returned'] * 2,
    'intangible': ['embedded', 'returned'],
    'money': ['money'],
    'labour': ['labour'],
}

SPACE_RECEIVED = ['отделка чистовая, без замечаний', 'после косметического ремонта',
                  'стены и пол в порядке, ключи — 2 комплекта']
SPACE_RETURNED = ['возвращено без замечаний', 'следы мебели на полу, норма',
                  'повреждена дверь, нужен ремонт', 'протечка после аварии в системе']
RECEIVED = ['исправна, комплект полный', 'исправна, следы эксплуатации',
            'новая, в упаковке', 'рабочее состояние, царапины на корпусе',
            'после ТО, документы приложены', 'чистое, без замечаний']
RETURNED = ['исправна, нормальный износ', 'возвращена без замечаний',
            'сколы на корпусе, работает', 'требуется замена узла',
            'не включается, нужен ремонт', 'износ шин сверх нормы']
OBJECTIONS = [
    'Ставка аренды завышена: три объявления в городе — от 9 до 11 тысяч в месяц.',
    'Срок посчитан до сегодняшнего дня, хотя вещь готова к возврату с прошлого месяца.',
    'Повреждение было при приёме — в акте это отмечено.',
    'Выплаты по доле за время спора не учтены полностью.',
    'Стоимость вещи взята по оценке до спора, а рынок с тех пор упал.',
    'Работа принята не вся: часть переделывали своими силами.',
]
ANALOGS = [
    'avito.ru — 3 объявления аренды, медиана 12 000 ₽/мес.',
    'Каталог платформы: 4 аналога продажи, медиана по дате передачи.',
    'Отчёт оценщика приложен, аналоги — в приложении 2.',
    'Каталог платформы: 5 аналогов аренды, медиана 7 500 ₽/мес.',
]


def _removed_disputes(env):
    return env['coop.project.contribution.dispute'].sudo().search(
        [('outcome', '=', 'removed')])


def _make_removed(env, rnd, need, dash):
    """Закрытые споры «вклад снят» на принятых вкладах."""
    Dispute = env['coop.project.contribution.dispute'].sudo().with_context(
        mail_create_nolog=True, tracking_disable=True, mail_notrack=True)
    Vote = env['coop.project.contribution.dispute.vote'].sudo()
    candidates = env['coop.project.contribution'].sudo().search(
        [('state', '=', 'accepted'), ('value', '>', 0),
         ('dispute_ids', '=', False)], order='id')
    by_project = {}
    for c in candidates:
        by_project.setdefault(c.project_id.id, []).append(c)
    pool = []
    for contributions in by_project.values():
        if len({c.partner_id.id for c in contributions}) >= 4:
            # Не больше двух снятых на проект: доли остальных не рушим.
            pool.extend(rnd.sample(contributions, min(2, len(contributions))))
    rnd.shuffle(pool)
    mine = [c for c in pool if c.partner_id == dash][:4]
    pool = mine + [c for c in pool if c not in mine]
    # Виды вклада — вперемешку, но с упором на вещи: о них решение 712.
    weight = {'resource': 4, 'space': 3, 'material': 3, 'knowledge': 2,
              'money': 1, 'labour': 2}
    pool.sort(key=lambda c: -rnd.random() * weight.get(c.kind, 1))
    if mine:
        pool = mine + [c for c in pool if c not in mine]
    today = fields.Date.context_today(Dispute)
    made = Dispute.browse()
    for contribution in pool[:need]:
        project = contribution.project_id
        voters = project.contribution_ids.filtered(
            lambda c: c.state == 'accepted').mapped('partner_id')
        others = voters - contribution.partner_id
        if not others:
            continue
        challenger = dash if dash in others and rnd.random() < 0.15 \
            else rnd.choice(others)
        old = contribution.value
        dispute = Dispute.create({
            'contribution_id': contribution.id,
            'challenger_id': challenger.id,
            'reason': 'Вклад не нужен проекту в заявленном виде — оценка не '
                      'отражает того, что проект получил.',
            'old_value': old, 'proposed_value': 0, 'state': 'closed',
            'deadline': False,
        })
        for partner in rnd.sample(list(voters), min(len(voters), rnd.randint(3, 6))):
            value = old if partner == contribution.partner_id else (
                0 if rnd.random() < 0.75 else round(old * 0.2, -2))
            Vote.create({'dispute_id': dispute.id, 'partner_id': partner.id,
                         'value': value, 'weight': dispute._weight_of(partner)})
        appraisal = rnd.random() < 0.3
        dispute.write({
            'outcome': 'removed', 'result_value': 0.0, 'median_value': 0.0,
            'appraisal_value': round(old * rnd.uniform(0.8, 1.1), -2)
            if appraisal else 0.0,
        })
        contribution.write({'state': 'declined'})
        made |= dispute
    return made


def load_settlements(env):
    Settlement = env['coop.project.contribution.settlement'].sudo().with_context(
        mail_create_nolog=True, tracking_disable=True, mail_notrack=True,
        coop_no_notify=True)
    if Settlement.search_count([]) >= 100:
        return 0
    rnd = random.Random(501)
    today = fields.Date.context_today(Settlement)
    dash = env['res.users'].sudo().search([('login', '=', 'dashkevich')]).partner_id

    disputes = _removed_disputes(env)
    if len(disputes) < TARGET:
        disputes |= _make_removed(env, rnd, TARGET - len(disputes), dash)

    plan = list(STATES)
    rnd.shuffle(plan)
    made = 0
    for index, dispute in enumerate(disputes.sorted('id')):
        rec = Settlement._coop_open_for(
            dispute, dispute.old_value or dispute.contribution_id.value)
        if not rec:
            continue
        made += 1
        kind = rec.kind or 'resource'
        old = dispute.old_value or rec.base_value
        received = rec.contribution_id.accepted_on or (
            today - timedelta(days=rnd.randint(60, 420)))
        if received > today - timedelta(days=30):
            received = today - timedelta(days=rnd.randint(30, 200))
        outcome = rnd.choice(OUTCOME_BY_KIND.get(kind, ['returned']))
        vals = {
            'outcome': outcome,
            'received_on': received,
            'received_note': rnd.choice(
                SPACE_RECEIVED if kind == 'space' else RECEIVED),
            'analogs_note': rnd.choice(ANALOGS) if rnd.random() < 0.6 else False,
        }
        if outcome in ('returned', 'damaged') and rnd.random() < 0.75:
            vals['returned_on'] = min(
                today, received + timedelta(days=rnd.randint(25, 300)))
            vals['returned_note'] = rnd.choice(
                SPACE_RETURNED if kind == 'space' else RETURNED)
        if outcome == 'damaged':
            vals['damage_amount'] = round(old * rnd.uniform(0.04, 0.25), -2)
        if outcome == 'labour':
            vals['accepted_work'] = round(old * rnd.choice([0, 0.3, 0.5, 0.7, 1.0]), -2)
        if kind == 'space' and outcome in ('returned', 'damaged'):
            # Помещения в демо оценены арендой: ставка — по аналогам аренды.
            vals.update(rent_source='market',
                        rent_rate_set=round(old * rnd.uniform(0.3, 0.6), -2))
        elif outcome in ('returned', 'damaged', 'lost'):
            roll = rnd.random()
            if roll < 0.35:
                vals.update(rent_source='market',
                            rent_rate_set=round(old * rnd.uniform(0.02, 0.06), -2))
        if rec.base_source != 'appraisal' and rnd.random() < 0.3:
            vals.update(base_source='market',
                        base_value=round(old * rnd.uniform(0.7, 1.2), -2))
        if rnd.random() < 0.4:
            vals['paid_rub'] = round(old * rnd.uniform(0.01, 0.12), -2)
        if rnd.random() < 0.25:
            vals['paid_tokens'] = round(old * rnd.uniform(0.005, 0.05))
        if rnd.random() < 0.12 and outcome in ('returned', 'damaged'):
            vals.update(improvements_amount=round(old * rnd.uniform(0.05, 0.2), -2),
                        improvements_separable=rnd.random() < 0.5,
                        improvements_consent=rnd.random() < 0.4)
        # Долг вкладчика: коммерческие стороны, выплаты по доле больше расчёта.
        if (rec.project_id.kind == 'commercial' and rec.contributor_id.is_company
                and rec.initiator_id.is_company and rnd.random() < 0.5):
            vals['paid_rub'] = round(old * rnd.uniform(0.6, 1.3), -2)
        rec.write(vals)

        state = plan[index % len(plan)]
        created = received + timedelta(days=rnd.randint(20, 90))
        if created > today:
            created = today - timedelta(days=rnd.randint(1, 6))
        if state == 'objection':
            rec.write({'deadline': today + timedelta(days=rnd.randint(1, 7))})
            continue
        if state.startswith('contested'):
            objector = 'contributor' if rnd.random() < 0.6 else 'project'
            factor = rnd.uniform(1.2, 1.8) if objector == 'contributor' \
                else rnd.uniform(0.4, 0.8)
            rec.write({'state': 'contested', 'deadline': False,
                       'objector': objector,
                       'claimed_amount': round(rec.amount_due * factor, -2),
                       'objection_reason': rnd.choice(OBJECTIONS)})
            if state == 'contested_appraised':
                # Оценку не заказывают дороже самого спора: 3–8 % суммы,
                # от полутора до двадцати пяти тысяч.
                cost = min(25000, max(1500, round(
                    rec.amount_due * rnd.uniform(0.03, 0.08), -2)))
                rec.action_set_appraisal(
                    round(rec.amount_due * rnd.uniform(0.85, 1.4), -2), cost)
                approved = today - timedelta(days=rnd.randint(1, 20))
                rec.write({'approved_on': approved,
                           'due_date': approved + timedelta(days=30)})
            continue
        if state == 'overdue':
            approved = today - timedelta(days=rnd.randint(31, 75))
        elif state == 'approved':
            approved = today - timedelta(days=rnd.randint(1, 29))
        else:
            approved = today - timedelta(days=rnd.randint(1, 180))
        rec.write({'state': 'approved', 'deadline': False,
                   'approved_on': approved,
                   'due_date': approved + timedelta(days=30),
                   'pay_method': rnd.choice(['rub'] * 5 + ['offset', 'tokens'])})
        if state == 'paid':
            rec.write({'state': 'paid',
                       'paid_on': min(today, approved + timedelta(
                           days=rnd.randint(2, 29)))})
    return made
