# -*- coding: utf-8 -*-
"""Интерес к проектам у ресурсов «Участие в проекте» (решение 530, № 345).

Где владельцу ресурса интересны проекты — регионами целиком и отдельными
городами, и каких направлений. Во всех видах, как в жизни: без
отметок (интересно везде), только свой город, свой регион целиком,
несколько городов, регионы вместе с городами, с заграницей; темы — у
части. Ресурсов с этим способом в демо было 19 — их добавляется до
полутора сотен, среди предложений с ценой (вклад без оценки не даёт
посчитать долю).

Один прогон: если интерес уже отмечен хотя бы у сотни строк — ничего.
"""
import random

from .demo_only import DEMO

TARGET = 145


def load_project_interest(env):
    Term = env['coop.resource.term'].sudo()
    if 'interest_region_ids' not in Term._fields:
        return 0
    marked = Term.search_count([('code', '=', 'project'), '|',
                                ('interest_region_ids', '!=', False),
                                ('interest_city_ids', '!=', False)])
    if marked >= 100:
        return 0
    method = env['coop.resource.method'].sudo().search([('code', '=', 'project')], limit=1)
    City = env['coop.city'].sudo()
    Region = env['coop.region'].sudo()
    cities = City.search([])
    by_name = {c.name: c for c in cities}
    for c in cities.filtered('aliases'):
        for alias in c.aliases.split(','):
            by_name.setdefault(alias.strip(), c)
    russia = Region.search([('abroad', '=', False)])
    abroad_cities = cities.filtered(lambda c: c.region_id.abroad)
    has_themes = 'interest_category_ids' in Term._fields
    themes = env['coop.project.category'].sudo().search([('parent_id', '=', False)]) \
        if has_themes else []

    have = Term.search_count([('code', '=', 'project')])
    if have < TARGET:
        Resource = env['coop.resource'].sudo()
        pool = Resource.search(DEMO + [
            ('listing_type', '=', 'offer'), ('state', '=', 'published'),
            ('price', '>', 0), ('city', 'in', list(by_name)),
            ('method_ids', 'not in', method.ids)], order='id')
        rnd = random.Random('project-interest-pick')
        picked = rnd.sample(pool.ids, min(len(pool), TARGET - have))
        for res in Resource.browse(sorted(picked)):
            res.write({'method_ids': [(4, method.id)]})

    filled = 0
    for term in Term.search([('code', '=', 'project')], order='id'):
        rnd = random.Random('project-interest:%s' % term.id)
        home = by_name.get(term.resource_id.city)
        regions, picks = Region, City
        roll = rnd.random()
        if not home or roll < 0.12:
            pass                                          # интересно везде
        elif roll < 0.40:
            picks = home                                  # только свой город
        elif roll < 0.60:
            regions = home.region_id                      # свой регион целиком
        elif roll < 0.78:                                 # несколько городов
            others = cities.filtered(lambda c: c != home and not c.region_id.abroad)
            picks = home | others.browse(rnd.sample(others.ids, rnd.choice([1, 2, 3])))
        elif roll < 0.92:                                 # регионы и города
            more = russia - home.region_id
            regions = home.region_id | more.browse(rnd.sample(more.ids, rnd.choice([1, 2])))
            rest = cities.filtered(lambda c: c.region_id not in regions and not c.region_id.abroad)
            picks = rest.browse(rnd.sample(rest.ids, rnd.choice([1, 2])))
        else:                                             # и за границей
            picks = home | abroad_cities.browse(rnd.choice(abroad_cities.ids))
            if rnd.random() < 0.5:
                regions = picks[-1:].region_id
                picks = home
        vals = {'interest_region_ids': [(6, 0, regions.ids)],
                'interest_city_ids': [(6, 0, picks.ids)]}
        if not regions and not picks:
            vals['project_area'] = 'country'
        if not term.contribution:
            vals['contribution'] = rnd.choice(['own', 'use', 'use'])
        if not term.expect:
            vals['expect'] = rnd.choice(['share', 'share', 'product', 'costs'])
        if has_themes and themes and rnd.random() < 0.65:
            vals['interest_category_ids'] = [(6, 0, rnd.sample(themes.ids, rnd.choice([1, 1, 2, 3])))]
        term.write(vals)
        filled += 1
    return filled
