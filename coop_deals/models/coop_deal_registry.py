# -*- coding: utf-8 -*-
"""Реестр сделок участника — всем, без сумм (решение 520, с учётом 487).

Сделку целиком читают только её стороны (правило `rule_deal_parties`), а
реестр на карточке организации открыт всем: по нему решают, иметь ли с
организацией дело, и на него ведёт процент доверия. Поэтому реестр — своё
представление из базы, а не список сделок: вид, контрагент, даты,
состояние и раскрытые оценки отзывов. Сумм, предмета словами и ссылки на
сделку в нём нет. Переговоры и обращения в реестр не попадают — это ещё
не сделки.
"""
from odoo import fields, models, tools


RATINGS = [('1', 'Плохо'), ('2', 'Так себе'), ('3', 'Нормально'),
           ('4', 'Хорошо'), ('5', 'Отлично')]


class CoopDealRegistry(models.Model):
    _name = 'coop.deal.registry'
    _description = 'Реестр сделок участника'
    _auto = False
    _order = 'date desc, id desc'
    _rec_name = 'counterparty_id'

    partner_id = fields.Many2one('res.partner', string='Участник', readonly=True, index=True)
    counterparty_id = fields.Many2one('res.partner', string='Контрагент', readonly=True)
    subject = fields.Selection(
        lambda self: self.env['coop.deal']._fields['subject'].selection,
        string='Вид сделки', readonly=True)
    state = fields.Selection(
        lambda self: self.env['coop.deal']._fields['state'].selection,
        string='Состояние', readonly=True)
    date = fields.Date(string='Дата', readonly=True)
    signed_on = fields.Date(string='Заключена', readonly=True)
    closed_on = fields.Date(string='Закрыта', readonly=True)
    rating_about = fields.Selection(RATINGS, string='Отзыв о нём', readonly=True)
    rating_by = fields.Selection(RATINGS, string='Его отзыв', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                WITH sides AS (
                    SELECT d.id * 2 AS id, d.id AS deal_id,
                           d.party_a_id AS partner_id, d.party_b_id AS counterparty_id
                      FROM coop_deal d
                    UNION ALL
                    SELECT d.id * 2 + 1, d.id, d.party_b_id, d.party_a_id
                      FROM coop_deal d
                )
                SELECT s.id, s.partner_id, s.counterparty_id,
                       d.subject, d.state, d.signed_on, d.closed_on,
                       COALESCE(d.closed_on, d.signed_on, d.create_date::date) AS date,
                       (SELECT r.rating FROM coop_deal_review r
                         WHERE r.deal_id = d.id AND r.target_id = s.partner_id AND r.visible
                         ORDER BY r.id DESC LIMIT 1) AS rating_about,
                       (SELECT r.rating FROM coop_deal_review r
                         WHERE r.deal_id = d.id AND r.author_id = s.partner_id AND r.visible
                         ORDER BY r.id DESC LIMIT 1) AS rating_by
                  FROM sides s
                  JOIN coop_deal d ON d.id = s.deal_id
                 WHERE s.partner_id IS NOT NULL
                   AND d.state NOT IN ('lead', 'draft')
            )""" % self._table)
