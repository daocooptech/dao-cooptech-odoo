# -*- coding: utf-8 -*-
"""Окно вклада в проект.

Вклад был описан моделью до последней мелочи — вид, оценка, возврат,
окно отзыва, — но внести его участник не мог: на странице проекта есть
только действия инициатора, а «Предложения на потребность» открывает тот
же инициатор, чтобы утвердить одно из них. Сам проект при этом собирает
деньги и вещи — и собирать их было неоткуда.

Проверено 15 сентября 2026: на карточке проекта и в его форме нет ни
одной кнопки участника.
"""

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .coop_project import CONTRIBUTION_BASIS


def _rub(value):
    """Сумма в тексте: «50 000», копейки — только если есть (№ 336).

    В извещение и ленту сумма уходит строкой, и «50000.0 ₽» читается как
    ошибка ввода.
    """
    value = round(value or 0, 2)
    if value == int(value):
        return '{:,.0f}'.format(value).replace(',', ' ')
    return '{:,.2f}'.format(value).replace(',', ' ').replace('.', ',')


class CoopContributeWizard(models.TransientModel):
    _name = 'coop.project.contribute'
    _description = 'Вклад в проект'

    project_id = fields.Many2one(
        'coop.project', string='Проект', required=True, readonly=True)
    currency_id = fields.Many2one(
        related='project_id.currency_id', readonly=True)
    # Вид проекта решает, чем считается принятый вклад: паем, долей или
    # ничем. Обещать долю в некоммерческом проекте нельзя даже вскользь.
    project_kind = fields.Selection(
        related='project_id.kind', readonly=True)
    # Решение 676: вклад в кооперативный проект организации — только от
    # члена. Нечлену окно показывает два пути вместо формы вклада.
    members_only = fields.Boolean(compute='_compute_members_only')
    member_state = fields.Selection([
        ('none', 'Не член'),
        ('applied', 'Подано заявление'),
        ('active', 'Член'),
    ], compute='_compute_members_only')
    org_name = fields.Char(related='project_id.partner_id.name')
    # Задача 445: нечлену — три пути, выбирает сам. Тело пути дают модули,
    # которые его умеют: вступление — организации, сделка — сделки,
    # работа — вакансии.
    path = fields.Selection([
        ('member', 'Стать пайщиком'),
        ('outside', 'Без вступления'),
        ('work', 'Работать'),
    ], string='Как участвуете', default='member')

    @api.depends('project_id')
    def _compute_members_only(self):
        me = self.env.user._coop_acting_partner()
        Membership = self.env['coop.membership'].sudo()
        for wizard in self:
            project = wizard.project_id
            wizard.members_only = bool(
                project and project._coop_members_only())
            state = Membership.search([
                ('partner_id', '=', me.id),
                ('organization_id', '=', project.partner_id.id),
                ('state', 'in', ('applied', 'active', 'leaving')),
            ], limit=1).state if project else False
            wizard.member_state = {
                'active': 'active', 'leaving': 'active',
                'applied': 'applied'}.get(state, 'none')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        project_id = values.get('project_id') or self.env.context.get(
            'default_project_id')
        if project_id and 'contribution_basis' in fields_list:
            project = self.env['coop.project'].browse(project_id)
            values['contribution_basis'] = project.contribution_basis
        return values

    @api.onchange('project_id')
    def _onchange_project_basis(self):
        for wizard in self:
            if wizard.project_id:
                wizard.contribution_basis = wizard.project_id.contribution_basis

    @api.model
    def _selection_contribution_basis(self):
        """Показать участнику только основания, допустимые для проекта."""
        project_id = (self.env.context.get('default_project_id')
                      or self.project_id[:1].id)
        project = (self.env['coop.project'].sudo().browse(project_id).exists()
                   if project_id else self.env['coop.project'])
        if not project:
            return CONTRIBUTION_BASIS

        allowed = {basis for basis, _label in CONTRIBUTION_BASIS}
        if not project._coop_donation_allowed():
            allowed.discard('donation')
        if project.kind != 'cooperative':
            allowed.discard('share')
        if not project._coop_investment_allowed():
            allowed.discard('investment')
        return [(basis, label) for basis, label in CONTRIBUTION_BASIS
                if basis in allowed]

    kind = fields.Selection([
        ('money', 'Деньги'),
        ('labour', 'Труд'),
        ('resource', 'Ресурс или техника'),
        ('material', 'Материалы'),
        ('space', 'Помещение'),
        ('knowledge', 'Знания и документация'),
    ], string='Чем', required=True, default='money')
    contribution_basis = fields.Selection(
        selection='_selection_contribution_basis',
        string='Основание денежного вклада',
        help='Предварительно выбрано основание проекта. Выберите условия '
             'именно вашего денежного вклада; организатор решит, принять ли предложение.')
    name = fields.Char(
        string='Что именно', required=True,
        help='Смена экскаваторщика, месяц аренды склада, комплект досок.')
    value = fields.Monetary(
        string='Оценка, ₽', currency_field='currency_id', required=True,
        help='Денежная оценка вклада. Только через неё труд и деньги '
             'сводятся в одну величину, из которой считается доля.')
    ownership_kind = fields.Selection([
        ('property', 'В собственность'),
        ('use', 'В пользование'),
    ], string='Передаётся', default='property', required=True)
    note = fields.Text(string='Пара слов инициатору')
    # Заполнено, когда пришли из строки потребности. Тогда
    # предложение видно ответственному за неё, а не только
    # инициатору проекта, и утверждение одного закрывает строку.
    need_id = fields.Many2one(
        'coop.resource', string='Потребность', readonly=True)

    # ── Свой ресурс из каталога ──────────────────────────────────────────
    #
    # Владелец 28.10.2026: «Когда нажимаешь участвовать нету возможности
    # предложить уже добавленный в каталог ресурс (мои ресурсы)». До этого
    # вклад описывали словами, и объявление, которое человек уже завёл,
    # в проект не попадало — а инициатору приходилось верить описанию.
    resource_id = fields.Many2one(
        'coop.resource', string='Мой ресурс',
        help='Объявление из каталога: подставит название и оценку, и '
             'инициатор увидит, о каком именно ресурсе речь.')
    # Что можно выбрать: только своё и только подходящего вида. Список
    # считается, а не берётся доменом вида, потому что «своё» — это я и
    # организации, от чьего имени я действую.
    my_resource_ids = fields.Many2many(
        'coop.resource', string='Мои ресурсы',
        compute='_compute_my_resources')

    # Вид вклада ↔ вид ресурса в каталоге. У «помещения» и «знаний»
    # своего вида в каталоге нет: там подойдёт любой свой ресурс.
    KIND_RESOURCE = {
        'money': 'financial',
        'material': 'material',
        'resource': 'material',
        'labour': 'labour',
    }

    @api.depends('kind', 'need_id')
    @api.depends_context('uid')
    def _compute_my_resources(self):
        me = self.env.user.coop_actor_partner_ids
        Resource = self.env['coop.resource']
        for wizard in self:
            # Вид берём у потребности, если пришли из её строки: строка
            # уже знает, что нужно — материал, техника или труд.
            kind = (wizard.need_id.resource_type
                    or wizard.KIND_RESOURCE.get(wizard.kind))
            domain = [('owner_id', 'in', me.ids)]
            if kind in ('material', 'financial', 'labour'):
                domain.append(('resource_type', '=', kind))
            wizard.my_resource_ids = Resource.search(domain, limit=200)

    @api.onchange('resource_id')
    def _onchange_resource_id(self):
        """Взяли свой ресурс — название и оценка уже есть."""
        for wizard in self:
            resource = wizard.resource_id
            if not resource:
                continue
            if not wizard.name:
                wizard.name = resource.name
            if not wizard.value:
                wizard.value = resource.price

    @api.onchange('kind')
    def _onchange_kind(self):
        """Деньгам название не нужно — оно и есть сумма."""
        for wizard in self:
            if wizard.kind == 'money' and not wizard.name:
                wizard.name = _('Денежный вклад')

    def _coop_offer_values(self):
        """Что добавить к вкладу сверх общего набора.

        Пусто здесь и переопределяется там, где вклад бывает не только
        вещью, трудом или деньгами: нематериальные активы живут своим
        модулем, и знать про них окну вклада незачем.
        """
        return {}

    def action_offer(self):
        self.ensure_one()
        project = self.project_id
        # Запущенный проект добирает недостающее — но только в открытые
        # потребности: вклад «вообще» после сбора смете не к чему отнести.
        open_need = (project.state == 'running' and self.need_id
                     and self.need_id.need_can_join)
        if project.state != 'gathering' and not open_need:
            raise UserError(_(
                'Вложиться можно в проект, который собирает, или в открытую '
                'потребность запущенного. Сейчас он в состоянии «%s».') % dict(
                    project._fields['state'].selection).get(project.state))
        me = self.env.user._coop_acting_partner()
        if project.partner_id == me:
            raise UserError(_(
                'Это ваш проект. Вклад инициатора учитывается сметой, а не '
                'предложением самому себе.'))
        if project._coop_members_only() and not project._coop_is_member(me):
            raise UserError(_(
                'Вклад в кооперативный проект «%(project)s» вносит только '
                'член «%(org)s». Вступите в кооператив или предложите '
                'инициатору сделку.',
                project=project.name, org=project.partner_id.name))

        values = {
            'project_id': project.id,
            'need_id': self.need_id.id,
            'resource_id': self.resource_id.id,
            'ownership_kind': self.ownership_kind,
            'partner_id': me.id,
            'kind': self.kind,
            'contribution_basis': (self.contribution_basis
                                   if self.kind == 'money' else False),
            'name': self.name,
            'value': self.value,
            'note': self.note,
            'state': 'offered',
        }
        # Чем ещё может быть вклад — решает тот модуль, который это умеет:
        # нематериальные живут отдельно от каталога ресурсов и знают про
        # окно вклада только они (см. `_coop_offer_values`).
        values.update(self._coop_offer_values())
        contribution = self.env['coop.project.contribution'].sudo().create(values)

        # Инициатору — иначе предложение лежит в проекте, и о нём никто
        # не знает: вкладчик ждёт ответа, проект стоит недособранным.
        body = _('Вклад в проект «%(project)s»: %(what)s на %(how_many)s ₽ '
                 'от %(who)s.',
                 project=project.name, what=self.name, how_many=_rub(self.value),
                 who=me.display_name)
        if self.note:
            body = '%s %s' % (body, self.note)
        # Ответственному за потребность — если участие пришло на
        # строку. Инициатор проекта с тремя десятками потребностей
        # иначе остаётся единственным, кто вообще об этом узнает.
        to_whom = project.partner_id
        if self.need_id:
            to_whom |= self.need_id._need_deciders()
        self.env['coop.notification']._notify(
            to_whom, body, record=project, kind='project')
        # След в ленте проекта — через sudo: проект чужой, и права писать
        # в него у вкладчика нет.
        project.sudo().message_post(body=body)
        return {'type': 'ir.actions.act_window_close'}
