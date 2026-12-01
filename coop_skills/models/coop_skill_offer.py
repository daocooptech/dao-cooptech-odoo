# -*- coding: utf-8 -*-
import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# Имя пустого черновика, который заводит «Добавить навык». Поле название
# обязательное, а запись нужна до того, как человек начнёт писать, — так
# же, как у объявления ресурса (`coop_resources.DRAFT_NAME`).
DRAFT_NAME = 'Новый навык'
SERVICE_DRAFT_NAME = 'Новая услуга'
DRAFT_NAMES = (DRAFT_NAME, SERVICE_DRAFT_NAME)


class CoopSkillOffer(models.Model):
    """Предложение навыка — то, что участник готов делать за вознаграждение.

    Это не справочник умений (им остаётся `hr.skill`, чипы на карточке
    человека) и не вакансия. Вакансию размещает тот, кому нужна работа;
    предложение навыка — тот, кто готов работать. Стороны разные, и
    смешивать их в одном списке нельзя: человек, ищущий сварщика, и
    сварщик, ищущий заказ, должны видеть разные экраны.

    У одного человека предложений может быть несколько — по числу
    специализаций, как несколько резюме на hh.ru. В макете это уже так:
    у Данила Дашкевича отдельные карточки на электромонтаж, кладку и
    веб-дизайн. Одно предложение на человека означало бы, что мастер с
    двумя ремёслами обязан выбрать, каким из них он «на самом деле»
    занимается.
    """
    _name = 'coop.skill.offer'
    _description = 'Предложение навыка'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'coop.page.mixin', 'coop.media.mixin',
                'coop.attrs.mixin']
    _coop_page_view = 'coop_skills.view_coop_skill_form'
    _coop_role_field = 'partner_id'
    _coop_role_text = 'Ваше объявление'
    _order = 'write_date desc, id desc'

    name = fields.Char(
        string='Чем занимаюсь', required=True, tracking=True,
        help='Коротко и как называют это заказчики: «Электромонтажник», '
             '«Сварщик», «Бухгалтер на аутсорсе».')
    description = fields.Html(
        string='Описание',
        help='Что именно готовы делать, с каким оборудованием, какие есть '
             'допуски и ограничения.')
    image_1920 = fields.Image(string='Фотография работы', max_width=1920, max_height=1920)
    image_512 = fields.Image(related='image_1920', max_width=512, max_height=512, store=True)

    partner_id = fields.Many2one(
        'res.partner', string='Кто предлагает', required=True, index=True,
        default=lambda self: self.env.user._coop_publishing_partner(), tracking=True)
    author_id = fields.Many2one(
        'res.partner', string='Разместил', readonly=True,
        default=lambda self: self.env.user.partner_id, index=True,
        help='Кто из людей это разместил. У объявления частного лица '
             'совпадает с владельцем; у объявления организации '
             'показывает, кто из её представителей нажал кнопку — без '
             'этого спор «кто это разместил» разбирать нечем.')
    partner_trust = fields.Integer(
        related='partner_id.coop_trust', string='Доверие владельца', store=True)
    # Карточка человека в боковой колонке витрины (дизайн-система,
    # `SkillPage` + `OwnerCard`, решение 625) — теми же связанными полями,
    # что у объявления ресурса.
    partner_avatar = fields.Image(
        related='partner_id.avatar_128', string='Знак владельца')
    partner_deals_done = fields.Integer(
        related='partner_id.coop_deals_done', string='Сделок у владельца')
    partner_deals_reviewed = fields.Integer(
        related='partner_id.coop_deals_reviewed', string='Отзывов о владельце')

    coop_specialization_id = fields.Many2one(
        'coop.specialization', string='Специализация', index=True,
        ondelete='restrict',
        help='Из общего справочника платформы — того же, по которому '
             'ищут людей, организации и вакансии.')
    coop_specialization_category_id = fields.Many2one(
        'coop.specialization.category', string='Сфера деятельности',
        related='coop_specialization_id.category_id', store=True, index=True)

    skill_ids = fields.Many2many(
        'hr.skill', 'coop_skill_offer_skill_rel', 'offer_id', 'skill_id',
        string='Умения',
        domain=lambda self: self._coop_work_skill_domain(),
        help='Из чего складывается работа: конкретные операции и допуски.')

    @api.model
    def _coop_work_skill_domain(self):
        """Умения услуги — работы, а не языки и личные качества.

        Справочник `hr.skill` общий с движком: в нём и «Языки», и «Гибкие
        навыки» из данных `hr_skills`, и подсказка «Умений» в «Добавить
        услугу» предлагала языки (владелец 19.11.2026: «выпадает список
        языков, это не логично», № 476).
        """
        types = [self.env.ref(xmlid, raise_if_not_found=False)
                 for xmlid in ('hr_skills.hr_skill_type_lang', 'hr_skills.hr_skill_type_softskill')]
        return [('skill_type_id', 'not in', [t.id for t in types if t])]

    attrs = fields.Properties(
        string='Характеристики',
        definition='coop_specialization_id.attribute_definition', copy=True,
        help='Набор полей зависит от специализации: у водителя категории '
             'прав, у сварщика виды сварки (№ 483).')

    education = fields.Selection([
        ('school', 'Среднее'),
        ('vocational', 'Среднее профессиональное'),
        ('unfinished', 'Неоконченное высшее'),
        ('higher', 'Высшее'),
    ], string='Образование', index=True)
    city = fields.Char(string='Город', index=True)
    ready_to_travel = fields.Boolean(
        string='Готов к командировкам', default=False,
        help='Работает не только в своём городе. Для половины ремёсел это '
             'решающее условие, поэтому вынесено отдельным признаком, а не '
             'спрятано в описании.')

    # ── Занятость и график (решение 661 п. 4, 12.11.2026) ────────────────
    #
    # Значения занятости — словами решения: «полная, частичная, разово».
    # График — по макету `add-skill.html`. Не обязательны: старое
    # предложение без них остаётся в каталоге, просто не попадает в отбор.
    employment = fields.Selection([
        ('full', 'Полная занятость'),
        ('part', 'Частичная занятость'),
        ('once', 'Разово'),
    ], string='Занятость', index=True, tracking=True)
    work_schedule = fields.Selection([
        ('full_day', 'Полный день'),
        ('shift', 'Сменный'),
        ('flexible', 'Гибкий'),
        ('remote', 'Удалённо'),
    ], string='График', index=True, tracking=True)

    # ── Опыт ─────────────────────────────────────────────────────────────
    #
    # Хранится числом месяцев, а показывается словами. В макете опыт
    # написан по-разному — «3 года 2 месяца» и «От 3 лет», — и по тексту
    # ни отфильтровать, ни отсортировать. Число решает обе задачи, а
    # словесная форма собирается из него.
    experience_months = fields.Integer(string='Опыт, месяцев', default=0)
    experience_display = fields.Char(
        string='Опыт', compute='_compute_experience_display', store=True)
    experience_short = fields.Char(
        string='Опыт коротко', compute='_compute_experience_short')
    experience_level = fields.Selection([
        ('none', 'Нет опыта'),
        ('junior', 'От года'),
        ('senior', 'От трёх лет'),
    ], string='Уровень опыта', compute='_compute_experience_display',
        store=True, index=True,
        help='Ступени взяты из макета: по ним ищут, когда точный стаж '
             'неважен.')

    # ── Вознаграждение ───────────────────────────────────────────────────
    rate = fields.Monetary(string='Ставка', currency_field='currency_id')
    currency_id = fields.Many2one(
        'res.currency', string='Валюта',
        default=lambda self: self.env.user._coop_acting_partner()._coop_currency())
    rate_kind = fields.Selection([
        ('from', 'от'),
        ('exact', 'ровно'),
        ('piece', 'сдельно, по договорённости'),
    ], string='Уточнение ставки', default='from', required=True)
    rate_period = fields.Selection([
        ('month', 'в месяц'),
        ('day', 'в день'),
        ('hour', 'в час'),
        ('job', 'за работу'),
    ], string='Период', default='month')
    rate_display = fields.Char(
        string='Ставка строкой', compute='_compute_rate_display', store=True)

    # Ключ источника: по нему запись опознаётся при повторной загрузке из
    # внешнего набора. Опознавать по названию нельзя — оно меняется, и
    # тогда загрузчик заводит запись заново вместо того, чтобы поправить
    # существующую. Так у нас однажды и вышло: правка заголовков в наборе
    # добавила семьдесят четыре двойника.
    import_key = fields.Char(
        string='Ключ источника', index=True, copy=False,
        help='Служебное поле. Заполняется при загрузке из внешнего набора '
             'данных, вручную не заполняется.')

    state = fields.Selection([
        ('draft', 'Черновик'),
        ('published', 'Опубликовано'),
        ('paused', 'Приостановлено'),
    ], string='Состояние', default='draft', required=True,
        tracking=True, index=True,
        help='Приостановленное предложение остаётся у владельца, но из '
             'каталога уходит: мастер занят, а не ушёл с платформы.')

    # Чьё это предложение для того, кто смотрит. Публикует и
    # приостанавливает только разместивший (владелец 08.10.2026: «кнопку
    # приостановить … сделать доступной только тому кто разместил
    # объявление, стадии тоже»). Не по праву записи: администратор
    # платформы правит всё, но чужое объявление его не делает.
    coop_is_mine = fields.Boolean(
        string='Моё предложение', compute='_compute_coop_is_mine',
        search='_search_coop_is_mine')

    @api.depends_context('uid')
    @api.depends('partner_id')
    def _compute_coop_is_mine(self):
        mine = self.env.user.coop_publisher_partner_ids
        for record in self:
            record.coop_is_mine = record.partner_id in mine

    def _search_coop_is_mine(self, operator, value):
        if operator != 'in' or True not in value:
            return NotImplemented
        return [('partner_id', 'in', self.env.user.coop_publisher_partner_ids.ids)]

    # ── Страница добавления (дизайн-система `SkillAddPage`, решение 625) ──
    #
    # «От чьего имени» — выбор из своего профиля и организаций, где у
    # человека есть полномочие «Публикации». Выбрана организация — это уже
    # услуга (`ServiceAddPage`): та же запись, другие подписи.
    coop_publisher_ids = fields.Many2many(
        'res.partner', string='От чьего имени можно',
        compute='_compute_coop_publisher_ids')
    partner_is_company = fields.Boolean(
        related='partner_id.is_company', string='От имени организации')
    # Опыт на странице добавления — годами и месяцами, как говорят люди;
    # хранится по-прежнему числом месяцев.
    experience_years = fields.Integer(
        string='Опыт, лет', compute='_compute_experience_parts',
        inverse='_inverse_experience_parts')
    experience_rest_months = fields.Integer(
        string='Опыт, месяцев сверх лет', compute='_compute_experience_parts',
        inverse='_inverse_experience_parts')

    @api.depends_context('uid')
    def _compute_coop_publisher_ids(self):
        partners = self.env.user.coop_publisher_partner_ids
        # Навык бывает только у человека, услуга — только у организации
        # (решение 692): выбор стороны не переводит одно в другое.
        for record in self:
            company = record.partner_id.is_company
            record.coop_publisher_ids = partners.filtered(
                lambda p: p.is_company == company) | record.partner_id

    @api.depends('experience_months')
    def _compute_experience_parts(self):
        for record in self:
            months = max(record.experience_months or 0, 0)
            record.experience_years = months // 12
            record.experience_rest_months = months % 12

    def _inverse_experience_parts(self):
        for record in self:
            years = max(record.experience_years or 0, 0)
            months = max(record.experience_rest_months or 0, 0)
            record.experience_months = years * 12 + months

    def _coop_require_mine(self):
        if self.env.su:
            return
        for record in self:
            if not record.coop_is_mine:
                raise UserError(_(
                    'Публикует и приостанавливает предложение тот, кто его '
                    'разместил.'))

    updated_display = fields.Char(
        string='Обновлено', compute='_compute_updated_display',
        help='Свежесть предложения. Мастер, обновлявший карточку на этой '
             'неделе, скорее всего ещё ищет заказ; запись годовой давности '
             'ничего не обещает.')
    partner_offer_count = fields.Integer(
        string='Ещё предложений у автора', compute='_compute_partner_offer_count')

    def _compute_updated_display(self):
        today = fields.Date.context_today(self)
        for record in self:
            if not record.write_date:
                record.updated_display = ''
                continue
            days = (today - record.write_date.date()).days
            if days <= 0:
                record.updated_display = 'Обновлено сегодня'
            elif days == 1:
                record.updated_display = 'Обновлено вчера'
            elif days < 30:
                record.updated_display = 'Обновлено %s %s назад' % (
                    days, _plural(days, 'день', 'дня', 'дней'))
            else:
                months = days // 30
                record.updated_display = 'Обновлено %s %s назад' % (
                    months, _plural(months, 'месяц', 'месяца', 'месяцев'))

    def _compute_partner_offer_count(self):
        counts = {
            partner.id: total
            for partner, total in self.sudo()._read_group(
                [('partner_id', 'in', self.partner_id.ids),
                 ('state', '=', 'published')],
                groupby=['partner_id'], aggregates=['__count'])
        } if self else {}
        for record in self:
            # За вычетом самого предложения: на карточке пишем «ещё N».
            record.partner_offer_count = max(
                0, counts.get(record.partner_id.id, 0) - 1)

    def action_partner_offers(self):
        """Другие предложения этого же человека."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Навыки: %s') % self.partner_id.display_name,
            'res_model': 'coop.skill.offer',
            'view_mode': 'kanban,list,form',
            'domain': [('partner_id', '=', self.partner_id.id),
                       ('state', '=', 'published')],
        }

    @api.depends('experience_months')
    def _compute_experience_display(self):
        for record in self:
            months = max(0, record.experience_months or 0)
            years, rest = divmod(months, 12)

            if not months:
                record.experience_display = 'Без опыта'
                record.experience_level = 'none'
                continue

            parts = []
            if years:
                parts.append('%s %s' % (years, _plural(
                    years, 'год', 'года', 'лет')))
            if rest:
                parts.append('%s %s' % (rest, _plural(
                    rest, 'месяц', 'месяца', 'месяцев')))
            record.experience_display = 'Опыт ' + ' '.join(parts)
            record.experience_level = 'senior' if years >= 3 else 'junior'

    @api.depends('experience_display')
    def _compute_experience_short(self):
        # Под подписью «Опыт» на плашке фактов: «Опыт · Опыт 1 год»
        # читалось дважды (владелец 10.11.2026, образец `SkillPage`:
        # «Опыт · 3 года 2 месяца»).
        for record in self:
            text = record.experience_display or ''
            if text.startswith('Опыт '):
                text = text[len('Опыт '):]
            elif text == 'Без опыта':
                text = 'нет'
            record.experience_short = text or False

    def _coop_recompute_money_display(self):
        """Пересчитать хранимую строку суммы у всех записей.

        Строка хранится и считается от валюты записи, но валюту демо-набора
        меняли мимо ORM — и в каталоге стояло «от 4 500 $» при сумме в
        рублях на самой странице (сверка дизайна 20.10, решение 482).
        Зовётся из `data/coop_money_display.xml` при каждом обновлении
        модуля: дёшево и ничего не портит при повторе.
        """
        records = self.sudo().with_context(active_test=False).search([])
        self.env.add_to_compute(self._fields['rate_display'], records)
        records.flush_recordset(['rate_display'])

    @api.depends('rate', 'rate_kind', 'rate_period', 'currency_id')
    def _compute_rate_display(self):
        periods = {'month': 'в месяц', 'day': 'в день', 'hour': 'в час',
                   'job': 'за работу'}
        for record in self:
            # Три разных исхода, а не два. «Сдельно» — это выбор мастера;
            # незаполненная ставка — это незаполненная ставка, и выдавать
            # её за сдельную работу значит говорить за него.
            if record.rate_kind == 'piece':
                record.rate_display = 'сдельно, по договорённости'
                continue
            if not record.rate:
                record.rate_display = 'цена не указана'
                continue
            amount = '{:,.0f}'.format(record.rate).replace(',', ' ')
            symbol = record.currency_id.symbol or '₽'
            prefix = 'от ' if record.rate_kind == 'from' else ''
            period = periods.get(record.rate_period, '')
            record.rate_display = ('%s%s %s %s' % (prefix, amount, symbol, period)).strip()

    def action_publish(self):
        """Опубликовать предложение навыка.

        Нужна подтверждённая ступень контакта — телефон. Ниже неё
        участник только смотрит: неподтверждённая учётная запись стоит
        ноль минут, и каталог, в который можно писать с такой, наполняется
        не навыками.
        """
        self._coop_require_mine()
        for record in self:
            # Заготовку «Новый навык» в каталоге не найдут и не поймут.
            if not record.name or record.name.strip() in DRAFT_NAMES:
                raise UserError(_(
                    'Напишите, чем занимаетесь. «%s» — это заготовка, по ней '
                    'вас не найдут.') % (record.name or DRAFT_NAME).strip())
            record.partner_id.coop_require_level(
                'contact', _('опубликовать предложение навыка'))
        self.write({'state': 'published'})
        return True

    @api.model
    def action_new_offer(self):
        """«Добавить навык»: завести черновик и открыть страницу добавления.

        Запись нужна сразу, как у объявления ресурса
        (`coop.resource.action_new_listing`): поля сохраняют себя сами, а
        сохранять себя поле может только в существующую запись. Брошенный
        черновик никому не виден — в каталог выходят только опубликованные.
        """
        # Навык — всегда от себя, даже когда человек действует от имени
        # организации: у организаций навыков нет, есть услуги (692).
        return self._coop_add_action(self.env.user.partner_id, DRAFT_NAME)

    @api.model
    def action_new_service(self):
        """«Добавить услугу»: то же, но только от имени организации."""
        user = self.env.user
        orgs = user.coop_publisher_partner_ids.filtered('is_company')
        acting = user._coop_acting_partner()
        org = acting if acting in orgs else orgs[:1]
        if not org:
            raise UserError(_(
                'Услугу размещает организация, а вы ни в одной не можете '
                'публиковать. Добавьте организацию или попросите у её '
                'руководителя полномочие «Публикации». Своё умение '
                'размещают в «Навыках».'))
        return self._coop_add_action(org, SERVICE_DRAFT_NAME)

    def _coop_add_action(self, partner, name):
        draft = self.create({
            'state': 'draft', 'name': name, 'partner_id': partner.id})
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coop_skills.action_coop_skill_add')
        action['res_id'] = draft.id
        if partner.is_company:
            action['name'] = _('Добавить услугу')
        return action

    def write(self, vals):
        # Сменить сторону можно среди своих: навык не становится услугой.
        if vals.get('partner_id') and not self.env.su:
            company = self.env['res.partner'].browse(vals['partner_id']).is_company
            if any(record.partner_id.is_company != company for record in self):
                raise UserError(_(
                    'Навык бывает только у человека, услуга — только у '
                    'организации. Добавьте новое предложение.'))
        return super().write(vals)

    def action_save_draft(self):
        """«Сохранить черновик»: запись уже сохранена — к своим предложениям."""
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coop_skills.action_coop_my_skills')
        action['target'] = 'main'
        return action

    def action_delete_draft(self):
        """«Удалить черновик» — только своё и только не опубликованное.

        Меню действий записи с «Удалить» тема прячет на всех страницах
        платформы (`coopHideActions`), и брошенный черновик было не убрать
        вовсе (владелец 01.12.2026: «не могу удалить черновик навыка»).
        Опубликованное не удаляется: на него могли откликнуться, и
        переписка осталась бы без предмета, — его приостанавливают.
        """
        self._coop_require_mine()
        if self.filtered(lambda r: r.state != 'draft'):
            raise UserError(_(
                'Удалить можно только черновик. Опубликованное предложение '
                'приостановите.'))
        self.unlink()
        return self.action_save_draft()

    def action_done_editing(self):
        """После публикации — на витрину предложения, путь заново."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'coop.skill.offer',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(self.env.ref('coop_skills.view_coop_skill_form').id, 'form')],
            'target': 'main',
        }

    def action_pause(self):
        self._coop_require_mine()
        self.write({'state': 'paused'})
        return True

    def action_show_contacts(self):
        """«Показать контакты» — как в макете (`skill.html`).

        Телефон и почта не выставлены на карточке сразу, а открываются по
        нажатию: карточка отвечает на вопрос «что человек умеет», и
        строка телефона спорит с этим за внимание.
        """
        self.ensure_one()
        return self.partner_id.action_coop_show_contacts()

    def action_message_owner(self):
        """Написать тому, кто предлагает навык."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Написать: %s') % self.partner_id.display_name,
            'res_model': 'discuss.channel',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_channel_partner_ids': [(4, self.partner_id.id)]},
        }


def _plural(number, one, few, many):
    """Русское склонение при числительном.

    Нужно потому, что «1 год», «2 года» и «5 лет» — три разные формы, и
    «3 год» на карточке выглядит как недоделанный интерфейс.
    """
    number = abs(number) % 100
    if 11 <= number <= 14:
        return many
    number %= 10
    if number == 1:
        return one
    if 2 <= number <= 4:
        return few
    return many
