# -*- coding: utf-8 -*-
"""Основание «Инвестирование» — только организации в коммерческом проекте или ДАО (задача 387)."""
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestInvestmentBasis(TransactionCase):

    def _project(self, kind, company):
        partner = self.env['res.partner'].create(
            {'name': 'Инициатор', 'is_company': company})
        return self.env['coop.project'].create({
            'name': 'Проект', 'kind': kind, 'partner_id': partner.id,
            'contribution_basis': 'investment'})

    def test_organization_commercial_and_dao(self):
        self.assertEqual(self._project('commercial', True).contribution_basis, 'investment')
        self.assertEqual(self._project('dao', True).contribution_basis, 'investment')

    def test_default_basis_depends_on_project_kind(self):
        cases = (
            ('commercial', True, 'prepay'),
            ('nonprofit', False, 'donation'),
            ('cooperative', True, 'share'),
            ('dao', True, 'investment'),
        )
        for kind, company, expected in cases:
            with self.subTest(kind=kind):
                partner = self.env['res.partner'].create({
                    'name': 'Инициатор ' + kind, 'is_company': company})
                project = self.env['coop.project'].create({
                    'name': 'Проект ' + kind,
                    'kind': kind,
                    'partner_id': partner.id,
                })
                self.assertEqual(project.contribution_basis, expected)

    def test_project_form_defaults_basis_after_kind(self):
        person = self.env['res.partner'].create({'name': 'Инициатор'})
        organization = self.env['res.partner'].create({
            'name': 'Кооператив', 'is_company': True})
        for kind, partner, expected in (
                ('commercial', person, 'prepay'),
                ('nonprofit', person, 'donation'),
                ('cooperative', organization, 'share'),
                ('dao', person, 'donation')):
            with self.subTest(kind=kind):
                defaults = self.env['coop.project'].with_context(
                    default_kind=kind,
                    default_partner_id=partner.id,
                ).default_get(['kind', 'partner_id', 'contribution_basis'])
                self.assertEqual(defaults['contribution_basis'], expected)

    def test_kind_change_recalculates_automatic_basis(self):
        partner = self.env['res.partner'].create({
            'name': 'Кооператив', 'is_company': True})
        project = self.env['coop.project'].create({
            'name': 'Проект кооператива',
            'kind': 'cooperative',
            'partner_id': partner.id,
        })
        self.assertEqual(project.contribution_basis, 'share')
        project.kind = 'commercial'
        self.assertEqual(project.contribution_basis, 'prepay')
        project.kind = 'nonprofit'
        self.assertEqual(project.contribution_basis, 'donation')

    def test_contribution_form_filters_bases_by_project(self):
        partner = self.env['res.partner'].create({'name': 'Получатель'})
        project = self.env['coop.project'].create({
            'name': 'Некоммерческий проект',
            'kind': 'nonprofit',
            'partner_id': partner.id,
        })
        selection = self.env['coop.project.contribute'].with_context(
            default_project_id=project.id)._selection_contribution_basis()
        self.assertEqual(
            [basis for basis, _label in selection], ['donation', 'prepay'])

    def test_person_refused(self):
        with self.assertRaises(ValidationError):
            self._project('commercial', False)

    def test_cooperative_and_nonprofit_refused(self):
        for kind in ('cooperative', 'nonprofit'):
            with self.assertRaises(ValidationError):
                self._project(kind, True)

    def test_pozhertvovanie_ne_u_ooo(self):
        """Решение 665 п. 3: у ООО вместо пожертвования — «Поддержка»."""
        form = self.env['coop.legal.form'].search([('code', '=', 'ooo')], limit=1)
        if not form:
            self.skipTest('Справочника форм нет')
        org = self.env['res.partner'].create({
            'name': 'ООО «Без пожертвований»', 'is_company': True,
            'coop_legal_form_id': form.id})
        project = self.env['coop.project'].create({
            'name': 'Проект ООО', 'kind': 'nonprofit', 'partner_id': org.id})
        self.assertEqual(project.contribution_basis, 'prepay')
        with self.assertRaises(ValidationError):
            project.contribution_basis = 'donation'
            project.flush_recordset()
        person = self.env['res.partner'].create({'name': 'Человек'})
        own = self.env['coop.project'].create({
            'name': 'Проект человека', 'kind': 'nonprofit',
            'partner_id': person.id})
        self.assertEqual(own.contribution_basis, 'donation')
