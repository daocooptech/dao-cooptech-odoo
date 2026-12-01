# -*- coding: utf-8 -*-
"""Публичная страница проекта — по ссылке, без входа (№ 498, решение 709 п. 1).

Инициатор зовёт своих людей вложиться ресурсами. Раньше звать было
некуда: страница проекта открывается только участнику платформы, и
человек, которому прислали ссылку, упирался во вход раньше, чем узнавал,
о чём проект.

Здесь — только переключатель и адрес. Саму страницу отдаёт сайт
(`coop_website`): отбор того, что видно постороннему, живёт рядом с
разметкой, которая это показывает.

Адрес — латиницей из названия (холст 498: `/p/dezhurnaya-sluzhba-uzlov`).
Движок оставляет в адресе кириллицу, а кириллица в ссылке из мессенджера
превращается в «%D0%B4%D0%B5…» — такую ссылку не прочитать и не
продиктовать. Адрес ставится один раз, при первом включении, и после
переименования проекта не меняется: ссылку уже разослали.
"""

import re

from odoo import api, fields, models

# Транслитерация привычная для адресов («ya», «yu», «y»), а не
# паспортная («ia», «iu», «i»): «dezhurnaia» читается хуже, чем
# «dezhurnaya», а адрес должен читаться вслух.
TRANSLIT = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}


def coop_public_slugify(text, limit=60):
    """«Дежурная служба узлов» → «dezhurnaya-sluzhba-uzlov»."""
    out = []
    for ch in (text or '').lower():
        if ch in TRANSLIT:
            out.append(TRANSLIT[ch])
        elif ch.isascii() and ch.isalnum():
            out.append(ch)
        else:
            out.append('-')
    slug = re.sub(r'-+', '-', ''.join(out)).strip('-')
    if len(slug) > limit:
        slug = slug[:limit].rsplit('-', 1)[0] or slug[:limit]
    return slug or 'project'


class CoopProject(models.Model):
    _inherit = 'coop.project'

    coop_public = fields.Boolean(
        string='Публичная страница', copy=False, tracking=True,
        help='Проект открывается по ссылке без входа: описание, сбор, '
             'потребности, инициатор, задачи и новости. Кто сколько вложил '
             'и состав участников поимённо — только участникам.')
    coop_public_slug = fields.Char(
        string='Адрес публичной страницы', copy=False, readonly=True,
        index='btree_not_null')
    coop_public_url = fields.Char(
        string='Ссылка', compute='_compute_coop_public_url')

    _coop_public_slug_unique = models.Constraint(
        'unique(coop_public_slug)',
        'Такой адрес публичной страницы уже занят.')

    @api.depends('coop_public', 'coop_public_slug')
    def _compute_coop_public_url(self):
        for record in self:
            record.coop_public_url = (
                '%s/p/%s' % (record.get_base_url().rstrip('/'), record.coop_public_slug)
                if record.coop_public and record.coop_public_slug else False)

    def _coop_public_assign_slug(self):
        """Адрес — при первом включении; занятый — с номером проекта."""
        for record in self.filtered(lambda r: r.coop_public and not r.coop_public_slug):
            slug = coop_public_slugify(record.name)
            taken = self.sudo().search_count([
                ('coop_public_slug', '=', slug), ('id', '!=', record.id)])
            if taken:
                slug = '%s-%s' % (slug, record.id)
            record.sudo().coop_public_slug = slug

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._coop_public_assign_slug()
        return records

    def write(self, vals):
        res = super().write(vals)
        if vals.get('coop_public'):
            self._coop_public_assign_slug()
        return res
