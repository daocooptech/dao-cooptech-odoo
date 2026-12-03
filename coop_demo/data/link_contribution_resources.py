# -*- coding: utf-8 -*-
"""Вклад вещью — привязать ресурс из каталога вкладчика (владелец 02.12.2026).

В спорах и расчётах возврата не было видно, что за ресурс: у 666 вкладов
вещью («Техника на время работ», «Материалы», «Помещение под работы»)
поле «Из моих ресурсов» пустое, хотя у каждого вкладчика свои ресурсы
в каталоге есть. Привязываем ресурс самого вкладчика по смыслу вклада:
техника — оборудование, инструмент, транспорт, электроника, быт;
материалы — сырьё, продовольствие; помещение — недвижимость. Нет
подходящего — любой его ресурс, кроме услуг. Суммы не меняются:
ставка из ресурса берётся только при создании расчёта.

Повторный запуск ничего не меняет: берёт только вклады без ресурса.
"""
import random

ROOTS = {
    'resource': {'Оборудование и станки', 'Инструмент', 'Техника и транспорт',
                 'Электроника и оргтехника', 'Для дома и быта', 'Вещи и экипировка'},
    'material': {'Сырьё и материалы', 'Продовольствие и сельхозпродукция'},
    'space': {'Недвижимость'},
}
SERVICES = 'Услуги и финансы'


def link_contribution_resources(env):
    Contribution = env['coop.project.contribution'].sudo()
    todo = Contribution.search([('kind', 'in', list(ROOTS)),
                                ('resource_id', '=', False)])
    if not todo:
        return 0
    roots = {c.id: c.name for c in env['coop.resource.category'].sudo().search(
        [('parent_id', '=', False)])}
    resources = env['coop.resource'].sudo().with_context(active_test=False).search(
        [('owner_id', 'in', todo.partner_id.ids)])
    by_owner = {}
    for res in resources:
        root_id = int((res.category_id.parent_path or '0/').split('/')[0] or 0)
        by_owner.setdefault(res.owner_id.id, []).append((roots.get(root_id), res.id))
    rng = random.Random(20261202)
    linked = 0
    for contribution in todo:
        own = by_owner.get(contribution.partner_id.id, [])
        fit = [rid for root, rid in own if root in ROOTS[contribution.kind]]
        fit = fit or [rid for root, rid in own if root != SERVICES] or [rid for _r, rid in own]
        if not fit:
            continue
        contribution.write({'resource_id': rng.choice(sorted(fit))})
        linked += 1
    return linked
