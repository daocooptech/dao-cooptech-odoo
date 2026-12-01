# -*- coding: utf-8 -*-
"""Публичная страница проекта (№ 498): открывается без входа, только у
включённой, и адрес у неё латиницей и неизменный."""

from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestProjectPublic(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.initiator = cls.env['res.partner'].create({
            'name': 'Соколов Павел Дмитриевич', 'city': 'Новосибирск'})
        cls.project = cls.env['coop.project'].create({
            'name': 'Дежурная служба узлов',
            'partner_id': cls.initiator.id,
            'required_total': 100000,
            'fallback_plan': 'Запустим первую очередь.',
            'city': 'Новосибирск',
        })
        cls.project.state = 'gathering'
        cls.env['coop.resource'].create({
            'name': 'Генератор дизельный резервный',
            'listing_type': 'request', 'resource_type': 'material',
            'project_id': cls.project.id, 'owner_id': cls.initiator.id,
            'price': 50000, 'state': 'published',
        })

    def test_slug_latin_and_stable(self):
        self.assertFalse(self.project.coop_public_slug)
        self.project.coop_public = True
        self.assertEqual(self.project.coop_public_slug, 'dezhurnaya-sluzhba-uzlov')
        self.assertTrue(self.project.coop_public_url.endswith('/p/dezhurnaya-sluzhba-uzlov'))
        self.project.name = 'Служба узлов'
        self.assertEqual(self.project.coop_public_slug, 'dezhurnaya-sluzhba-uzlov')
        # Тот же адрес у другого проекта — с номером.
        twin = self.project.copy({'name': 'Дежурная служба узлов'})
        twin.coop_public = True
        self.assertEqual(twin.coop_public_slug, 'dezhurnaya-sluzhba-uzlov-%s' % twin.id)

    def test_page_for_guest(self):
        self.project.coop_public = True
        res = self.url_open('/p/dezhurnaya-sluzhba-uzlov')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Дежурная служба узлов', res.text)
        self.assertIn('Генератор дизельный резервный', res.text)
        self.assertIn('/web/login?redirect=/p/dezhurnaya-sluzhba-uzlov/join', res.text)

    def test_hidden_when_off(self):
        self.project.coop_public = True
        self.project.coop_public = False
        res = self.url_open('/p/dezhurnaya-sluzhba-uzlov')
        self.assertEqual(res.status_code, 404)
        self.assertEqual(self.url_open('/p/net-takogo').status_code, 404)

    def test_member_goes_to_project(self):
        """Участнику платформы — настоящая страница проекта, не витрина."""
        self.project.coop_public = True
        new_test_user(self.env, login='pp_member', groups='base.group_user')
        self.authenticate('pp_member', 'pp_member')
        res = self.url_open('/p/dezhurnaya-sluzhba-uzlov', allow_redirects=False)
        self.assertIn(res.status_code, (302, 303))
        self.assertTrue(res.headers['Location'].endswith('/odoo/projects/%s' % self.project.id))
