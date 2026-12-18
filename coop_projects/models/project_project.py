# -*- coding: utf-8 -*-
"""Штатный проект Odoo, дополненный суммой вкладов.

Расширение стояло в модуле вакансий: сумма вкладов понадобилась там
раньше всего — без неё не считалась доля исполнителя. Место было
временным и таким и названо в комментарии, но так и осталось: раздел
вакансий правил чужую модель, а раздел проектов о ней не знал.

Теперь расширение там, где ему место. Вакансии по-прежнему читают сумму,
но уже как потребитель, а не как хозяин.

Переопределение валюты, стоявшее рядом, снято: `project.project` в ядре
объявляет `currency_id` вычисляемым от компании (строка 96 в
`project/models/project_project.py`). Наша копия подменяла его обычным
полем со значением по умолчанию — то есть гасила расчёт ядра ради того
же самого результата.
"""
import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# Полномочия, с которыми член организации действует от её имени, — те же,
# что у `res.users.ACTING_POWERS` в coop_base.
_ACTING_POWERS = ('publish', 'deal', 'treasury', 'site')


class ProjectProject(models.Model):
    _inherit = 'project.project'

    coop_contribution_total = fields.Monetary(
        string='Сумма вкладов, ₽', currency_field='currency_id',
        help='Денежная оценка всех вкладов в проект: деньгами, ресурсами и '
             'трудом. От неё считается доля каждого участника.')
    coop_project_id = fields.One2many(
        'coop.project', 'project_id', string='Сбор вкладов',
        help='Обратная сторона связи: из какого сбора вырос этот проект. '
             'Пусто у проектов, заведённых напрямую в управлении.')

    coop_offer_new = fields.Integer(
        string='Новых заявок', compute='_compute_coop_offers')
    coop_offer_can = fields.Boolean(
        string='Разбирает заявки', compute='_compute_coop_offers')
    # Карточка сбора, из которого вырос проект: «Назад» со страницы
    # управления ведёт на неё (владелец 15.11.2026, № 455: «кнопка назад
    # ведёт в каталог проектов в модуле управление проектами … надо на
    # карточку проекта»), и по ней же блоки «Заявки» и «Аналитика» видны
    # каждому, кто открыл проект, а не одной команде.
    coop_card_id = fields.Many2one(
        'coop.project', string='Карточка проекта', compute='_compute_coop_offers')
    # Вид проекта — той же капсулой, что на карточке сбора (владелец
    # 16.11.2026, № 455: таблетка вида — «на обеих» карточках, одинаковая).
    # Через хранимую `coop_project_id`, а не `coop_card_id`: та не хранится,
    # и пересчёт при смене вида искал бы проекты по полю без столбца.
    coop_kind = fields.Selection(
        lambda self: self.env['coop.project']._fields['kind'].selection,
        string='Вид проекта', compute='_compute_coop_kind')

    @api.depends('coop_project_id.kind')
    def _compute_coop_kind(self):
        for project in self:
            project.coop_kind = project.coop_project_id[:1].kind

    @api.depends('coop_project_id', 'coop_project_id.new_offer_count',
                 'coop_project_id.coop_is_team', 'user_id')
    @api.depends_context('uid')
    def _compute_coop_offers(self):
        """Заявки на потребности разбирает менеджер проекта, и только он
        (владелец 15.11.2026). Менеджера нет — как прежде, команда сбора."""
        for project in self:
            if project.user_id:
                sources = project.coop_project_id if (
                    project.user_id == self.env.user) else project.coop_project_id.browse()
            else:
                sources = project.coop_project_id.filtered('coop_is_team')
            project.coop_offer_can = bool(sources)
            project.coop_offer_new = sum(sources.mapped('new_offer_count'))
            project.coop_card_id = project.coop_project_id[:1]

    # «Сведения» и «Настройки проекта» правит только менеджер проекта
    # (владелец 15.11.2026). Менеджера нет — как прежде, у кого есть права.
    coop_is_manager = fields.Boolean(compute='_compute_coop_is_manager')
    _COOP_FACTS = ('partner_id', 'partner_phone', 'partner_email', 'user_id',
                   'date_start', 'date', 'tag_ids')

    @api.depends('user_id')
    @api.depends_context('uid')
    def _compute_coop_is_manager(self):
        for project in self:
            project.coop_is_manager = (not project.user_id
                                       or project.user_id == self.env.user)

    def write(self, vals):
        if not self.env.su and set(vals) & set(self._COOP_FACTS):
            alien = self.filtered(lambda p: p.user_id and p.user_id != self.env.user)
            if alien:
                raise UserError(_(
                    'Сведения проекта «%(project)s» меняет только менеджер '
                    'проекта — %(manager)s.',
                    project=alien[0].name, manager=alien[0].user_id.name))
        return super().write(vals)

    # Фото и видео — с карточки сбора, той же каруселью, что на ней
    # (№ 455, владелец 15.11.2026: «блок описание есть но даже описания
    # нет, фото фото и тд»). Только смотреть: добавляют их на карточке.
    coop_media_data = fields.Json(
        string='Фото и видео', compute='_compute_coop_media_data')

    @api.depends('coop_project_id')
    @api.depends_context('uid')
    def _compute_coop_media_data(self):
        for project in self:
            card = project.coop_project_id[:1]
            data = dict(card.coop_media_data or {}) if card else {}
            if not (data.get('photos') or data.get('videos')):
                project.coop_media_data = False
                continue
            data['can_add'] = False
            project.coop_media_data = data

    coop_offers_json = fields.Json(
        string='Заявки на потребности', compute='_compute_coop_offers_json')
    coop_summary = fields.Json(
        string='Сводка', compute='_compute_coop_summary')
    coop_partner_is_manager = fields.Boolean(
        compute='_compute_coop_partner_is_manager')

    @api.depends('partner_id', 'user_id.partner_id')
    def _compute_coop_partner_is_manager(self):
        """Заказчик — сам менеджер проекта: в «Сведениях» имя одно, иначе
        ФИО стоит дважды подряд (владелец 14.11.2026)."""
        for project in self:
            project.coop_partner_is_manager = bool(
                project.partner_id and project.partner_id == project.user_id.partner_id)

    coop_an_money = fields.Html(
        string='Финансовые вклады', compute='_compute_coop_analytics',
        sanitize=False)
    coop_an_intangibles = fields.Html(
        string='НМА', compute='_compute_coop_analytics', sanitize=False)
    coop_an_cfa = fields.Html(
        string='ЦФА', compute='_compute_coop_analytics', sanitize=False)
    coop_an_deals = fields.Html(
        string='Контракты', compute='_compute_coop_analytics', sanitize=False)

    @api.depends('coop_project_id.contribution_ids.state',
                 'coop_project_id.contribution_ids.need_id',
                 'coop_project_id.coop_is_team')
    def _compute_coop_offers_json(self):
        """Разбор заявок на потребности — данные для страницы управления
        (образец `OffersReviewPage`, задача 395): слева потребности со
        счётчиками, справа карточки заявок выбранной."""
        contribution = self.env['coop.project.contribution']
        kinds = dict(contribution._fields['kind']._description_selection(self.env))
        bases = dict(contribution._fields['contribution_basis']._description_selection(self.env))
        forms = dict(contribution._fields['labour_form']._description_selection(self.env))
        for project in self:
            # Видят все, кто открыл проект (№ 455); разбирает — команда.
            team = project.coop_project_id.filtered('coop_is_team')[:1]
            source = team or project.coop_project_id[:1]
            if not source:
                project.coop_offers_json = False
                continue
            offers = source.contribution_ids.filtered('need_id')
            needs = source.need_ids | offers.mapped('need_id')
            # «Пай за строку» — доля стоимости строки в нужном всего;
            # «пай при принятии» — оценка к собранному вместе с ней: так
            # и считается пай принятого вклада (`_compute_share_percent`).
            required = source.required_total
            collected = source.contribution_total
            reviews = self._coop_offer_reviews(offers.mapped('partner_id'))
            out_needs, out_offers = [], []
            for need in needs.sorted('id'):
                mine = offers.filtered(lambda c: c.need_id == need)
                accepted = need.need_accepted_id
                kind = self._COOP_NEED_KINDS.get(need.resource_type, ('', 'package'))
                out_needs.append({
                    'id': need.id,
                    'name': need.name,
                    'kind': kind[0],
                    'icon': kind[1],
                    'line_share': round(need.price / required * 100, 1)
                    if required and need.price else 0,
                    'price': need.price_display or '',
                    'new': len(mine.filtered(lambda c: c.state == 'offered')),
                    'total': len(mine),
                    'closed': bool(accepted),
                    'closed_by': accepted.partner_id.name if accepted else '',
                })
            for c in offers.sorted(lambda c: (c.state != 'offered', -(c.id or 0))):
                who = c.partner_id
                # Одна основная специализация, как в образце: полный
                # перечень растягивал строку на три.
                role = (who.coop_specialization_id.name
                        if 'coop_specialization_id' in who._fields else '') or who.function or ''
                rating, review_count = reviews.get(who.id, (0, 0))
                out_offers.append({
                    'id': c.id,
                    'need_id': c.need_id.id,
                    'partner': who.name,
                    'partner_id': who.id,
                    'verified': bool(who.coop_verified) if 'coop_verified' in who._fields else False,
                    'role': ' · '.join(p for p in (role, who.city or '') if p),
                    'rating': rating,
                    'reviews': review_count,
                    'note': c.note or '',
                    'share_if': round(c.value / (collected + c.value) * 100, 1)
                    if c.value else 0,
                    'trust': c.partner_trust,
                    'deals': c.partner_deals_done,
                    'value': c.value,
                    'currency': c.currency_id.symbol or '',
                    'need_price': c.need_price,
                    'diff': c.value_diff,
                    'diff_label': c.value_diff_label or '',
                    'kind': kinds.get(c.kind, ''),
                    'basis': bases.get(c.contribution_basis, '')
                    if c.kind == 'money' else '',
                    'name': c.name or '',
                    'rate_note': c.rate_note or '',
                    'countered': bool(c.counter_rate),
                    'skill_id': c.skill_offer_id.id,
                    'skill': c.skill_offer_id.name or '',
                    'labour_form': forms.get(c.labour_form, '') if c.labour_form else '',
                    'offered_on': fields.Date.to_string(c.offered_on) if c.offered_on else '',
                    'state': c.state,
                    'share': c.share_percent,
                })
            project.coop_offers_json = {'needs': out_needs, 'offers': out_offers,
                                        'can_decide': project.coop_offer_can}

    # Вид потребности над её названием и значок в списке слева
    # (OffersReviewPage): подписи — как в образце, не «Материальный».
    _COOP_NEED_KINDS = {
        'material': ('Материалы', 'package'),
        'labour': ('Труд', 'tools'),
        'financial': ('Деньги', 'cash'),
    }

    def _coop_offer_reviews(self, partners):
        """Средняя оценка и число отзывов о людях из заявок — звёзды в
        карточке. Отзывы ведёт модуль сделок; нет его — звёзд нет."""
        if not partners or 'coop.deal.review' not in self.env:
            return {}
        Review = self.env['coop.deal.review'].sudo()
        domain = [('target_id', 'in', partners.ids)]
        if 'visible' in Review._fields:
            domain.append(('visible', '=', True))
        marks = {}
        for review in Review.search_read(domain, ['target_id', 'rating']):
            if review['rating']:
                marks.setdefault(review['target_id'][0], []).append(int(review['rating']))
        return {pid: (round(sum(m) / len(m), 1), len(m)) for pid, m in marks.items()}

    # Переходы строк «Сводки»: ключ строки -> метод проекта. Виджет
    # зовёт только `action_coop_summary_open` с ключом из этого списка.
    _COOP_SUMMARY_ACTIONS = {
        'status': 'project_update_all_action',
        'offers': 'action_coop_open_offers',
        'tasks': 'action_view_tasks',
        'miles': 'action_get_list_view',
        'plan': 'action_real_margin',
        'fact': 'action_real_margin',
        'hours': 'action_project_timesheets',
        'orders': 'action_view_sos',
        'invoices': 'action_open_project_invoices',
        'invoice_new': 'action_create_invoice',
    }

    @staticmethod
    def _coop_money(amount, currency):
        """«186 400,00 ₽» — разряды пробелом, копейки запятой, знак после."""
        text = '{:,.2f}'.format(amount or 0).replace(',', ' ').replace('.', ',')
        return '%s %s' % (text, currency.symbol or '') if currency else text

    @api.depends('coop_project_id.new_offer_count', 'task_count',
                 'closed_task_count', 'milestone_count',
                 'milestone_count_reached', 'last_update_status')
    def _compute_coop_summary(self):
        """«Сводка» в правой колонке над перепиской (WorkHeaderD, задача
        449): «Статус» плашкой, затем строки — значок, подпись, тонкая
        шкала, где есть доля, значение. Каждая строка — переход."""
        # Подписи — из дизайн-системы: у движка перевода этих значений нет.
        status = {'on_track': _('По графику'), 'at_risk': _('Под угрозой'),
                  'off_track': _('Отстаёт'), 'on_hold': _('На паузе'),
                  'done': _('Завершён')}
        user = self.env.user
        sales = user.has_group('sales_team.group_sale_salesman')
        books = user.has_group('account.group_account_readonly')
        for project in self:
            code = project.last_update_status or 'to_define'
            out = {'status': {'code': code,
                              'label': status.get(code, ''),
                              'action': 'status'},
                   'rows': []}
            rows = out['rows']

            def pct(part, whole):
                return round(100 * part / whole) if whole else 0

            source = project.coop_project_id.filtered('coop_is_team')[:1]
            if source:
                total = len(source.contribution_ids.filtered('need_id'))
                new = source.new_offer_count
                rows.append({'key': 'offers', 'icon': 'send', 'label': _('Заявки'),
                             'value': '%s' % total, 'new': new,
                             'new_label': _('%s новых', new) if new else '',
                             'pct': pct(new, total), 'tone': 'gold'})
            rows.append({'key': 'tasks', 'icon': 'list-check', 'label': _('Задачи'),
                         'value': '%s / %s' % (project.closed_task_count, project.task_count),
                         'pct': pct(project.closed_task_count, project.task_count)})
            if project.allow_milestones and project.milestone_count:
                rows.append({'key': 'miles', 'icon': 'flag', 'label': _('Вехи'),
                             'value': '%s / %s' % (project.milestone_count_reached, project.milestone_count),
                             'pct': pct(project.milestone_count_reached, project.milestone_count)})
            currency = project.currency_id
            if 'estimated_cost' in project._fields:
                plan, fact = project.estimated_cost, project.real_cost
                rows.append({'key': 'plan', 'icon': 'coin', 'label': _('Затраты, план'),
                             'value': self._coop_money(plan, currency)})
                rows.append({'key': 'fact', 'icon': 'coin', 'label': _('Затраты, факт'),
                             'value': self._coop_money(fact, currency),
                             'pct': min(pct(fact, plan), 100) if plan else None,
                             'tone': 'error' if plan and fact > plan else None})
            if project.allow_timesheets:
                rows.append({'key': 'hours', 'icon': 'clock', 'label': _('Табели'),
                             'value': '%s ч' % int(project.total_timesheet_time or 0)})
            if sales and 'sale_order_count' in project._fields:
                rows.append({'key': 'orders', 'icon': 'receipt', 'label': _('Заказы на продажу'),
                             'value': '%s' % project.sale_order_count})
            if books and 'invoice_count' in project._fields:
                to_bill = sales and project.has_any_so_to_invoice
                rows.append({'key': 'invoice_new' if to_bill else 'invoices',
                             'icon': 'file-invoice', 'label': _('Счета'),
                             'value': _('Выставить') if to_bill else '%s' % project.invoice_count,
                             'link': bool(to_bill)})
            project.coop_summary = out

    def action_coop_summary_open(self, key):
        """Переход из строки «Сводки» — тот же, что у бывшей кнопки-счётчика."""
        self.ensure_one()
        method = self._COOP_SUMMARY_ACTIONS.get(key)
        if not method or not hasattr(self, method):
            return False
        return getattr(self.with_context(active_id=self.id), method)()

    @api.depends('coop_project_id')
    def _compute_coop_analytics(self):
        """Аналитика сбора на странице управления — четыре переключателя
        образца 395. Блоки дают модули, что есть в базе; здесь их берём."""
        names = {'coop_an_money': 'analytics_money',
                 'coop_an_intangibles': 'analytics_intangibles',
                 'coop_an_cfa': 'analytics_cfa',
                 'coop_an_deals': 'analytics_deals'}
        for project in self:
            source = project.coop_project_id[:1]
            for mine, theirs in names.items():
                project[mine] = (source[theirs]
                                 if source and theirs in source._fields
                                 else False)

    def action_coop_open_offers(self):
        """Разбор заявок на потребности — из управления проектом: тот же
        канбан, что со страницы сбора (`coop.project.action_open_offers`)."""
        self.ensure_one()
        source = self.coop_project_id.filtered('coop_is_team')[:1]
        if not source:
            raise UserError(_('Заявки разбирает команда проекта.'))
        return source.action_open_offers()

    def action_coop_new_task(self):
        """Главная кнопка шапки «Задача» (образец WorkHeaderD, задача 449):
        новая задача этого проекта."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Новая задача'),
            'res_model': 'project.task',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
            'context': {'default_project_id': self.id},
        }

    # Общие этапы задач: xml-id в coop_projects -> название.
    _COOP_TASK_STAGES = [
        ('task_stage_idea', 'Идея'),
        ('task_stage_doing', 'В работе'),
        ('task_stage_review', 'На проверке'),
        ('task_stage_done', 'Готово'),
    ]

    @api.model
    def coop_adopt_task_stages(self):
        """Признать своими этапы, которые загрузчик завёл по названию.

        Из нескольких одноимённых берётся тот, к которому привязано
        больше проектов, — им и пользуются. Личные этапы (`user_id`) не
        трогаем: это «Входящие / Сегодня» каждого человека.
        """
        Data = self.env['ir.model.data'].sudo()
        Stage = self.env['project.task.type'].sudo().with_context(active_test=False)
        for xmlid, name in self._COOP_TASK_STAGES:
            if self.env.ref('coop_projects.%s' % xmlid, raise_if_not_found=False):
                continue
            found = Stage.search([('name', '=', name), ('user_id', '=', False)])
            if not found:
                continue
            stage = max(found, key=lambda s: (len(s.project_ids), -s.id))
            Data.create({'module': 'coop_projects', 'name': xmlid,
                         'model': 'project.task.type', 'res_id': stage.id})

    @api.model
    def coop_merge_task_stages(self):
        """Слить одноимённые общие этапы в свои.

        На боевой два общих «Готово» (замер копии 08.10.2026: 55 и 119
        проектов, задачи в обоих) — загрузчики заводили этап по названию в
        разное время. Задачи и проекты переезжают в свой этап, дубль — в
        архив. Личные этапы людей не трогаем.
        """
        Stage = self.env['project.task.type'].sudo().with_context(active_test=False)
        Task = self.env['project.task'].sudo().with_context(
            active_test=False, mail_notrack=True, tracking_disable=True)
        merged = 0
        shared = self._coop_task_stages()
        for stage in shared:
            # Проект без единого общего этапа ведёт свой канбан — его этап
            # лишь совпал названием. 14.11.2026 так слили «В работе» доски
            # «MVP DAO COOPTECH», а за ним снялся её пустой «Ждёт ответа».
            twins = Stage.search([('id', '!=', stage.id), ('user_id', '=', False)]
                                 ).filtered(lambda s: s.name == stage.name and all(
                                     p.type_ids & shared for p in s.project_ids))
            for twin in twins:
                Task.search([('stage_id', '=', twin.id)]).write({'stage_id': stage.id})
                for project in twin.project_ids:
                    project.type_ids = [fields.Command.unlink(twin.id),
                                        fields.Command.link(stage.id)]
                twin.active = False
                merged += 1
        if merged:
            _logger.info('Одноимённые этапы задач слиты в общие: %s', merged)
        return merged

    @api.model
    def _coop_task_stages(self):
        stages = self.env['project.task.type']
        for xmlid, _name in self._COOP_TASK_STAGES:
            stages |= self.env.ref('coop_projects.%s' % xmlid,
                                   raise_if_not_found=False) or stages.browse()
        return stages

    @api.model
    def coop_drop_engine_stages(self):
        """Снять с проектов пустые этапы, которые движок завёл сам.

        Движок 20 каждому новому проекту без этапов заводит свои четыре
        «New / In Progress / Done / Cancelled». У проектов с общими этапами
        они лишние: на канбане восемь столбцов. Снимаем только пустые,
        только принадлежащие одному проекту и без xml-id; сами этапы — в
        архив, а не удаляются.
        """
        shared = self._coop_task_stages()
        if len(shared) < 4:
            return 0
        Stage = self.env['project.task.type'].sudo().with_context(active_test=False)
        Task = self.env['project.task'].sudo().with_context(active_test=False)
        named = set(self.env['ir.model.data'].sudo().search(
            [('model', '=', 'project.task.type')]).mapped('res_id'))
        dropped = Stage
        for project in self.sudo().with_context(active_test=False).search(
                [('type_ids', 'in', shared.ids)]):
            extra = project.type_ids - shared
            extra = extra.filtered(lambda s: (
                not s.user_id and s.id not in named
                and s.project_ids == project
                and not Task.search_count([('stage_id', '=', s.id)])))
            if extra:
                project.type_ids = [fields.Command.unlink(s.id) for s in extra]
                dropped |= extra
        if dropped:
            dropped.write({'active': False})
            _logger.info('Пустые этапы движка сняты с проектов: %s', len(dropped))
        return len(dropped)

    @api.model
    def _coop_partner_users(self, partners):
        """Пользователи, стоящие за участниками: сам человек, а за
        организацию — её действующие члены с полномочием действовать от
        её имени. Только внутренние: портальному команда не откроет
        ничего, а поле команды его и не принимает.
        """
        users = partners.sudo().user_ids
        memberships = self.env['coop.membership'].sudo().search([
            ('organization_id', 'in', partners.ids),
            ('state', '=', 'active'),
            ('power_ids.code', 'in', _ACTING_POWERS),
        ])
        users |= memberships.partner_id.user_ids
        return users.filtered(lambda u: not u.share and u.active)

    def _coop_add_team(self, users):
        """Добавить в команду проекта — только добавить, не заменяя.

        Команда в Odoo 20 и есть доступ к проекту с видимостью
        «followers». Убирать никого не убираем: участника мог добавить
        руками руководитель проекта.
        """
        users = users.filtered(lambda u: not u.share)
        for project in self.sudo():
            missing = users - project.allowed_internal_user_ids
            if missing:
                project.allowed_internal_user_ids = [
                    fields.Command.link(user.id) for user in missing]

    def _coop_sync_team(self):
        """Собрать команду заново: сбор (инициатор и принятые вкладчики),
        исполнители задач, руководитель проекта."""
        Task = self.env['project.task'].sudo().with_context(active_test=False)
        for project in self.sudo():
            users = project.user_id
            for fee in project.coop_project_id:
                users |= fee._project_team_users()
            users |= Task.search([('project_id', '=', project.id)]).user_ids
            project._coop_add_team(users)

    def _notify_get_recipients(self, message, **kwargs):
        """Лента проекта — не рассылка (владелец 15.11.2026).

        «Если кого-то отмечают в сообщении — это должно быть в уведомлениях,
        а обычные посты — в ленте, по всем проектам». Движок шлёт каждый пост
        письмом всем подписчикам; у людей платформы почты нет, и на каждом
        посте висела ошибка доставки. Теперь подписчики не берутся вовсе
        (`notify_skip_followers` — только явные адресаты, то есть
        упомянутые через @), а людям платформы уведомление приходит во
        «Входящие», не письмом.
        """
        kwargs['notify_skip_followers'] = True
        recipients = super()._notify_get_recipients(message, **kwargs)
        # Писем из ленты нет вовсе: адресат без учётной записи (заказчик-
        # организация, которого подставляло развёрнутое окно движка) уведомить
        # во «Входящие» нельзя, а письмо у людей платформы без почты падает.
        recipients = [r for r in recipients if r.get('uid') and not r.get('ushare')]
        for rdata in recipients:
            rdata['notif'] = 'inbox'
        return recipients


class ProjectTask(models.Model):
    _inherit = 'project.task'

    @api.model_create_multi
    def create(self, vals_list):
        tasks = super().create(vals_list)
        tasks._coop_assignees_to_team()
        tasks._coop_assignees_own_timesheets()
        return tasks

    def write(self, vals):
        result = super().write(vals)
        if 'user_ids' in vals or 'project_id' in vals:
            self._coop_assignees_to_team()
            self._coop_assignees_own_timesheets()
        return result

    def _coop_assignees_own_timesheets(self):
        """Исполнитель записывает свои часы по задаче (решение 716).

        Движку нужны две вещи: право «Табели: только свои» и карточка
        сотрудника в компании табеля — без неё запись часов падает
        («Timesheets must be created with an active employee»). Карточка
        служебная, заводится молча при назначении.
        """
        group = self.env.ref('hr_timesheet.group_hr_timesheet_user', raise_if_not_found=False)
        if not group:
            return
        Employee = self.env['hr.employee'].sudo()
        pairs = set()
        for task in self.sudo():
            for user in task.user_ids.filtered(lambda u: u.active and not u.share):
                company = task.company_id or task.project_id.company_id or user.company_id
                pairs.add((user.id, company.id))
        if not pairs:
            return
        users = self.env['res.users'].sudo().browse({uid for uid, _cid in pairs})
        lacking = users.filtered(lambda u: group not in u.all_group_ids)
        if lacking:
            lacking.write({'group_ids': [fields.Command.link(group.id)]})
        have = {
            (e.user_id.id, e.company_id.id)
            for e in Employee.with_context(active_test=False).search(
                [('user_id', 'in', users.ids)])
        }
        for uid, cid in sorted(pairs - have):
            user = users.browse(uid)
            Employee.with_company(cid).create({
                'name': user.name, 'user_id': uid, 'company_id': cid,
            })

    def _coop_assignees_to_team(self):
        """Исполнитель задачи входит в команду её проекта.

        Иначе он видит задачу, но не проект: у 101 исполнителя настоящих
        проектов не открывался ни один (разбор ux 08.10.2026).
        """
        for task in self.sudo():
            project = task.project_id
            if task.user_ids and project.privacy_visibility == 'followers':
                project._coop_add_team(task.user_ids)
