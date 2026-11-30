# -*- coding: utf-8 -*-
"""Споры об оценке вкладов (решение 710, задача № 499) — наполнение.

Около ста двадцати споров по проектам, где у вклада есть хотя бы два
других вкладчика: все этапы (переговоры, голосование, итог, независимая
оценка) и все исходы (договорились, по медиане, по оценке, вклад снят,
оценка оставлена, спор снят). Часть — с участием dashkevich: он и
оспаривает, и защищает свои вклады, чтобы раздел был виден под ним.

Повторный запуск ничего не дублирует: при ста и более спорах выходит.
"""
import random
from datetime import timedelta

from odoo import fields

PLAN = (
    [('talks', None)] * 15 + [('voting', None)] * 20 + [('decided', None)] * 10
    + [('appraisal', None)] * 5 + [('appraisal', 'submitted')] * 5
    + [('closed', 'agreed')] * 15 + [('closed', 'median')] * 15
    + [('closed', 'appraisal')] * 8 + [('closed', 'removed')] * 7
    + [('closed', 'kept')] * 10 + [('withdrawn', 'withdrawn')] * 10
)

REASONS = [
    'Аренда такой техники на срок проекта стоит заметно дешевле — смотрел три объявления.',
    'Часы работы посчитаны с запасом: по факту смен было меньше.',
    'Материалы б/у, а оценены как новые.',
    'Помещение доступно только по выходным, а оценено как полная аренда.',
    'Документация уже была в открытом доступе — её ценность ниже заявленной.',
    'Цена за единицу выше рыночной примерно вдвое.',
    'Часть оборудования требует ремонта перед использованием.',
    'Оценка сделана по розничной цене, хотя закупка шла оптом.',
    'Знания полезны, но проекту нужна лишь малая их часть.',
    'Транспортные расходы включены дважды.',
]


def _voters(project):
    return project.contribution_ids.filtered(
        lambda c: c.state == 'accepted').mapped('partner_id')


def load_disputes(env):
    Dispute = env['coop.project.contribution.dispute'].sudo().with_context(
        mail_create_nolog=True, tracking_disable=True, mail_notrack=True)
    if Dispute.search_count([]) >= 100:
        return 0
    rnd = random.Random(499)
    today = fields.Date.context_today(Dispute)
    dash = env['res.users'].sudo().search([('login', '=', 'dashkevich')]).partner_id

    candidates = env['coop.project.contribution'].sudo().search(
        [('state', '=', 'accepted'), ('in_dispute', '=', False),
         ('value', '>', 0)], order='id')
    by_project = {}
    for c in candidates:
        by_project.setdefault(c.project_id.id, []).append(c)
    pool = []
    for project_id, contributions in by_project.items():
        if len({c.partner_id.id for c in contributions}) < 3:
            continue
        pool.extend(contributions)
    rnd.shuffle(pool)
    # dashkevich — сперва его вклады и вклады в проекты, где он вкладчик.
    mine = [c for c in pool if c.partner_id == dash][:5]
    beside = [c for c in pool if c.partner_id != dash
              and dash in _voters(c.project_id)][:5]
    rest = [c for c in pool if c not in mine and c not in beside]
    chosen, used = [], set()
    for c in mine + beside + rest:
        if c.id in used or len(chosen) >= len(PLAN):
            continue
        used.add(c.id)
        chosen.append(c)

    plan = list(PLAN)
    rnd.shuffle(plan)
    made = 0
    for index, (contribution, (state, outcome)) in enumerate(zip(chosen, plan)):
        project = contribution.project_id
        voters = _voters(project)
        others = voters - contribution.partner_id
        if not others:
            continue
        challenger = dash if (dash in others and index < 10
                              and contribution.partner_id != dash) \
            else rnd.choice(others)
        old = contribution.value
        proposed = round(old * rnd.choice([0, 0.3, 0.5, 0.6, 0.7, 0.8]), -2)
        vals = {
            'contribution_id': contribution.id,
            'challenger_id': challenger.id,
            'reason': rnd.choice(REASONS),
            'old_value': old,
            'proposed_value': proposed,
            'state': state,
            'deadline': today + timedelta(days=rnd.randint(1, 7))
            if state not in ('closed', 'withdrawn') else False,
        }
        dispute = Dispute.create(vals)
        made += 1
        if state in ('voting', 'decided', 'appraisal') or outcome in (
                'median', 'appraisal', 'removed', 'kept'):
            sample = rnd.sample(list(voters), min(len(voters), rnd.randint(2, 6)))
            for partner in sample:
                if outcome == 'removed':
                    value = 0 if rnd.random() < 0.7 else round(old * 0.2, -2)
                elif partner == contribution.partner_id:
                    value = old
                else:
                    value = round(old * rnd.uniform(0.4, 1.05), -2)
                env['coop.project.contribution.dispute.vote'].sudo().create({
                    'dispute_id': dispute.id, 'partner_id': partner.id,
                    'value': value, 'weight': dispute._weight_of(partner)})
            from odoo.addons.coop_projects.models.coop_contribution_dispute \
                import weighted_median
            median = weighted_median(
                [(v.value, v.weight) for v in dispute.vote_ids]) or 0.0
            if state != 'voting':
                dispute.median_value = median
        if state == 'appraisal' and outcome == 'submitted':
            dispute.appraisal_value = round(old * rnd.uniform(0.7, 0.95), -2)
        if state == 'closed':
            if outcome == 'agreed':
                result = proposed or round(old * 0.7, -2)
            elif outcome == 'median':
                result = dispute.median_value or round(old * 0.75, -2)
            elif outcome == 'appraisal':
                result = round(old * rnd.uniform(0.7, 0.95), -2)
                dispute.appraisal_value = result
            elif outcome == 'removed':
                result = 0.0
            else:
                result = old
            dispute.write({'outcome': outcome, 'result_value': result})
            if outcome == 'removed':
                contribution.write({'state': 'declined'})
            elif result and result != old:
                contribution._coop_revalue(result)
        elif state == 'withdrawn':
            dispute.write({'outcome': 'withdrawn', 'result_value': old})
    return made
