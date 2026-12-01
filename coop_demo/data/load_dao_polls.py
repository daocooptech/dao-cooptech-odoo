# -*- coding: utf-8 -*-
"""Голосования ДАО о смене веса голоса и порога (решение 711, № 500) — наполнение.

По каждому ДАО-проекту с вкладчиками — цепочка голосований за последний
год: принятые, непринятые, снятые, в части проектов последнее ещё идёт.
Принятые меняют вес голоса и порог проекта по порядку, так что нынешние
значения у проекта — итог его истории. Голоса подобраны так, чтобы итог
сходился с правилом: принято, если «за» больше порога.

Карточку «ДАО КООПТЕХ» не трогает: в ней только настоящие данные.

Повторный запуск ничего не дублирует: если голосования уже есть — выходит.
"""
import random
from datetime import timedelta

from odoo import fields

REASONS_WEIGHTING = {
    'head': [
        'Двое крупных вкладчиков решают всё сами — хотим, чтобы каждый голос был равным.',
        'Проект держится на работе участников, а не на деньгах — голос не должен зависеть от суммы.',
        'Новым участникам нет смысла голосовать: доля маленькая, ничего не меняет.',
        'Предлагаю равный голос: так проще договариваться по мелким вопросам.',
    ],
    'share': [
        'Кто вложил больше, тот больше и рискует — вес голоса должен быть по доле.',
        'Равный голос позволяет случайным участникам с минимальным вкладом перевешивать.',
        'Инвесторы второго круга просят голос по доле, иначе не заходят.',
        'Вернуться к весу по доле: за полгода стало видно, что так честнее.',
    ],
}
REASONS_THRESHOLD = [
    'Порог слишком высокий — любое изменение блокирует один крупный вкладчик.',
    'Предлагаю поднять порог, чтобы правила не меняли каждый месяц.',
    'Две трети — привычная норма для важных решений.',
    'Хотим защитить мелких вкладчиков: пусть правила меняются только при широком согласии.',
]
THRESHOLDS = [60, 66, 67, 70, 80, 85, 90]


def _tally(votes, total):
    yes = sum(w for _p, c, w in votes if c == 'yes')
    no = sum(w for _p, c, w in votes if c == 'no')
    return (100.0 * yes / total, 100.0 * no / total) if total else (0.0, 0.0)


def _votes_for(rnd, project, voters, weighting, need, outcome):
    """Голоса под заданный исход: accepted, rejected, withdrawn, voting."""
    weights = {p: project._dao_weight_of(p, weighting) for p in voters}
    total = sum(weights.values())
    for _attempt in range(40):
        order = list(voters)
        rnd.shuffle(order)
        p_no = {'accepted': 0.15, 'rejected': 0.6,
                'withdrawn': 0.4, 'voting': 0.35}[outcome]
        votes = []
        for partner in order:
            choice = 'no' if rnd.random() < p_no else 'yes'
            trial = votes + [(partner, choice, weights[partner])]
            yes, no = _tally(trial, total)
            if outcome in ('withdrawn', 'voting') and (
                    yes > need or no >= 100 - need):
                continue  # ещё не решено — такой голос пропускаем
            votes = trial
            if outcome == 'accepted' and yes > need:
                return votes
            if outcome == 'rejected' and no >= 100 - need:
                return votes
            if outcome in ('withdrawn', 'voting') and len(votes) >= max(
                    1, len(voters) // 2):
                return votes
        yes, _no = _tally(votes, total)
        if outcome == 'rejected' and yes <= need and votes:
            return votes  # все проголосовали, «за» не хватило
    return None


def load_dao_polls(env):
    Poll = env['coop.project.dao.poll'].sudo().with_context(
        mail_create_nolog=True, tracking_disable=True, mail_notrack=True)
    if Poll.search_count([]):
        return 0
    Vote = env['coop.project.dao.poll.vote'].sudo()
    rnd = random.Random(500)
    today = fields.Date.context_today(Poll)
    projects = env['coop.project'].sudo().search([('kind', '=', 'dao')], order='id')
    # Карточка «ДАО КООПТЕХ» — только правда, без демо (19.11.2026).
    ours = env.ref('coop_bounty.project_cooptech', raise_if_not_found=False)
    if ours:
        projects -= ours
    made = 0
    for project in projects:
        voters = project._dao_voters()
        if not voters:
            continue
        weighting, threshold = 'share', 75
        count = 3 if len(voters) < 3 else rnd.randint(5, 7)
        open_last = len(voters) >= 3 and rnd.random() < 0.45
        day = today - timedelta(days=rnd.randint(300, 360))
        for index in range(count):
            last = index == count - 1
            if last and open_last:
                outcome = 'voting'
            else:
                outcome = rnd.choices(['accepted', 'rejected', 'withdrawn'],
                                      [35, 45, 20])[0]
            subject = 'threshold' if rnd.random() < 0.3 else 'weighting'
            if subject == 'weighting':
                new = 'head' if weighting == 'share' else 'share'
                need = threshold
                reason = rnd.choice(REASONS_WEIGHTING[new])
            else:
                new = rnd.choice([t for t in THRESHOLDS if t != threshold])
                need = 75
                reason = rnd.choice(REASONS_THRESHOLD)
            if len(voters) == 1 and outcome != 'accepted':
                outcome = 'withdrawn'  # один вкладчик — его голос всё решает
            votes = _votes_for(rnd, project, voters, weighting, need, outcome)
            if votes is None:
                outcome = 'withdrawn'
                votes = _votes_for(rnd, project, voters, weighting, need,
                                   'withdrawn') or []
            if outcome == 'voting':
                start = today - timedelta(days=rnd.randint(0, 5))
            else:
                start = day
            deadline = start + timedelta(days=7)
            closed = False if outcome == 'voting' else \
                start + timedelta(days=rnd.randint(1, 7))
            initiator = votes[0][0] if votes and votes[0][1] == 'yes' \
                else rnd.choice(voters)
            poll = Poll.create({
                'project_id': project.id, 'subject': subject,
                'initiator_id': initiator.id, 'reason': reason,
                'old_weighting': weighting, 'old_threshold': threshold,
                'new_weighting': new if subject == 'weighting' else False,
                'new_threshold': new if subject == 'threshold' else 0,
                'required_percent': need, 'state': outcome,
                'deadline': deadline, 'closed_date': closed,
            })
            seen = set()
            for partner, choice, weight in votes:
                if partner.id in seen:
                    continue
                seen.add(partner.id)
                Vote.create({'poll_id': poll.id, 'partner_id': partner.id,
                             'choice': choice, 'weight': weight})
            env.cr.execute(
                'UPDATE coop_project_dao_poll SET create_date = %s WHERE id = %s',
                (fields.Datetime.to_datetime(start), poll.id))
            if outcome == 'accepted':
                if subject == 'weighting':
                    weighting = new
                else:
                    threshold = new
            made += 1
            day = (closed or start) + timedelta(days=rnd.randint(25, 60))
            if day >= today - timedelta(days=8) and not last:
                day = today - timedelta(days=rnd.randint(9, 20))
        project.with_context(coop_dao_poll=True).write(
            {'dao_weighting': weighting, 'dao_threshold': threshold})
    return made
