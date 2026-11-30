# -*- coding: utf-8 -*-
"""Просмотры объявлений — счётчик и журнал (задача 494, кусок 5б).

Владелец 28.11.2026: у «Объявлений» в «Аналитике» воронка «просмотры →
избранное → обращение → сделка», а счётчика просмотров в MVP не было —
«завести».

Просмотр — открытие страницы объявления чужим человеком. Один человек в
один день — один просмотр, как у досок объявлений: десять перезагрузок
страницы — не десять покупателей. Своё объявление хозяин не накручивает:
его открытия и открытия от имени его организаций не считаются.

Журнал, а не только число: воронке нужен месяц просмотра и рубрика, а
«сколько раз открыли» на странице — это то же самое, что строк в журнале.
Число держим на самом объявлении (`view_count`), чтобы карточка и список
не считали журнал при каждом показе.
"""

from odoo import api, fields, models


class CoopResourceView(models.Model):
    _name = 'coop.resource.view'
    _description = 'Просмотр объявления'
    _order = 'viewed_on desc, id desc'

    resource_id = fields.Many2one(
        'coop.resource', string='Объявление', required=True, index=True,
        ondelete='cascade')
    partner_id = fields.Many2one(
        'res.partner', string='Кто смотрел', required=True, index=True,
        ondelete='cascade')
    viewed_on = fields.Date(
        string='Когда', required=True, index=True,
        default=fields.Date.context_today)

    _coop_resource_view_uniq = models.Constraint(
        'unique(resource_id, partner_id, viewed_on)',
        'Просмотр за этот день уже записан.',
    )


class CoopResource(models.Model):
    _inherit = 'coop.resource'

    view_count = fields.Integer(
        string='Просмотров', readonly=True, default=0, copy=False,
        help='Сколько раз объявление открывали другие участники: один '
             'человек в один день — один просмотр.')
    view_count_display = fields.Char(
        string='Просмотры', compute='_compute_view_count_display')

    @api.depends('view_count')
    def _compute_view_count_display(self):
        for resource in self:
            n = resource.view_count
            if n % 10 == 1 and n % 100 != 11:
                word = 'просмотр'
            elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
                word = 'просмотра'
            else:
                word = 'просмотров'
            resource.view_count_display = '%s %s' % (
                '{:,}'.format(n).replace(',', ' '), word)

    def web_read(self, specification):
        # Страницу объявления клиент открывает чтением одной записи —
        # тогда и пишем просмотр. Списки и канбан читают через
        # `web_search_read` и в счёт не идут. Переопределение без
        # `@api.readonly`: запись просмотра требует пишущего курсора.
        result = super().web_read(specification)
        if len(self) == 1 and not self.env.context.get('coop_no_view_count'):
            self._coop_note_view()
        return result

    def _coop_note_view(self):
        """Записать просмотр, если смотрит не хозяин. Без прав и без
        отслеживания: смотреть объявление может каждый, писать в журнал
        от своего имени — тоже, а чужое имя сюда не попадает."""
        self.ensure_one()
        user = self.env.user
        if user._is_public() or user.share:
            return
        if self.owner_id in user.coop_actor_partner_ids:
            return
        self.env.cr.execute("""
            INSERT INTO coop_resource_view
                   (resource_id, partner_id, viewed_on,
                    create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, %s, %s, now() at time zone 'utc', %s, now() at time zone 'utc')
            ON CONFLICT (resource_id, partner_id, viewed_on) DO NOTHING
            RETURNING id
        """, (self.id, user.partner_id.id, fields.Date.context_today(self),
              user.id, user.id))
        if self.env.cr.fetchone():
            self.env.cr.execute(
                "UPDATE coop_resource SET view_count = view_count + 1 WHERE id = %s",
                (self.id,))
            self.invalidate_recordset(['view_count'])

    @api.model
    def _coop_recount_views(self):
        """Число на объявлении — по журналу (после загрузки демо)."""
        self.env.cr.execute("""
            UPDATE coop_resource r
               SET view_count = coalesce(v.n, 0)
              FROM coop_resource r2
              LEFT JOIN (SELECT resource_id, count(*) AS n
                           FROM coop_resource_view GROUP BY resource_id) v
                     ON v.resource_id = r2.id
             WHERE r.id = r2.id AND r.view_count IS DISTINCT FROM coalesce(v.n, 0)
        """)
        self.invalidate_model(['view_count'])
