# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.coop_vacancies.models.discrimination import coop_discrimination_hits


@tagged('post_install', '-at_install')
class TestDiscrimination512(TransactionCase):
    """Решение 512 п. 5: вакансию с признаками ч. 3 ст. 53 565-ФЗ площадка
    не публикует; обычные формулировки проходят."""

    def test_priznaki_naydeny(self):
        for text in ('Требуется девушка-администратор', 'Только мужчины',
                     'Возраст до 35 лет', 'Кандидаты 25-40 лет',
                     'С пропиской в Москве', 'Только граждане РФ',
                     'Славянской внешности', 'Без детей'):
            self.assertTrue(coop_discrimination_hits(text), text)

    def test_obychnye_frazy_prohodyat(self):
        for text in ('Опыт от 10 лет', 'Стаж не менее 15 лет',
                     'Продавец женской одежды', 'От 18 лет по ТК',
                     'Работа для студентов от 16 лет', 'Гражданство РФ или патент'):
            self.assertFalse(coop_discrimination_hits(text), text)

    def test_ne_publikuetsya_i_ne_pravitsya(self):
        org = self.env['res.partner'].create({'name': 'Пекарня проверки 512', 'is_company': True})
        vacancy = self.env['coop.vacancy'].create({
            'name': 'Пекарь', 'partner_id': org.id,
            'description': '<p>Только мужчины до 35 лет</p>'})
        with self.assertRaises(UserError):
            vacancy._coop_check_discrimination()
        vacancy.description = '<p>Выпечка хлеба, смены 2/2</p>'
        vacancy._coop_check_discrimination()
        vacancy.state = 'published'
        with self.assertRaises(UserError):
            vacancy.description = '<p>С пропиской в Москве</p>'
