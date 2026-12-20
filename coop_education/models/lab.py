# -*- coding: utf-8 -*-
"""Практические лабораторные и попытки их выполнения.

Odoo хранит задания и результаты. Код передаётся по закрытому каналу
в отдельный Runner; проверка критериев лабораторной выполняется отдельным этапом.
"""
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import html
import json
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


# Suite identifiers are an allowlist shared with the separately hosted Runner.
TRUSTED_SUITES = {
    'LAB-01': {
        'version': 'lab-01-v1',
        'check_ids': (
            'interface', 'successful_completion', 'step_budget', 'time_budget',
            'token_budget', 'cost_budget', 'zero_steps', 'invalid_results',
        ),
    },
    'LAB-02': {
        'version': 'lab-02-v1',
        'check_ids': (
            'interface', 'tool_selection', 'registered_tool_only', 'typed_arguments',
            'observation_returned', 'unknown_tool_rejected',
        ),
    },
    'LAB-03': {
        'version': 'lab-03-v1',
        'check_ids': (
            'interface', 'unknown_fields', 'required_and_types',
            'business_constraints', 'permissions', 'invalid_never_executes',
            'valid_observation',
        ),
    },
    'LAB-04': {
        'version': 'lab-04-v1',
        'check_ids': (
            'interface', 'error_classification', 'transient_retry',
            'permanent_no_retry', 'retry_ceiling', 'idempotent_side_effect',
            'recovery_rate',
        ),
    },
    'LAB-05': {
        'version': 'lab-05-v1',
        'check_ids': (
            'interface', 'file_roundtrip', 'immutable_goal',
            'single_in_progress', 'completed_has_result', 'invalid_plan_rejected',
        ),
    },
    'LAB-06': {'version': 'lab-06-v1', 'check_ids': ('interface', 'machine_first', 'critic_context', 'structured_findings', 'iteration_limit', 'machine_gate')},
    'LAB-07': {'version': 'lab-07-v1', 'check_ids': ('interface', 'preserve_state', 'budget', 'decision_loss', 'no_unneeded_compaction')},
    'LAB-08': {'version': 'lab-08-v1', 'check_ids': ('interface', 'completed_only', 'relevance', 'bounded_context', 'step_effect')},
    'LAB-09': {'version': 'lab-09-v1', 'check_ids': ('interface', 'repeatable', 'provenance', 'recall', 'deletion_effect')},
    'LAB-10': {'version': 'lab-10-v1', 'check_ids': ('interface', 'two_clients', 'tools_list', 'allowed_read', 'path_traversal')},
    'LAB-11': {'version': 'lab-11-v1', 'check_ids': ('interface', 'ranking', 'provenance', 'citation_required', 'citation_source')},
    'LAB-12': {'version': 'lab-12-v1', 'check_ids': ('interface', 'non_root', 'isolation', 'resource_limits', 'unsafe_report_rejected')},
    'LAB-13': {'version': 'lab-13-v1', 'check_ids': ('interface', 'unique_cases', 'pass_rate', 'wilson_interval', 'regression_gate')},
    'LAB-14': {'version': 'lab-14-v1', 'check_ids': ('interface', 'run_id', 'trace_link', 'redaction', 'span_ids')},
    'LAB-15': {'version': 'lab-15-v1', 'check_ids': ('interface', 'role_routing', 'supervisor_budget', 'unavailable_role', 'comparison')},
    'LAB-16': {'version': 'lab-16-v1', 'check_ids': ('interface', 'untrusted_boundary', 'injection_detection', 'benign_content', 'permission_boundary')},
    'LAB-17': {'version': 'lab-17-v1', 'check_ids': ('interface', 'cache_hit', 'versioned_cache', 'budget_stop', 'cost_per_success')},
    'LAB-18': {'version': 'lab-18-v1', 'check_ids': ('interface', 'versioned_load', 'trace_binding', 'changelog', 'golden_gate')},
    'LAB-19': {'version': 'lab-19-v1', 'check_ids': ('interface', 'configurable', 'metrics_compare', 'rollback_gate', 'one_command_rollback')},
    'LAB-20': {'version': 'lab-20-v1', 'check_ids': ('interface', 'taxonomy', 'coverage_30', 'explanations', 'unknown_safe')},
}


class CoopEducationLab(models.Model):
    _name = 'coop.education.lab'
    _description = 'Лабораторная работа'
    _order = 'sequence, id'

    name = fields.Char(string='Название', required=True, translate=True)
    code = fields.Char(string='Код лабораторной', required=True, index=True)
    sequence = fields.Integer(default=10, index=True)
    active = fields.Boolean(default=True)
    state = fields.Selection([
        ('draft', 'Черновик'),
        ('published', 'Опубликована'),
        ('archived', 'В архиве'),
    ], string='Состояние', default='draft', required=True, index=True)

    channel_id = fields.Many2one(
        'slide.channel', string='Курс', required=True, ondelete='cascade', index=True)
    slide_id = fields.Many2one(
        'slide.slide', string='Урок курса', ondelete='set null', index=True,
        domain="[('channel_id', '=', channel_id)]")

    summary = fields.Text(string='Краткое описание', translate=True)
    instructions = fields.Html(string='Условие и требования', sanitize=True, translate=True)
    starter_code = fields.Text(string='Стартовый код')
    solution_template = fields.Text(string='Шаблон решения')
    expected_result = fields.Text(string='Ожидаемый результат', translate=True)
    hint = fields.Html(string='Подсказка', sanitize=True, translate=True)

    points = fields.Integer(string='Баллы', default=100)
    max_attempts = fields.Integer(string='Максимум попыток', default=0,
                                  help='0 — без ограничения.')
    time_limit_seconds = fields.Integer(string='Лимит времени, секунд', default=5)
    memory_limit_mb = fields.Integer(string='Лимит памяти, МБ', default=128)

    attempt_ids = fields.One2many(
        'coop.education.attempt', 'lab_id', string='Попытки')
    attempt_count = fields.Integer(
        string='Всего попыток', compute='_compute_attempt_stats')
    completed_count = fields.Integer(
        string='Успешных решений', compute='_compute_attempt_stats')

    _sql_constraints = [
        ('lab_code_channel_uniq', 'unique(channel_id, code)',
         'Код лабораторной должен быть уникальным внутри курса.'),
        ('lab_points_nonnegative', 'CHECK(points >= 0)',
         'Количество баллов не может быть отрицательным.'),
        ('lab_attempts_nonnegative', 'CHECK(max_attempts >= 0)',
         'Количество попыток не может быть отрицательным.'),
        ('lab_time_positive', 'CHECK(time_limit_seconds > 0)',
         'Лимит времени должен быть больше нуля.'),
        ('lab_memory_positive', 'CHECK(memory_limit_mb > 0)',
         'Лимит памяти должен быть больше нуля.'),
    ]

    @api.depends('attempt_ids.state')
    def _compute_attempt_stats(self):
        for lab in self:
            lab.attempt_count = len(lab.attempt_ids)
            lab.completed_count = len(
                lab.attempt_ids.filtered(lambda attempt: attempt.state == 'passed'))

    @api.constrains('slide_id', 'channel_id')
    def _check_slide_channel(self):
        for lab in self:
            if lab.slide_id and lab.slide_id.channel_id != lab.channel_id:
                raise ValidationError(
                    _('Урок должен принадлежать тому же курсу, что и лабораторная.'))


class CoopEducationAttempt(models.Model):
    _name = 'coop.education.attempt'
    _description = 'Попытка выполнения лабораторной'
    _order = 'create_date desc, id desc'

    lab_id = fields.Many2one(
        'coop.education.lab', string='Лабораторная', required=True,
        ondelete='restrict', index=True)
    user_id = fields.Many2one(
        'res.users', string='Студент', required=True,
        default=lambda self: self.env.user, index=True, ondelete='restrict')
    source_code = fields.Text(string='Код решения', required=True)
    state = fields.Selection([
        ('submitted', 'Отправлено'),
        ('queued', 'В очереди'),
        ('running', 'Проверяется'),
        ('executed', 'Код выполнен — ожидает оценки'),
        ('passed', 'Пройдено'),
        ('failed', 'Не пройдено'),
        ('error', 'Ошибка проверки'),
    ], string='Статус', default='submitted', required=True, index=True)

    submitted_at = fields.Datetime(
        string='Отправлено', default=fields.Datetime.now, required=True, index=True)
    started_at = fields.Datetime(string='Запущено', index=True)
    finished_at = fields.Datetime(string='Проверено')
    score = fields.Float(string='Баллы', default=0)
    feedback = fields.Html(string='Обратная связь', sanitize=True)
    stdout = fields.Text(string='Вывод программы')
    stderr = fields.Text(string='Сообщение об ошибке')
    execution_time_ms = fields.Integer(string='Время выполнения, мс')
    runner_job_id = fields.Char(string='Идентификатор задания Runner', index=True)
    evaluation_status = fields.Selection([
        ('pending', 'Ожидает автоматической проверки'),
        ('graded', 'Оценено'),
        ('not_available', 'Набор тестов пока не подключён'),
    ], string='Статус оценки', default='pending', required=True, index=True)
    karma_processed = fields.Boolean(string='Баллы платформы начислены', default=False, readonly=True, copy=False, index=True)
    karma_gain = fields.Integer(string='Начислено баллов платформы', default=0, readonly=True, copy=False)
    checks_passed = fields.Integer(string='Пройдено проверок', default=0)
    checks_total = fields.Integer(string='Всего проверок', default=0)
    evaluation_details = fields.Html(string='Результаты проверок', sanitize=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Студент может только отправить новую попытку, а не подделать результат."""
        prepared = []
        labs_by_id = {}
        for incoming in vals_list:
            vals = dict(incoming)
            lab = self.env['coop.education.lab'].browse(vals.get('lab_id')).exists()
            if not lab or not lab.active or lab.state != 'published' or not lab.channel_id.is_published:
                raise ValidationError(_('Эта лабораторная сейчас недоступна для сдачи.'))
            source_code = vals.get('source_code') or ''
            if not isinstance(source_code, str) or len(source_code.encode('utf-8')) > 100_000:
                raise ValidationError(_('Решение слишком большое: максимум 100 000 байт.'))
            labs_by_id[lab.id] = lab
            vals.update({
                'user_id': self.env.user.id,
                'state': 'submitted',
                'score': 0,
                'feedback': False,
                'stdout': False,
                'stderr': False,
                'execution_time_ms': 0,
                'runner_job_id': False,
                'evaluation_status': 'pending',
                'karma_processed': False,
                'karma_gain': 0,
                'checks_passed': 0,
                'checks_total': 0,
                'evaluation_details': False,
                'submitted_at': fields.Datetime.now(),
                'started_at': False,
                'finished_at': False,
            })
            prepared.append(vals)

        # Serialize submissions per lab. Without a row lock, two simultaneous
        # requests can both observe the same remaining-attempt count.
        for lab_id in sorted(labs_by_id):
            self.env.cr.execute(
                "SELECT id FROM coop_education_lab WHERE id = %s FOR UPDATE",
                [lab_id],
            )

        requested_by_lab = {}
        for vals in prepared:
            lab_id = vals['lab_id']
            requested_by_lab[lab_id] = requested_by_lab.get(lab_id, 0) + 1

        for lab_id, requested_count in requested_by_lab.items():
            lab = labs_by_id[lab_id]
            if not lab.max_attempts:
                continue
            existing_count = self.search_count([
                ('lab_id', '=', lab_id), ('user_id', '=', self.env.user.id)])
            if existing_count + requested_count > lab.max_attempts:
                raise ValidationError(_('Вы использовали все попытки для этой лабораторной.'))

        return super().create(prepared)


    @api.model
    def _cron_recover_stale_attempts(self):
        """Close attempts whose Runner call was interrupted; never retry uncertain executions."""
        now = fields.Datetime.now()
        cutoff = fields.Datetime.to_datetime(now) - timedelta(minutes=10)
        candidates = self.sudo().search(
            [('state', '=', 'running')],
            order='started_at, id',
            limit=200,
        )
        recovered = 0
        for attempt in candidates:
            started = fields.Datetime.to_datetime(attempt.started_at or attempt.submitted_at)
            if not started or started >= cutoff:
                continue
            attempt.write({
                'state': 'error',
                'finished_at': now,
                'score': 0,
                'stderr': 'Runner не вернул результат за отведённое время. Автоматический повтор не выполнялся.',
                'feedback': (
                    '<p>Проверка прервалась без подтверждённого результата. '
                    'Автоматический повтор не выполнялся, чтобы не запускать один код повторно. '
                    'Отправьте новую попытку.</p>'
                ),
            })
            recovered += 1
        return recovered

    @api.model
    def _cron_run_pending_attempts(self):
        """Dispatch a small batch to the separately hosted, authenticated Runner.

        A process exit alone never passes a lab; only a complete trusted suite
        response can produce a grade. Stale running attempts are closed first.
        """
        self._cron_recover_stale_attempts()
        params = self.env['ir.config_parameter'].sudo()
        runner_url = (params.get_param('coop_education.runner_url') or '').strip().rstrip('/')
        runner_token = (params.get_param('coop_education.runner_token') or '').strip()
        if not runner_url or not runner_token:
            return

        pending = self.sudo().search(
            [('state', '=', 'submitted')],
            order='submitted_at, id',
            limit=3,
        )
        for attempt in pending:
            attempt.write({'state': 'running', 'started_at': fields.Datetime.now()})
            lab = attempt.lab_id
            suite = TRUSTED_SUITES.get(lab.code)
            payload_values = {
                'source_code': attempt.source_code,
                'time_limit_seconds': min(max(lab.time_limit_seconds, 1), 15),
                'memory_limit_mb': min(max(lab.memory_limit_mb, 32), 128),
            }
            if suite:
                payload_values.update({
                    'lab_code': lab.code,
                    'suite_version': suite['version'],
                })
            payload = json.dumps(payload_values).encode('utf-8')
            request = Request(
                runner_url + '/v1/execute',
                data=payload,
                headers={
                    'Authorization': 'Bearer ' + runner_token,
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                },
                method='POST',
            )
            try:
                with urlopen(request, timeout=min(max(lab.time_limit_seconds, 1), 15) + 8) as response:
                    response_body = response.read(200_001)
                if len(response_body) > 200_000:
                    raise ValueError('Runner response is too large')
                result = json.loads(response_body.decode('utf-8'))
                if not isinstance(result, dict):
                    raise ValueError('Invalid Runner response')
                status_value = result.get('status')
                exit_code = result.get('exit_code')
                stdout = result.get('stdout', '')
                stderr = result.get('stderr', '')
                execution_time_ms = result.get('execution_time_ms', 0)
                if (
                    status_value not in ('completed', 'failed')
                    or isinstance(exit_code, bool) or not isinstance(exit_code, int)
                    or not isinstance(stdout, str) or len(stdout.encode('utf-8')) > 32_000
                    or not isinstance(stderr, str) or len(stderr.encode('utf-8')) > 32_000
                    or isinstance(execution_time_ms, bool)
                    or not isinstance(execution_time_ms, int)
                    or not 0 <= execution_time_ms <= 60_000
                ):
                    raise ValueError('Invalid Runner response fields')
                state = 'executed' if status_value == 'completed' and exit_code == 0 else 'failed'
                write_values = {
                    'state': state,
                    'finished_at': fields.Datetime.now(),
                    'stdout': stdout,
                    'stderr': stderr,
                    'execution_time_ms': execution_time_ms,
                    'score': 0,
                    'evaluation_status': 'not_available' if state == 'executed' else 'pending',
                    'checks_passed': 0,
                    'checks_total': 0,
                    'evaluation_details': False,
                    'feedback': (
                        '<p>Код выполнен, но для этой лабораторной ещё не подключён '
                        'доверенный набор приёмочных тестов. Баллы пока не начислены.</p>'
                        if state == 'executed'
                        else '<p>Программа завершилась с ошибкой. Проверьте вывод и исправьте решение.</p>'
                    ),
                }

                # Never award points from exit_code/stdout. Only a complete, trusted
                # suite result for a server-allowlisted lab can produce a grade.
                evaluation = result.get('evaluation')
                if state == 'executed' and suite and evaluation is None:
                    raise ValueError('Trusted acceptance suite result is missing')
                if state == 'executed' and evaluation is not None:
                    if not suite or not isinstance(evaluation, dict):
                        raise ValueError('Unexpected evaluation payload')
                    if evaluation.get('suite_version') != suite['version']:
                        raise ValueError('Unknown acceptance suite version')
                    checks = evaluation.get('checks')
                    expected_ids = suite['check_ids']
                    if not isinstance(checks, list) or len(checks) != len(expected_ids):
                        raise ValueError('Invalid acceptance checks')
                    by_id = {}
                    for check in checks:
                        if not isinstance(check, dict):
                            raise ValueError('Invalid acceptance check')
                        check_id = check.get('id')
                        passed = check.get('passed')
                        message = check.get('message', '')
                        if (
                            check_id not in expected_ids or check_id in by_id
                            or not isinstance(passed, bool)
                            or not isinstance(message, str) or len(message) > 500
                        ):
                            raise ValueError('Invalid acceptance check fields')
                        by_id[check_id] = (passed, message)
                    if set(by_id) != set(expected_ids):
                        raise ValueError('Acceptance suite returned an incomplete check set')

                    passed_count = sum(1 for check_id in expected_ids if by_id[check_id][0])
                    total_count = len(expected_ids)
                    awarded = round(lab.points * passed_count / total_count, 2)
                    all_passed = passed_count == total_count
                    rows = ''.join(
                        '<li>%s — %s%s</li>' % (
                            html.escape(check_id),
                            'пройдено' if by_id[check_id][0] else 'не пройдено',
                            ': ' + html.escape(by_id[check_id][1]) if by_id[check_id][1] else '',
                        )
                        for check_id in expected_ids
                    )
                    karma_gain = attempt._award_lab_karma(awarded)
                    write_values.update({
                        'state': 'passed' if all_passed else 'failed',
                        'karma_processed': True,
                        'karma_gain': karma_gain,
                        'score': awarded,
                        'evaluation_status': 'graded',
                        'checks_passed': passed_count,
                        'checks_total': total_count,
                        'evaluation_details': '<ul>%s</ul>' % rows,
                        'feedback': (
                            '<p>Проверка завершена: %s из %s. Начислено %s из %s баллов.</p>'
                            % (passed_count, total_count, awarded, lab.points)
                        ),
                    })
                attempt.write(write_values)
            except HTTPError as error:
                # A full Runner queue is transient: keep the submission pending.
                if error.code == 429:
                    attempt.write({'state': 'submitted', 'started_at': False})
                    continue
                attempt.write({
                    'state': 'error',
                    'finished_at': fields.Datetime.now(),
                    'stderr': 'Runner недоступен или вернул некорректный ответ.',
                    'feedback': '<p>%s</p>' % html.escape(type(error).__name__),
                })
            except (URLError, TimeoutError, ValueError, TypeError, KeyError, OverflowError, OSError) as error:
                # Do not expose the token or internal Runner URL to students.
                attempt.write({
                    'state': 'error',
                    'finished_at': fields.Datetime.now(),
                    'stderr': 'Runner недоступен или вернул некорректный ответ.',
                    'feedback': '<p>%s</p>' % html.escape(type(error).__name__),
                })

    _sql_constraints = [
        ('attempt_score_nonnegative', 'CHECK(score >= 0)',
         'Баллы не могут быть отрицательными.'),
        ('attempt_runtime_nonnegative', 'CHECK(execution_time_ms >= 0)',
         'Время выполнения не может быть отрицательным.'),
    ]

    @api.constrains('source_code')
    def _check_source_code_size(self):
        for attempt in self:
            if len((attempt.source_code or '').encode('utf-8')) > 100_000:
                raise ValidationError(
                    _('Решение слишком большое: максимум 100 000 байт.'))

    def _award_lab_karma(self, score):
        """Credit only an improvement over the student's previous best lab score.

        The lab row serializes awards for the same student/lab. The attempt row
        makes the operation idempotent if the grading path is ever re-entered.
        Karma and the attempt grade are written in the same database transaction.
        """
        self.ensure_one()
        self.env.cr.execute(
            "SELECT id FROM coop_education_lab WHERE id = %s FOR UPDATE",
            [self.lab_id.id],
        )
        self.env.cr.execute(
            "SELECT id FROM coop_education_attempt WHERE id = %s FOR UPDATE",
            [self.id],
        )
        self.invalidate_recordset(['karma_processed', 'karma_gain'])
        if self.karma_processed:
            return self.karma_gain

        self.env.cr.execute(
            """
            SELECT COALESCE(MAX(score), 0)
              FROM coop_education_attempt
             WHERE lab_id = %s
               AND user_id = %s
               AND evaluation_status = 'graded'
               AND id != %s
            """,
            [self.lab_id.id, self.user_id.id, self.id],
        )
        previous_best = self.env.cr.fetchone()[0] or 0
        # Odoo's standard gamification karma is an integer. Round cumulative
        # best scores, then credit only the positive difference.
        current_points = int(float(score) + 0.5)
        previous_points = int(float(previous_best) + 0.5)
        gain = max(0, current_points - previous_points)
        if gain:
            self.user_id._add_karma(
                gain,
                source=self,
                reason=_('Laboratory achievement'),
            )
        self.write({
            'karma_processed': True,
            'karma_gain': gain,
        })
        return gain

    @api.constrains('lab_id', 'score')
    def _check_score_limit(self):
        for attempt in self:
            if attempt.lab_id and attempt.score > attempt.lab_id.points:
                raise ValidationError(
                    _('Баллы за попытку не могут превышать баллы лабораторной.'))
