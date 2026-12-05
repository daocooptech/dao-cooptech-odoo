# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestOnline521(TransactionCase):
    """Решение 521: «в сети» видят всем / друзьям / никому, по умолчанию друзья."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base = [(4, cls.env.ref('base.group_user').id)]
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.me = Users.create({'name': 'Хозяин статуса', 'login': 'online_me', 'group_ids': base})
        cls.friend = Users.create({'name': 'Друг проверочный', 'login': 'online_friend', 'group_ids': base})
        cls.stranger = Users.create({'name': 'Чужой проверочный', 'login': 'online_stranger', 'group_ids': base})

    def _sees(self, viewer):
        return self.me.partner_id._coop_online_visible_to(viewer.partner_id)

    def test_po_umolchaniyu_druzyam(self):
        partner = self.me.partner_id
        self.assertEqual(partner.coop_show_online, 'friends')
        self.env['coop.friendship'].sudo().create({
            'requester_id': partner.id, 'addressee_id': self.friend.partner_id.id,
            'state': 'accepted'})
        partner.invalidate_recordset(['coop_friend_ids'])
        self.assertTrue(self._sees(self.friend))
        self.assertFalse(self._sees(self.stranger))
        self.assertTrue(self._sees(self.me))

    def test_vsem_i_nikomu(self):
        partner = self.me.partner_id
        partner.coop_show_online = 'all'
        self.assertTrue(self._sees(self.stranger))
        partner.coop_show_online = 'nobody'
        self.assertFalse(self._sees(self.stranger))
        self.assertTrue(self._sees(self.me))

    def test_chuzhoy_poluchaet_offline(self):
        self.me.partner_id.coop_show_online = 'nobody'
        self.assertTrue(self.me.with_user(self.stranger)._coop_online_hidden())
        self.assertFalse(self.me.with_user(self.me)._coop_online_hidden())
