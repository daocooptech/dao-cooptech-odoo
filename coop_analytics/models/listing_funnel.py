# -*- coding: utf-8 -*-
"""Воронка объявлений — «Аналитика → Объявления» (задача 494, кусок 5б).

Владелец 28.11.2026: воронка «просмотры → избранное → обращение → сделка»
по своим объявлениям. Четыре источника в одной таблице-отчёте: график
и сводная движка строятся по одной модели, а шаги воронки живут в
четырёх (журнал просмотров, избранное, сделки).

- Просмотр — строка журнала `coop.resource.view`, дата — день просмотра.
- Избранное — сердечко на объявлении (`coop.favorite`), дата — когда
  поставлено.
- Обращение — любая сделка по объявлению (`coop.deal.resource_id`): с
  обращения она и начинается (решение 451), дата — «дата в воронке»
  (`funnel_date`): у загруженных разом сделок дата создания одна на всех.
- Сделка — дошедшая до согласования: согласована, исполняется, на
  приёмке, завершена, в споре; дата — заключение, без неё — создание.
"""

from odoo import fields, models, tools

STEPS = [
    ('1_view', 'Просмотры'),
    ('2_favorite', 'В избранном'),
    ('3_inquiry', 'Обращения'),
    ('4_deal', 'Сделки'),
]


class CoopListingFunnel(models.Model):
    _name = 'coop.listing.funnel'
    _description = 'Воронка объявлений'
    _auto = False
    _order = 'event_date desc'

    step = fields.Selection(STEPS, string='Шаг воронки', readonly=True)
    event_date = fields.Date(string='Дата', readonly=True)
    resource_id = fields.Many2one('coop.resource', string='Объявление', readonly=True)
    owner_id = fields.Many2one('res.partner', string='Владелец', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Кто', readonly=True)
    category_id = fields.Many2one('coop.resource.category', string='Рубрика', readonly=True)
    listing_type = fields.Selection([
        ('offer', 'Предложение'),
        ('request', 'Спрос'),
    ], string='Тип объявления', readonly=True)
    city = fields.Char(string='Город', readonly=True)
    amount = fields.Float(string='Сумма сделок', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
            WITH ev AS (
                SELECT v.resource_id, '1_view' AS step, v.viewed_on AS event_date,
                       v.partner_id, 0.0 AS amount
                  FROM coop_resource_view v
                UNION ALL
                SELECT f.res_id, '2_favorite', f.create_date::date, f.partner_id, 0.0
                  FROM coop_favorite f
                 WHERE f.res_model = 'coop.resource'
                UNION ALL
                SELECT d.resource_id, '3_inquiry', coalesce(d.funnel_date, d.create_date::date),
                       d.party_b_id, 0.0
                  FROM coop_deal d
                 WHERE d.resource_id IS NOT NULL
                UNION ALL
                SELECT d.resource_id, '4_deal', coalesce(d.signed_on, d.funnel_date),
                       d.party_b_id, coalesce(d.amount, 0.0)
                  FROM coop_deal d
                 WHERE d.resource_id IS NOT NULL
                   AND d.state IN ('agreed', 'active', 'acceptance', 'done', 'disputed')
            )
            SELECT row_number() OVER () AS id,
                   ev.step, ev.event_date, ev.resource_id, r.owner_id, ev.partner_id,
                   r.category_id, r.listing_type, r.city, ev.amount
              FROM ev
              JOIN coop_resource r ON r.id = ev.resource_id
            )
        """ % self._table)


class CoopResource(models.Model):
    _inherit = 'coop.resource'

    def action_coop_listing_stats(self):
        """Просмотры и отклики объявления по дням (решение 533): хозяину —
        график за 30 дней, отбором переключается на 14 и на всю жизнь."""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coop_analytics.action_coop_listing_daily')
        # Отбор по объявлению — в самом действии через `active_id`: клиент
        # кладёт его из записи с кнопкой и держит в адресе.
        return action

