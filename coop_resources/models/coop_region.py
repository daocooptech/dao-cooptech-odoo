# -*- coding: utf-8 -*-
"""Регионы и города платформы — справочник «регион → город».

Решение 530 (владелец 26.10.2026, вид — 06.12.2026): в способе
«Участие в проекте» владелец ресурса отмечает, проекты из каких мест
его интересуют, — целым регионом или отдельными городами, в две
колонки «регионы | города региона». Город у записей платформы остаётся
строкой; справочник сопоставляется с ней по названию.

Заграничные города платформы сгруппированы по странам — «регионом»
служит страна, она стоит после регионов России.
"""
from odoo import api, fields, models


class CoopRegion(models.Model):
    _name = 'coop.region'
    _description = 'Регион'
    _order = 'abroad, sequence, name'

    name = fields.Char(string='Регион', required=True)
    sequence = fields.Integer(default=10)
    abroad = fields.Boolean(string='Другая страна',
                            help='Страна вместо региона России.')
    city_ids = fields.One2many('coop.city', 'region_id', string='Города')

    _name_uniq = models.Constraint('unique(name)', 'Такой регион уже есть.')

    @api.model
    def coop_interest_tree(self):
        """Для выбора «регионы | города» (530): регионы с городами и темы
        каталога проектов, если «Проекты» стоят."""
        regions = [{'id': r.id, 'name': r.name, 'abroad': r.abroad,
                    'cities': [{'id': c.id, 'name': c.name} for c in r.city_ids.sorted('name')]}
                   for r in self.search([])]
        themes = []
        if 'coop.project.category' in self.env:
            themes = [{'id': t.id, 'name': t.name} for t in self.env['coop.project.category'].search(
                [('parent_id', '=', False)], order='name')]
        return {'regions': regions, 'themes': themes}


class CoopCity(models.Model):
    _name = 'coop.city'
    _description = 'Город'
    _order = 'name'

    name = fields.Char(string='Город', required=True, index=True)
    region_id = fields.Many2one('coop.region', string='Регион', required=True,
                                ondelete='cascade', index=True)
    # Записи платформы, где регион стоит вместо города («Алтайский край»).
    aliases = fields.Char(string='Также пишут',
                          help='Через запятую: как ещё записан этот город у записей.')

    _name_region_uniq = models.Constraint(
        'unique(name, region_id)', 'Такой город в регионе уже есть.')

    @api.model
    def _coop_region_of(self, city_name):
        """Регион по строке города записи; не нашёлся — пусто."""
        if not city_name:
            return self.env['coop.region']
        city = self.search([('name', '=', city_name)], limit=1)
        if not city:
            city = self.search([('aliases', 'ilike', city_name)], limit=1)
        return city.region_id
