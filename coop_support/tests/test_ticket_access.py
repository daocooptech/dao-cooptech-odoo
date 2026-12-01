# -*- coding: utf-8 -*-
"""Обращения: автор видит свои, поддержка — все; исполнителя ведёт поддержка."""
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestTicketAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.alice = new_test_user(cls.env, login='coop_alice', groups='base.group_user')
        cls.bob = new_test_user(cls.env, login='coop_bob', groups='base.group_user')
        cls.helper = new_test_user(
            cls.env, login='coop_helper',
            groups='base.group_user,coop_support.group_coop_support')
        Ticket = cls.env['coop.support.ticket']
        cls.ticket = Ticket.with_user(cls.alice).create({'summary': 'Не грузится карта'})

    def test_number_and_follower(self):
        self.assertTrue(self.ticket.name.startswith('ОБР-'))
        self.assertIn(self.alice.partner_id, self.ticket.message_partner_ids)

    def test_author_sees_only_own(self):
        Ticket = self.env['coop.support.ticket']
        self.assertEqual(Ticket.with_user(self.alice).search([]), self.ticket)
        self.assertFalse(Ticket.with_user(self.bob).search([]))
        self.assertIn(self.ticket, Ticket.with_user(self.helper).search([]))

    def test_author_cannot_assign(self):
        with self.assertRaises(AccessError):
            self.ticket.with_user(self.alice).write({'assignee_id': self.helper.id})
        with self.assertRaises(AccessError):
            self.ticket.with_user(self.alice).action_take()

    def test_flow(self):
        self.ticket.with_user(self.helper).action_take()
        self.assertEqual((self.ticket.state, self.ticket.assignee_id), ('work', self.helper))
        self.ticket.with_user(self.alice).action_close()
        self.assertEqual(self.ticket.state, 'closed')
        self.assertTrue(self.ticket.closed_date)
        self.ticket.with_user(self.helper).action_reopen()
        self.assertEqual(self.ticket.state, 'work')
        self.assertFalse(self.ticket.closed_date)

    def test_answer_count(self):
        self.ticket.with_user(self.helper).message_post(body='Смотрим', message_type='comment')
        self.ticket.with_user(self.alice).message_post(body='Жду', message_type='comment')
        self.ticket.invalidate_recordset(['answer_count'])
        self.assertEqual(self.ticket.answer_count, 1)

    def test_notes_hidden_from_author(self):
        """Заметку поддержки автор не получает, ответ — получает (решение 02.12.2026)."""
        ticket = self.ticket.with_user(self.helper)
        note = ticket.message_post(body='Похоже на кэш карты', message_type='comment',
                                   subtype_xmlid='mail.mt_note')
        answer = ticket.message_post(body='Чиним', message_type='comment',
                                     subtype_xmlid='mail.mt_comment')
        Message = self.env['mail.message']
        mine = Message.with_user(self.alice)._message_fetch(
            None, thread=self.ticket.with_user(self.alice))['messages']
        theirs = Message.with_user(self.helper)._message_fetch(
            None, thread=ticket)['messages']
        self.assertIn(answer, mine)
        self.assertNotIn(note, mine)
        self.assertIn(note, theirs)
