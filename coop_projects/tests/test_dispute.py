# -*- coding: utf-8 -*-
"""Спор об оценке вклада (решение 710, задача № 499)."""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from ..models.coop_contribution_dispute import weighted_median
from .common import CoopProjectCase


@tagged('post_install', '-at_install')
class TestContributionDispute(CoopProjectCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.a = cls._make_person('Вкладчик Первый')
        cls.b = cls._make_person('Вкладчик Второй')
        cls.c = cls._make_person('Вкладчик Оспоренный')
        cls.outsider = cls._make_person('Посторонний Человек')

    def _setup(self, kind='cooperative', values=(100000, 50000, 50000)):
        project = self._make_project(state='gathering', required=300000)
        project.kind = kind
        today = fields.Date.context_today(project)
        made = []
        for who, value in zip((self.a, self.b, self.c), values):
            made.append(self.Contribution.create({
                'project_id': project.id, 'partner_id': who.partner_id.id,
                'kind': 'material', 'name': 'Вклад %s' % who.name,
                'value': value, 'state': 'accepted', 'accepted_on': today,
            }))
        return project, made[-1]

    def _open(self, contribution, value=20000, who=None):
        return contribution.with_user(who or self.a).action_coop_dispute(
            'Завышено втрое', value)

    def test_weighted_median(self):
        self.assertEqual(weighted_median([(20, 1), (30, 1), (50, 1)]), 30)
        self.assertEqual(weighted_median([(20, 1), (50, 1)]), 35)
        self.assertEqual(weighted_median([(20, 60), (30, 20), (50, 20)]), 20)
        self.assertIsNone(weighted_median([]))

    def test_one_head_one_vote_median(self):
        """Кооператив: голос у каждого вкладчика один, итог — медиана."""
        _project, disputed = self._setup('cooperative')
        dispute = self._open(disputed)
        self.assertTrue(disputed.in_dispute)
        self.assertEqual(disputed.value, 50000, 'на время спора — прежняя оценка')
        dispute.action_start_voting()
        dispute.with_user(self.a).action_vote(20000)
        dispute.with_user(self.b).action_vote(30000)
        dispute.with_user(self.c).action_vote(50000)
        self.assertEqual(dispute.state, 'decided')
        self.assertEqual(dispute.median_value, 30000)
        dispute.with_user(self.c).action_accept_median()
        self.assertEqual(disputed.value, 30000)
        self.assertEqual(dispute.outcome, 'median')
        self.assertFalse(disputed.in_dispute)

    def test_commercial_weight_by_share(self):
        """Коммерческий проект: вес голоса — доля; у первого половина и больше."""
        _project, disputed = self._setup('commercial', values=(300000, 50000, 50000))
        dispute = self._open(disputed)
        dispute.action_start_voting()
        dispute.with_user(self.a).action_vote(10000)
        dispute.with_user(self.b).action_vote(40000)
        dispute.with_user(self.c).action_vote(50000)
        self.assertEqual(dispute.weighting, 'share')
        self.assertEqual(dispute.median_value, 10000)

    def test_agree_in_talks(self):
        _project, disputed = self._setup()
        dispute = self._open(disputed, value=40000)
        dispute.with_user(self.c).action_agree()
        self.assertEqual(disputed.value, 40000)
        self.assertEqual(dispute.outcome, 'agreed')

    def test_who_may_dispute(self):
        _project, disputed = self._setup()
        with self.assertRaises(UserError):
            self._open(disputed, who=self.c)  # свой вклад
        with self.assertRaises(UserError):
            self._open(disputed, who=self.outsider)  # не вкладчик
        disputed.accepted_on = fields.Date.context_today(disputed) - timedelta(days=8)
        with self.assertRaises(UserError):
            self._open(disputed)  # окно 7 дней вышло

    def test_outsider_cannot_vote(self):
        _project, disputed = self._setup()
        dispute = self._open(disputed)
        dispute.action_start_voting()
        with self.assertRaises(UserError):
            dispute.with_user(self.outsider).action_vote(1)

    def test_appraisal_approved_or_rejected(self):
        """Вкладчик не согласен — своя оценка; принимающая сторона решает."""
        _project, disputed = self._setup()
        dispute = self._open(disputed)
        dispute.action_start_voting()
        dispute.with_user(self.a).action_vote(20000)
        dispute._close_voting()
        dispute.with_user(self.c).action_request_appraisal()
        dispute.with_user(self.c).action_submit_appraisal(45000)
        with self.assertRaises(UserError):
            dispute.with_user(self.b).action_approve_appraisal()
        dispute.with_user(self.initiator).action_approve_appraisal()
        self.assertEqual(disputed.value, 45000)

        _project, other = self._setup()
        dispute = self._open(other)
        dispute.action_start_voting()
        dispute.with_user(self.a).action_vote(20000)
        dispute._close_voting()
        dispute.with_user(self.c).action_request_appraisal()
        dispute.with_user(self.c).action_submit_appraisal(45000)
        dispute.with_user(self.initiator).action_reject_appraisal()
        self.assertEqual(other.state, 'declined')
        self.assertEqual(dispute.outcome, 'removed')

    def test_zero_median_removes(self):
        _project, disputed = self._setup()
        dispute = self._open(disputed, value=0)
        dispute.action_start_voting()
        dispute.with_user(self.a).action_vote(0)
        dispute._close_voting()
        dispute.with_user(self.c).action_accept_median()
        self.assertEqual(disputed.state, 'declined')

    def test_deadlines(self):
        """Вышел срок переговоров — голосование; вышел срок голосования без голосов — оценка остаётся."""
        _project, disputed = self._setup()
        dispute = self._open(disputed)
        past = fields.Date.context_today(dispute) - timedelta(days=1)
        dispute.deadline = past
        dispute._cron_deadlines()
        self.assertEqual(dispute.state, 'voting')
        dispute.deadline = past
        dispute._cron_deadlines()
        self.assertEqual(dispute.state, 'closed')
        self.assertEqual(dispute.outcome, 'kept')
        self.assertEqual(disputed.value, 50000)
