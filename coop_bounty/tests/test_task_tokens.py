# -*- coding: utf-8 -*-
from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .test_bounty_payment import BountyCase


@tagged('post_install', '-at_install')
class TestTaskTokens(BountyCase):
    """Токены исполнителю задачи в управлении проектом (№ 485)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = [(4, cls.env.ref('project.group_project_manager').id)]
        cls.user.group_ids = groups
        base = [(4, cls.env.ref('base.group_user').id)]
        cls.boss = cls.env['res.users'].create({
            'name': 'Менеджер проверочный', 'login': 'token_boss', 'group_ids': base + groups})
        cls.mate = cls.env['res.users'].create({
            'name': 'Второй проверочный', 'login': 'token_mate', 'group_ids': base + groups})
        cls.work = cls.env['project.project'].create({
            'name': 'Работа пекарни', 'user_id': cls.boss.id})
        cls.project.project_id = cls.work
        cls.Move = cls.env['coop.project.token.move']

    def _task(self, tokens=300, users=None, project=None, name='Испечь хлеб', emission=False):
        return self.env['project.task'].with_user(self.boss).with_context(
            coop_no_emission=not emission).create({
            'name': name, 'project_id': (project or self.work).id,
            'coop_tokens': tokens, 'user_ids': [(6, 0, (users or self.user).ids)]})

    def _moves(self, task):
        return self.Move.search([('work_task_id', '=', task.id)])

    def test_manager_done_pays_once(self):
        task = self._task()
        task.write({'state': '1_done'})
        self.assertEqual(self._moves(task).mapped('amount'), [300])
        self.assertEqual(self._moves(task).partner_id, self.person)
        task.write({'state': '01_in_progress'})
        task.write({'state': '1_done'})
        self.assertEqual(task.coop_tokens_paid, 300)
        self.assertEqual(len(self._moves(task)), 1)
        self.project.invalidate_recordset()
        self.assertEqual(self.project.coop_bounty_free, 49700)
        with self.assertRaises(UserError):
            task.coop_tokens = 900
        with self.assertRaises(UserError):
            task.user_ids = self.mate
        self.assertIn('300', self.work.with_user(self.boss).coop_an_tokens)

    def test_executor_cannot_pay_himself(self):
        task = self._task()
        mine = task.with_user(self.user)
        with self.assertRaises(UserError):
            mine.coop_tokens = 5000
        mine.write({'state': '1_done'})
        self.assertFalse(self._moves(task))
        self.assertTrue(mine.coop_token_waits)
        with self.assertRaises(UserError):
            mine.action_coop_tokens_accept()
        task.action_coop_tokens_accept()
        self.assertEqual(task.coop_tokens_paid, 300)

    def test_executor_required(self):
        task = self._task()
        with self.assertRaises(ValidationError):
            task.user_ids = [(5,)]
        bare = self.env['project.task'].with_user(self.boss).create({
            'name': 'Без исполнителя', 'project_id': self.work.id, 'user_ids': [(5,)]})
        self.assertEqual(bare.user_ids, self.boss)

    def test_split_and_limit(self):
        task = self._task(tokens=101, users=self.user | self.mate)
        task.write({'state': '1_done'})
        self.assertEqual(sorted(self._moves(task).mapped('amount')), [50, 51])
        big = self._task(tokens=60000)
        big.write({'state': '1_done'})
        self.assertFalse(big.coop_tokens_paid)
        with self.assertRaises(UserError):
            big.action_coop_tokens_accept()

    def _ours(self):
        ours = self.Task._coop_our_project()
        work = self.env['project.project'].create({'name': 'Доска', 'user_id': self.boss.id})
        ours.project_id = work
        # Принимает член рабочей группы платформы (решение 714 п. 8).
        Membership = self.env['coop.membership'].sudo()
        group = Membership.search([('role', '=', 'platform'), ('state', '=', 'active')], limit=1)
        Membership.create({'partner_id': self.boss.partner_id.id, 'role': 'platform',
                           'organization_id': group.organization_id.id or self.env.company.partner_id.id,
                           'state': 'active', 'has_vote': False,
                           'admission_basis': 'Решение рабочей группы'})
        return ours, work

    def test_our_project_accepted_by_working_group(self):
        """Менеджер доски не из рабочей группы выпуск не делает (714 п. 8)."""
        _ours, work = self._ours()
        work.user_id = self.mate
        task = self._task(project=work)
        task.with_user(self.mate).write({'state': '1_done'})
        self.assertFalse(task.coop_tokens_paid)
        with self.assertRaises(UserError):
            task.with_user(self.mate).action_coop_tokens_accept()
        task.with_user(self.boss).action_coop_tokens_accept()
        self.assertEqual(task.coop_tokens_paid, 300)

    def test_our_project_from_fund(self):
        _ours, work = self._ours()
        task = self._task(project=work)
        task.write({'state': '1_done'})
        bounty = self.Task.search([('work_task_id', '=', task.id)])
        self.assertEqual((bounty.state, bounty.assignee_id, bounty.paid_amount),
                         ('accepted', self.person, 300))
        self.fund.invalidate_recordset()
        self.assertEqual(self.fund.paid, 300)
        self.assertEqual(self.person.coop_token_balance, 300)
        # Предела нет (решение 714): сумма больше прежнего фонда — выпускается.
        big = self._task(project=work, tokens=900000)
        big.write({'state': '1_done'})
        self.assertEqual(big.coop_tokens_paid, 900000)
        self.fund.invalidate_recordset()
        self.assertEqual(self.fund.paid, 900300)

    def test_our_project_published_task(self):
        ours, work = self._ours()
        bounty = self._platform_task(project_id=ours.id, coop_source_ref='vault:99901')
        bounty.action_publish()
        task = self._task(project=work, tokens=0, name='99901. Задача списка')
        task._coop_tokens_adopt()
        self.assertEqual(task.coop_tokens, 300)
        task.coop_tokens = 400
        task.write({'state': '1_done'})
        self.fund.invalidate_recordset()
        self.assertEqual((bounty.state, bounty.paid_amount, self.fund.reserved), ('accepted', 400, 0))
        self.assertEqual(self.Task.search_count([('coop_source_ref', '=', 'vault:99901')]), 1)

    def test_emission_on_create(self):
        task = self._task(tokens=700, emission=True)
        self.assertEqual((self.project.coop_bounty_token_limit, task.coop_tokens_emitted), (50700, 700))
        task.coop_tokens = 1000
        self.assertEqual(self.project.coop_bounty_token_limit, 51000)
        task.coop_tokens = 400
        self.assertEqual((self.project.coop_bounty_token_limit, task.coop_tokens_emitted), (50400, 400))
        _ours, work = self._ours()
        # Наш проект выпускает при приёмке, а не при создании (решение 714).
        ours_task = self._task(tokens=5000, project=work, emission=True)
        self.assertEqual(ours_task.coop_tokens_emitted, 0)
        ours_task.write({'state': '1_done'})
        self.assertEqual(ours_task.coop_tokens_paid, 5000)
        self.fund.invalidate_recordset()
        self.assertEqual(self.fund.issued, 5000)
        # Оценка прежней задачи, под которую не выпускали, фонд не уменьшает.
        old = self._task(tokens=300)
        old.with_context(coop_no_emission=False).coop_tokens = 100
        self.assertEqual(self.project.coop_bounty_token_limit, 50400)

    def test_cancel_withdraws(self):
        limit = lambda: self.project.coop_bounty_token_limit
        task = self._task(tokens=700, emission=True)
        task.write({'state': '1_canceled'})
        self.assertEqual((limit(), task.coop_tokens_emitted), (50000, 0))
        task.coop_tokens = 900
        task.write({'state': '01_in_progress'})
        self.assertEqual((limit(), task.coop_tokens_emitted), (50900, 900))
        task.active = False
        self.assertEqual(limit(), 50000)
        task.active = True
        self.assertEqual(limit(), 50900)
        task.unlink()
        self.assertEqual(limit(), 50000)
        # Под прежнюю задачу не выпускали — изымать нечего; оплаченная не трогается.
        self._task(tokens=300).write({'state': '1_canceled'})
        paid = self._task(tokens=200, emission=True)
        paid.write({'state': '1_done'})
        paid.write({'state': '1_canceled'})
        self.assertEqual(limit(), 50200)
        _ours, work = self._ours()
        own = self._task(tokens=5000, project=work, emission=True)
        own.write({'state': '1_canceled'})
        self.assertEqual((own.coop_tokens_emitted, own.coop_tokens_withdrawn), (0, 0))

    def test_crowd_emission(self):
        self.boss.group_ids = [(4, self.env.ref('coop_bounty.group_coop_community_manager').id)]
        values = {'name': 'Задача платформы', 'reward_tokens': 5000,
                  'payer_id': self.env.company.partner_id.id,
                  'allowed_method_ids': [(6, 0, [self.m['tokens'].id])],
                  'criterion_ids': [(0, 0, {'name': 'Готово'})]}
        Crowd = self.Task.with_user(self.boss)
        task = Crowd.create(values)
        # Задача платформы выпускает при приёмке (решение 714).
        self.assertEqual((task.coop_emission, task.coop_tokens_emitted), (False, 0))
        task.reward_tokens = 4000
        task.action_publish()
        self.fund.invalidate_recordset()
        self.assertEqual((self.fund.reserved, self.fund.issued), (4000, 0))
        task.action_cancel()
        self.assertEqual(self.fund.reserved, 0)
        own = Crowd.create(dict(values, payer_id=self.org.id, project_id=self.project.id,
                                allowed_method_ids=[(6, 0, [self.m['project_tokens'].id])]))
        self.assertEqual(self.project.coop_bounty_token_limit, 55000)
        own.unlink()
        self.assertEqual(self.project.coop_bounty_token_limit, 50000)
        # Система и список платформы не выпускают.
        self.assertFalse(self._platform_task().coop_emission)

    def test_token_kind_has_note(self):
        """У каждого из семи видов токена — пояснение (решение 702)."""
        for kind, _label in self.project._fields['coop_token_kind'].selection:
            self.project.coop_token_kind = kind
            self.assertTrue(self.project.coop_token_kind_note, kind)

    def _accrue(self, amount, date, **extra):
        return self.Move.create(dict({
            'project_id': self.project.id, 'partner_id': self.person.id,
            'amount': amount, 'date': date}, **extra))

    def test_vesting_by_months(self):
        """12 000: три месяца закрыто, потом по тысяче в месяц (703)."""
        self.project.write({'coop_token_kind': 'share', 'coop_vest': True,
                            'coop_vest_cliff': 3, 'coop_vest_months': 12})
        move = self._accrue(12000, '2026-01-10')
        for day, expected in (('2026-04-09', 0), ('2026-04-10', 0), ('2026-05-10', 1000),
                              ('2027-04-09', 11000), ('2027-04-10', 12000), ('2028-01-01', 12000)):
            self.assertEqual(move._coop_unlocked(fields.Date.to_date(day)), expected, day)
        # Настройка сменилась — прежнее начисление по прежнему сроку.
        self.project.coop_vest = False
        self.assertEqual(move._coop_unlocked(fields.Date.to_date('2026-05-10')), 1000)

    def test_batch_take_use_cancel(self):
        self.project.coop_token_kind = 'claim'
        self._accrue(500, fields.Date.today())
        batch = self.env['coop.project.token.batch'].create({
            'project_id': self.project.id, 'name': 'Каравай', 'quantity': 2, 'price': 200,
            'date_to': fields.Date.today()})
        mine = batch.with_user(self.user)
        mine.action_take()
        mine.action_take()
        self.assertEqual((batch.left, self.project._coop_holder_balance(self.person)), (0, (100, 100)))
        with self.assertRaises(UserError):
            mine.action_take()
        # Начисленное не уменьшается оттого, что токены погашены.
        self.project.invalidate_recordset()
        self.assertEqual(self.project.coop_token_issued, 500)
        first, second = batch.ticket_ids.sorted('number')
        with self.assertRaises(AccessError):
            first.with_user(self.user).action_use()
        first.action_use()
        second.action_cancel()
        self.assertEqual(first.state, 'used')
        self.assertEqual(self.project._coop_holder_balance(self.person), (300, 300))
        with self.assertRaises(UserError):
            second.action_cancel()
        with self.assertRaises(UserError):
            batch.price = 10

    def test_batch_only_for_claim(self):
        self.project.coop_token_kind = 'utility'
        with self.assertRaises(ValidationError):
            self.env['coop.project.token.batch'].create({
                'project_id': self.project.id, 'name': 'Каравай', 'date_to': fields.Date.today()})

    def test_holders_and_kind_lock(self):
        """Держателей видят держатели и инициатор; вид после начисления — тот же."""
        self.project.coop_token_kind = 'utility'
        self.project.coop_token_kind = 'claim'
        self.Move.create({'project_id': self.project.id, 'partner_id': self.person.id, 'amount': 40})
        with self.assertRaises(ValidationError):
            self.project.coop_token_kind = 'debt'
        self.project.coop_token_kind = 'claim'
        Holder = self.env['coop.project.token.holder']
        domain = [('project_id', '=', self.project.id)]
        self.assertEqual(Holder.with_user(self.user).search(domain).mapped('amount'), [40])
        self.assertFalse(Holder.with_user(self.mate).search(domain))
        self.env.invalidate_all()
        self.project.sudo().state = 'frozen'
        seen = self.project.with_user(self.mate).read(['coop_holder_count', 'coop_holder_ids'])[0]
        self.assertEqual(seen['coop_holder_count'], 1)
        self.assertEqual(seen['coop_holder_ids'], [])
