# -*- coding: utf-8 -*-
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)


def _money(amount):
    """Сумма для названия вехи: без копеек и с пробелами по три знака.

    Штатная веха — это строка, а не денежное поле, и форматировать её
    некому. «120000.0 ₽» в названии читается как ошибка ввода.
    """
    return '{:,.0f}'.format(amount or 0).replace(',', ' ')


def block_chart_html(columns, rows=10, ticks=None, keys=None, groups=None,
                     caption='', label='', top=None):
    """График из клеток — `BlockChart` дизайн-системы (№ 449): столбец —
    период, клетка — доля полной высоты, части складываются снизу вверх.

    `columns` — [{'parts': [(значение, тон)], 'title': подсказка,
    'now': bool}], `groups` — [(подпись, сколько столбцов, now)],
    `keys` — [(подпись, тон)]. Тона — `ink`, `teal`, `gold`, `slate`.
    """
    from markupsafe import escape
    top = top or max([sum(v for v, _t in c['parts']) for c in columns] + [0]) or 1
    count = len(columns)
    cols = []
    for col in columns:
        cells = []
        for value, tone in col['parts']:
            n = round(value / top * rows) if value else 0
            if value and not n:
                n = 1  # малое поступление всё же видно одной клеткой
            cells += [tone] * n
        cells = (cells + [None] * rows)[:rows]
        cols.append('<div class="coop-blocks_col%s" title="%s"><div class="coop-blocks_cells">%s</div></div>' % (
            ' coop-blocks_now' if col.get('now') else '', escape(col.get('title') or ''),
            ''.join('<i class="coop-chart_%s"></i>' % t if t else '<i></i>' for t in cells)))
    grid = 'grid-template-columns:repeat(%d,minmax(0,1fr))' % count
    out = ['<figure class="coop-chart coop-blocks" role="img" aria-label="%s">' % escape(label)]
    if keys:
        out.append('<ul class="coop-chart_keys">%s</ul>' % ''.join(
            '<li><i class="coop-chart_key coop-chart_%s"></i>%s</li>' % (tone, escape(text))
            for text, tone in keys))
    out.append('<div class="coop-chart_plot">')
    if ticks:
        out.append('<div class="coop-chart_axis" aria-hidden="true">%s</div>' % ''.join(
            '<span>%s</span>' % escape(t) for t in reversed(ticks)))
    out.append('<div class="coop-blocks_body"><div class="coop-blocks_grid" style="%s">%s</div>' % (grid, ''.join(cols)))
    if groups:
        out.append('<div class="coop-blocks_groups" style="%s">%s</div>' % (grid, ''.join(
            '<span class="coop-chart_x%s" style="grid-column:span %d">%s</span>' % (
                ' coop-blocks_group_now' if now else '', span, escape(text))
            for text, span, now in groups)))
    out.append('</div></div>')
    if caption:
        out.append('<figcaption class="coop-chart_note">%s</figcaption>' % escape(caption))
    out.append('</figure>')
    return ''.join(out)


def analytics_html(stats, table=None, bars=None, empty='', chart=None):
    """Блок аналитики проекта (№ 395): итоги плитками, столбики, таблица.

    Всё, что попадает в разметку, экранируется здесь, поэтому поле с
    таким содержимым не санируется движком: санитайзер вырезал бы ширину
    столбиков. `stats` — (подпись, значение) или (подпись, значение,
    пояснение под числом), `bars` — пары (подпись, доля от 0 до 1,
    значение), `table` — (заголовки, строки), `chart` — готовая разметка
    `block_chart_html`.
    """
    from markupsafe import Markup, escape
    parts = []
    if stats:
        parts.append('<dl class="o_coop_an_stats">%s</dl>' % ''.join(
            '<div class="o_coop_an_stat"><dt>%s</dt><dd class="o_coop_an_num">%s</dd>%s</div>' % (
                escape(stat[0]), escape(stat[1]),
                '<span>%s</span>' % escape(stat[2]) if len(stat) > 2 and stat[2] else '')
            for stat in stats))
    if chart:
        parts.append(chart)
    if bars:
        parts.append('<div class="o_coop_an_bars">%s</div>' % ''.join(
            '<div class="o_coop_an_bar"><span class="o_coop_an_bar_label">%s</span>'
            '<span class="o_coop_an_bar_track"><span class="o_coop_an_bar_fill" '
            'style="width:%d%%"></span></span><span class="o_coop_an_bar_value">%s</span></div>'
            % (escape(label), round(max(0.0, min(1.0, share)) * 100), escape(value))
            for label, share, value in bars))
    if table and table[1]:
        head = ''.join('<th>%s</th>' % escape(title) for title in table[0])
        body = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % escape(cell) for cell in row)
                       for row in table[1])
        parts.append('<table class="table table-sm o_coop_an_table"><thead><tr>%s</tr>'
                     '</thead><tbody>%s</tbody></table>' % (head, body))
    if not parts:
        parts.append('<p class="text-muted">%s</p>' % escape(empty))
    return Markup(''.join(parts))


class CoopProjectCategory(models.Model):
    """Тема проекта и её раздел.

    Это не специализация. Специализация отвечает, что человек умеет
    делать; тема проекта — чему проект посвящён. «Веб-дизайн» бывает
    специализацией, но не бывает темой проекта, а «Переработка отходов» —
    наоборот.

    Двухуровнево, как в макете: двенадцать тем и восемнадцать разделов
    внутри них.
    """
    _name = 'coop.project.category'
    _description = 'Тема проекта'
    _parent_store = True
    _order = 'complete_name'

    name = fields.Char(string='Название', required=True, translate=True)
    parent_id = fields.Many2one(
        'coop.project.category', string='Входит в', ondelete='cascade', index=True)
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('coop.project.category', 'parent_id', string='Разделы')
    complete_name = fields.Char(
        string='Полное название', compute='_compute_complete_name',
        store=True, recursive=True)
    project_count = fields.Integer(
        string='Проектов', compute='_compute_project_count')

    _name_parent_uniq = models.Constraint(
        'unique(name, parent_id)',
        'Такая тема на этом уровне уже есть.',
    )

    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for record in self:
            if record.parent_id:
                record.complete_name = '%s / %s' % (
                    record.parent_id.complete_name, record.name)
            else:
                record.complete_name = record.name

    def _compute_project_count(self):
        counts = {
            category.id: count
            for category, count in self.env['coop.project'].sudo()._read_group(
                [('category_id', 'in', self.ids)],
                groupby=['category_id'], aggregates=['__count'])
        } if self.ids else {}
        for record in self:
            record.project_count = counts.get(record.id, 0)


# Состояния проекта. Списком наверху, потому что их два поля: само
# состояние и то, куда вернуть проект после разморозки.
STATES = [
    ('draft', 'Идея'),
    ('gathering', 'Сбор'),
    ('running', 'Запущен'),
    ('frozen', 'Заморожен'),
    ('failed', 'Сбор не удался'),
    ('done', 'Завершён'),
    ('cancelled', 'Отменён'),
]

# Правовое основание денежного вклада. Решение владельца 294: разрешены
# все четыре. Это не оформление — от основания зависит, обязан ли проект
# вернуть деньги и в какой срок.
#
# Пожертвование: вернуть не обязан, но и потратить на другое не вправе.
# Предоплата: вернуть обязан, десять дней, полпроцента в день просрочки.
# Паевой взнос: возврат только при выходе из кооператива, по уставу.
# Инвестирование: заём, доля, ЦФА — через платформу как оператора
# инвестиционной платформы (решение 633). Узел без статуса закрывает его
# настройкой `coop.investment_operator`.
# Состояния вклада. Четырёх не хватало: израсходованный материал нельзя
# перевести в «возвращён» — его нет, — а отклонение человеком и
# истечение срока это разные вещи, и складывать их в одну корзину значит
# портить репутацию тем, кого никто не отклонял.
CONTRIBUTION_STATES = [
    ('offered', 'Предложен'),
    ('accepted', 'Принят'),
    ('declined', 'Отклонён'),
    ('expired', 'Срок вышел'),
    ('withdrawn', 'Отозван'),
    ('consumed', 'Израсходован'),
    ('returned', 'Возвращён'),
    ('compensated', 'Возмещён деньгами'),
    ('released', 'Обязательство снято'),
    ('waived', 'Оставлен проекту'),
]

# Сколько дней у вкладчика на то, чтобы передумать. По закону период
# отзыва не обязателен — это продуктовое решение владельца 294.
WITHDRAW_DAYS = 7

# Границы срока сбора. Меньше двух недель никто не успеет узнать о
# проекте, больше полугода — это уже не срок, а его отсутствие.
MIN_DAYS = 14
MAX_DAYS = 180
DEFAULT_DAYS = 60

# Имя пустого черновика, который заводит «Добавить проект»: название
# обязательное, а запись нужна до первого нажатия клавиши (как у ресурса,
# навыка и вакансии).
DRAFT_NAME = 'Новый проект'

CONTRIBUTION_BASIS = [
    ('donation', 'Пожертвование'),
    ('prepay', 'Поддержка — предоплата за вознаграждение'),
    ('share', 'Паевой взнос пайщика'),
    ('investment', 'Инвестирование'),
]

# Решение 665 п. 3: пожертвование принимают НКО, ассоциации,
# потребительские кооперативы и люди. У коммерческих организаций, включая
# производственные кооперативы, и у коммерческих проектов вместо него —
# «Поддержка»: предоплата с вознаграждением.
NO_DONATION_FORMS = ('ooo', 'ao', 'pao', 'zao', 'oao', 'ip', 'kfh',
                     'hoz_part', 'pk', 'spk', 'artel', 'pt', 'kt',
                     'gup', 'mup')

# Кто держит деньги на время сбора. Счёта самой платформы здесь нет и не
# будет: деньги вкладчиков на нём — это сразу либо спецсчёт с ККТ и
# учётом в Росфинмониторинге, либо требование банковской лицензии.
PAYMENT_ROUTES = [
    ('nominal', 'Номинальный счёт в банке'),
    ('escrow', 'Эскроу-счёт'),
    ('contract', 'Смарт-контракт'),
    ('direct', 'Прямой платёж инициатору'),
]


def _days(count):
    """«1 день», «3 дня», «121 день» — для строки шкалы сбора."""
    tail = count % 100
    if 11 <= tail <= 14:
        word = 'дней'
    elif count % 10 == 1:
        word = 'день'
    elif 2 <= count % 10 <= 4:
        word = 'дня'
    else:
        word = 'дней'
    return '%s %s' % (count, word)


class ResPartnerShareholders(models.Model):
    _inherit = 'res.partner'

    def _coop_has_shareholders(self):
        """Бывают ли у организации пайщики — по её правовой форме.

        Пайщик (`member`) вступает не во всякую «кооперативную» форму:
        в ДАО, например, справочник оснований участия его не допускает,
        и правило «вклад только от члена» (решение 676) там упёрлось бы в
        членство, которого не получить.
        """
        self.ensure_one()
        if not (self.is_company and self.coop_is_cooperative):
            return False
        role = self.env['coop.membership.role'].sudo().search(
            [('code', '=', 'member')], limit=1)
        return bool(role) and role.fits_group(self.coop_legal_form_group_id)


class CoopProject(models.Model):
    """Проект платформы — краудресурсинг.

    Название раздела дано владельцем: краудресурсинг — следующая ступень
    после краудинвестинга. Разница в том, чем скидываются. В краудфандинге
    и краудинвестинге — только деньгами; здесь — чем угодно, что имеет
    стоимость: трудом, техникой, материалами, помещением, знаниями,
    деньгами.

    Отсюда всё устройство. Доля участника не вписывается руками, а
    складывается: его вклад, делённый на сумму всех вкладов. Иначе смену
    экскаваторщика и перевод на счёт не свести в одну величину, и
    «коллективный проект» распадётся на инвесторов и наёмных.

    Готовность — тоже следствие, а не оценка: собрано против нужного.

    Управление проектом здесь не ведётся. Для этого есть штатный модуль
    Odoo, и он подключается, когда проект собран и запущен: до этого
    момента вести нечего, а после — незачем изобретать своё.
    """
    _name = 'coop.project'
    _description = 'Проект (краудресурсинг)'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'coop.page.mixin', 'coop.media.mixin']
    # Лента проекта — для всех, кто его видит, а не только для тех, кто
    # вправе его править (задача 391 закрыла правку чужим). По умолчанию
    # движка писать в ленту может только правящий, и владелец 13.11.2026
    # получил «404: Not Found» на «Отправить сообщение» в чужом проекте.
    _mail_post_access = 'read'
    _coop_page_view = 'coop_projects.view_coop_project_form'
    _coop_role_field = 'partner_id'
    _coop_role_text = 'Вы инициатор'
    # Не по готовности: собранных проектов больше семидесяти, и при
    # сортировке по готовности вся первая страница каталога — сплошь
    # стопроцентные полосы. Со стороны это выглядит так, будто полоса
    # сломана и всегда полная.
    _order = 'id desc'

    name = fields.Char(string='Название', required=True, index=True, tracking=True)
    summary = fields.Char(
        string='Коротко о проекте',
        help='Одна строка, которую видно в каталоге.')
    description = fields.Html(string='Описание')

    state = fields.Selection(STATES, string='Состояние', default='draft',
        required=True, index=True, tracking=True,
        help='Идея — черновик, в каталоге её не видно. Сбор — проект '
             'ищет людей, ресурсы и деньги. Запущен — собранное позволяет '
             'начать, и здесь создаётся проект в модуле управления. '
             'Завершён — итоги и распределение. Заморожен — приостановлен '
             'до поры, объявления сняты, но проект жив и его можно '
             'возобновить. Отменён — закрыт совсем.')

    # Куда вернётся проект при разморозке. Хранится, потому что снаружи
    # «заморожен» одинаков, а внутри разница есть: сбор продолжают
    # собирать, запущенный — вести. Спрашивать об этом при разморозке
    # значило бы перекладывать на человека то, что система знает сама.
    resume_state = fields.Selection(
        STATES, string='Вернуться в', readonly=True, copy=False)

    kind = fields.Selection([
        ('cooperative', 'Кооперативный'),
        ('commercial', 'Коммерческий'),
        ('nonprofit', 'Некоммерческий'),
        ('dao', 'ДАО'),
    ], string='Вид проекта', default='cooperative', required=True, index=True,
        tracking=True,
        help='Как проект устроен внутри: кто принимает решения и как '
             'распределяется результат.')

    category_id = fields.Many2one(
        'coop.project.category', string='Тема', index=True, tracking=True,
        domain=[('parent_id', '=', False)])
    subcategory_id = fields.Many2one(
        'coop.project.category', string='Раздел', index=True,
        domain="[('parent_id', '=', category_id)]")
    city = fields.Char(string='Город', index=True)

    partner_id = fields.Many2one(
        'res.partner', string='Инициатор', required=True, index=True,
        default=lambda self: self.env.user._coop_publishing_partner(), tracking=True,
        help='Человек или организация, которые собирают проект.')
    author_id = fields.Many2one(
        'res.partner', string='Разместил', readonly=True, index=True,
        default=lambda self: self.env.user.partner_id,
        help='Кто из людей это разместил. У проекта частного лица '
             'совпадает с инициатором.')
    # «Разместил» показываем только у проекта организации (владелец
    # 12.11.2026): у частного лица разместил он сам, а чужой человек
    # рядом с инициатором-человеком сбивает с толку.
    partner_is_company = fields.Boolean(
        related='partner_id.is_company', string='Инициатор — организация')

    image_1920 = fields.Image(string='Изображение', max_width=1920, max_height=1920)
    image_512 = fields.Image(related='image_1920', max_width=512, max_height=512, store=True)

    # ── Ресурсы проекта ──────────────────────────────────────────────────
    currency_id = fields.Many2one(
        'res.currency', string='Валюта',
        default=lambda self: self.env.user._coop_acting_partner()._coop_currency())
    # Решение владельца 652 (11.11.2026): «Нужно» — сумма оценок всех
    # потребностей проекта, всех четырёх списков. Пай или доля строки
    # считается от него же, и столбец по всем спискам даёт 100 %. Раньше
    # «Нужно» вписывал инициатор, и нематериальным в нём места не было.
    # Закрытые потребности остаются в сумме: готовность не должна падать
    # от каждого принятого вклада. Проект без перечня потребностей держит
    # вписанное руками — поэтому поле вычисляемое, но не только для чтения.
    required_total = fields.Monetary(
        string='Нужно', currency_field='currency_id', tracking=True,
        compute='_compute_required_total', store=True, readonly=False,
        help='Сумма оценок всех потребностей проекта — материальных, '
             'трудовых, финансовых и нематериальных. Готовность, паи и '
             'доли считаются от неё.')
    contribution_ids = fields.One2many(
        'coop.project.contribution', 'project_id', string='Вклады')
    # Участники проекта — люди, чей вклад не отклонён, не отозван и не
    # истёк. Отдельной модели участия нет, и заводить её незачем: в
    # проекте участвуют тем, что вкладывают, — трудом, деньгами,
    # оборудованием. Решение 33 журнала владельца: в списке участников
    # у каждого роль в проекте перед городом; в макете роль бралась из
    # навыков человека, здесь — из его основной специализации.
    coop_participant_ids = fields.Many2many(
        'res.partner', string='Участники',
        compute='_compute_coop_participant_ids')
    can_contribute = fields.Boolean(
        string='Можно вложиться', compute='_compute_can_contribute',
        help='Проект собирает, и я не его инициатор.')
    contribution_total = fields.Monetary(
        string='Собрано', currency_field='currency_id',
        compute='_compute_contribution_total', store=True,
        help='Сумма подтверждённых вкладов. От неё считается доля каждого.')
    contributor_count = fields.Integer(
        string='Участников', compute='_compute_contribution_total', store=True)
    readiness = fields.Integer(
        string='Готовность', compute='_compute_readiness', store=True,
        help='Собрано против нужного. Не оценка, а следствие вкладов.')

    # ── Связь с управлением проектами ────────────────────────────────────
    project_id = fields.Many2one(
        'project.project', string='Проект в управлении', readonly=True,
        copy=False,
        help='Создаётся при запуске. До запуска вести нечего, поэтому '
             'пусто — это не пропуск, а состояние дел.')
    # Этап ведения показываем на карточке сбора, но правится он там, где
    # им и занимаются, — в управлении проектами. Две разные вещи рядом:
    # состояние сбора говорит, собрали ли; этап — где идут работы.
    project_stage_id = fields.Many2one(
        related='project_id.stage_id', string='Этап ведения', readonly=True,
        help='Столбец канбана в управлении проектами. Кооператив правит '
             'набор этапов сам: у стройки они одни, у разработки другие. '
             'Состояние сбора от них не зависит.')

    # Ход проекта — штатный отчёт Odoo, а не своя лента.
    #
    # «Новости проекта» из макета — это и есть отчёт о ходе: заголовок,
    # состояние, процент, дата, автор, описание, и он уходит подписчикам.
    # Своей моделью это писать нельзя: рядом с чаттером и стеной вышла бы
    # четвёртая сущность о том же самом. Пункт 14 разбора архитектора.
    #
    # На сборе показываем только последнее состояние — точкой в каталоге
    # и подписью на карточке. Сами отчёты живут у проекта в управлении,
    # там их и пишут.
    last_update_status = fields.Selection(
        related='project_id.last_update_status', string='Ход проекта',
        readonly=True,
        help='Последний отчёт о ходе. Пишется в управлении проектами: '
             'состояние сбора и состояние работ — разные вещи.')
    last_update_id = fields.Many2one(
        related='project_id.last_update_id', string='Последний отчёт',
        readonly=True)
    update_count = fields.Integer(
        string='Отчётов о ходе', compute='_compute_update_count')

    need_ids = fields.One2many(
        'coop.resource', 'project_id', string='Потребности',
        domain=[('listing_type', '=', 'request')],
        help='Что проекту нужно: объявления спроса в каталоге ресурсов. '
             'На каждое приходят предложения, и утверждается одно.')
    need_count = fields.Integer(string='Потребностей',
                                compute='_compute_need_count')

    # Состояния потребности, которые входят в «Нужно» (решение 652):
    # опубликованная и закрытая; черновик ещё не объявлен.
    NEED_COUNTED = ('published', 'closed')

    def _coop_needs_total(self):
        """Сумма оценок потребностей проекта — для «Нужно». Модули с
        другими видами потребностей (нематериальные) добавляют свои."""
        self.ensure_one()
        # У идеи строки ещё черновики: в каталог они выйдут с открытием
        # сбора (`ProjectAddPage`), а «Нужно всего» видно сразу.
        counted = self.NEED_COUNTED
        if self.state == 'draft':
            counted += ('draft',)
        return sum(self.need_ids.filtered(
            lambda n: n.state in counted).mapped('price'))

    @api.depends('need_ids.price', 'need_ids.state')
    def _compute_required_total(self):
        for project in self:
            total = project._coop_needs_total()
            project.required_total = total or project.required_total or 0.0
    new_offer_count = fields.Integer(
        string='Новых заявок', compute='_compute_new_offer_count')
    # Сколько откликов на потребности — дело участников проекта, а не
    # витрины (владелец 12.11.2026, задача 421). Ответственный за
    # потребность видит их, даже если сам ещё не вкладчик: разбирает он.
    coop_offers_visible = fields.Boolean(
        string='Видны отклики', compute='_compute_coop_offers_visible')
    # «Кто собирает» на странице добавления (`ProjectAddPage`, решение 625):
    # свой профиль и организации, где у человека есть «Публикации».
    coop_publisher_ids = fields.Many2many(
        'res.partner', string='От чьего имени можно',
        compute='_compute_coop_publisher_ids')
    # Основания, которых этому проекту выбрать нельзя, — через запятую:
    # страница добавления их не предлагает, а не отказывает при сохранении.
    coop_basis_blocked = fields.Char(
        string='Недоступные основания', compute='_compute_coop_basis_blocked')

    @api.depends_context('uid')
    @api.depends('partner_id')
    def _compute_coop_publisher_ids(self):
        partners = self.env.user.coop_publisher_partner_ids
        for record in self:
            record.coop_publisher_ids = partners | record.partner_id

    @api.depends('kind', 'partner_id')
    def _compute_coop_basis_blocked(self):
        for record in self:
            blocked = []
            if not record._coop_donation_allowed():
                blocked.append('donation')
            if not record._coop_investment_allowed():
                blocked.append('investment')
            if (record.kind != 'cooperative'
                    or not record.partner_id.is_company):
                blocked.append('share')
            record.coop_basis_blocked = ','.join(blocked)

    # «Управление проектом» — рабочая кухня команды, не витрина: кнопку
    # видят только участники (владелец 12.11.2026). Круг тот же, что у
    # управления и ленты, — `_project_team_users`.
    coop_is_team = fields.Boolean(
        string='В команде проекта', compute='_compute_coop_is_team')

    # Потребности по видам — списками, как в макете: «Необходимые
    # материальные ресурсы», «…трудовые», и так далее. Одним списком на
    # три десятка строк вкладчик не поймёт, что из этого он может закрыть:
    # сварщик ищет глазами труд, а не цемент.
    #
    # Отбор вида задан здесь, а не в представлении: тогда пустой раздел
    # прячется сам по пустоте поля, и держать счётчики не нужно.
    #
    # Списков три, а не четыре: решение владельца 632 от 28.10.2026 —
    # «Оборудование» больше не отдельный вид, оно внутри материальных.
    # Нематериальные (знания, чертежи, программы) — четвёртый список, но
    # не здесь: они живут своим модулем `coop_intangibles`.
    # Закрытые строки — тоже (решение 652): сумма сделки остаётся в
    # столбце, и пай по всем спискам даёт 100 %, а не только по открытым.
    NEED_PICK = [('listing_type', '=', 'request'),
                         ('state', 'in', ('published', 'closed'))]
    need_material_ids = fields.One2many(
        'coop.resource', 'project_id', string='Материальные потребности',
        domain=NEED_PICK + [('resource_type', '=', 'material')])
    need_labour_ids = fields.One2many(
        'coop.resource', 'project_id', string='Трудовые потребности',
        domain=NEED_PICK + [('resource_type', '=', 'labour')])
    need_financial_ids = fields.One2many(
        'coop.resource', 'project_id', string='Финансовые потребности',
        domain=NEED_PICK + [('resource_type', '=', 'financial')])

    # ── Срок сбора и правило закрытия ────────────────────────────────────
    #
    # Решение владельца 294. До него у проекта не было ни одной даты, и
    # сбор не кончался никогда: нельзя было ни показать «осталось
    # двенадцать дней», ни закрыть сбор, ни отличить заброшенный проект
    # от идущего.
    date_start = fields.Date(
        string='Сбор начат', readonly=True, copy=False,
        help='Ставится при открытии сбора.')
    date_deadline = fields.Date(
        string='Собираем до', tracking=True,
        help='Обязателен для открытия сбора: от него считается, сколько '
             'осталось, и по нему сбор закрывается сам.')
    days_left = fields.Integer(
        string='Осталось дней', compute='_compute_days_left')

    funding_rule = fields.Selection([
        ('all_or_nothing', 'Только полный сбор'),
        ('threshold', 'От порога'),
        ('keep_all', 'Оставляем собранное'),
    ], string='Правило закрытия', default='threshold', required=True,
        tracking=True,
        help='Что происходит, когда срок вышел. Полный сбор — не собрали '
             'сто процентов, сбор не удался. От порога — собрали больше '
             'порога, запускаемся на собранное. Оставляем собранное — '
             'запуск при любом сборе, но каждого вкладчика придётся '
             'спросить, вернуть ему деньги или оставить проекту.')
    funding_threshold = fields.Integer(
        string='Порог, %', default=70, tracking=True,
        help='При какой готовности проект считается собранным. Готовность '
             'у нас — сумма оценок разнородных вкладов, согласованных на '
             'глаз; требовать от неё точных ста процентов — ложная '
             'точность.')
    fallback_plan = fields.Text(
        string='Что сделаем, если соберём не всё',
        help='Обязательно, когда проект может запуститься на неполном '
             'сборе. Вкладчик должен читать не «порог 70 %», а что именно '
             'он получит при семидесяти процентах.')
    deadline_extensions = fields.Integer(
        string='Продлений срока', readonly=True, default=0, copy=False)

    # ── Правовой каркас ──────────────────────────────────────────────────
    contribution_basis = fields.Selection(
        CONTRIBUTION_BASIS, string='Основание по умолчанию',
        default='share', tracking=True,
        help='По умолчанию выбирается по виду проекта: пай, поддержка с '
             'вознаграждением, пожертвование или инвестирование. Участник '
             'может выбрать другое основание для своего денежного предложения.')
    payment_route = fields.Selection(
        PAYMENT_ROUTES, string='Кто держит деньги', default='nominal',
        tracking=True,
        help='Платформа получателем денег не бывает ни в каком варианте.')

    import_key = fields.Char(string='Ключ источника', index=True, copy=False)

    # Шкала сбора витрины (`ProjectPage`, `coop-fund`): заливка — готовность,
    # черта — порог запуска. Ширину и место черты разметкой формы не
    # задать, поэтому шкала собирается здесь.
    show_fund_html = fields.Html(
        string='Шкала сбора', compute='_compute_show_fund_html',
        sanitize=False)

    @api.depends('readiness', 'funding_threshold', 'funding_rule',
                 'days_left', 'state')
    def _compute_show_fund_html(self):
        from markupsafe import Markup, escape
        for record in self:
            done = max(0, min(record.readiness or 0, 100))
            threshold = (record.funding_threshold
                         if record.funding_rule == 'threshold' else 100)
            parts = [Markup('<span>готовность <b>%s %%</b></span>') % done]
            if record.funding_rule == 'threshold':
                parts.append(Markup('<span>порог запуска <b>%s %%</b></span>')
                             % threshold)
            if record.state == 'gathering' and record.days_left > 0:
                parts.append(Markup('<span>осталось <b>%s</b></span>')
                             % escape(_days(record.days_left)))
            record.show_fund_html = Markup(
                '<div class="coop-fund"><div class="coop-fund_bar" role="img" '
                'aria-label="Готовность %s %%, порог запуска %s %%">'
                '<i style="width:%s%%"></i><em style="left:%s%%"></em></div>'
                '<div class="coop-fund_row">%s</div></div>') % (
                    done, threshold, done, threshold, Markup('').join(parts))

    @api.depends('date_deadline', 'state')
    def _compute_days_left(self):
        today = fields.Date.context_today(self)
        for record in self:
            if record.state == 'gathering' and record.date_deadline:
                record.days_left = (record.date_deadline - today).days
            else:
                record.days_left = 0

    @api.constrains('funding_threshold')
    def _check_funding_threshold(self):
        for record in self:
            if not 50 <= record.funding_threshold <= 100:
                raise ValidationError(_(
                    'Порог сбора — от 50 до 100 процентов. Ниже половины '
                    'это уже другой проект, а не недособранный тот же.'))

    @api.constrains('state', 'fallback_plan', 'funding_rule',
                    'funding_threshold')
    def _check_fallback_plan(self):
        """Обещал запуститься на неполном сборе — скажи, что сделаешь."""
        for record in self:
            if record.state not in ('gathering', 'running'):
                continue
            partial = (record.funding_rule == 'keep_all'
                       or (record.funding_rule == 'threshold'
                           and record.funding_threshold < 100))
            if partial and not (record.fallback_plan or '').strip():
                raise ValidationError(_(
                    'Проект «%s» может запуститься на неполном сборе. '
                    'Напишите, что именно будет сделано в этом случае: '
                    'вкладчик читает не «порог 70 %%», а что он получит '
                    'при семидесяти процентах.') % record.name)

    @api.depends('need_ids.state')
    def _compute_need_count(self):
        for record in self:
            record.need_count = len(record.need_ids.filtered(
                lambda need: need.state == 'published'))

    analytics_money = fields.Html(
        string='Финансовые вклады', compute='_compute_analytics_money',
        sanitize=False)

    # Тон клеток графика по основанию денежного вклада (образец
    # OffersReviewPage): отдельный тон для каждого основания денежного
    # вклада; в одном проекте теперь могут быть разные основания.
    _MONEY_BASIS_TONES = {
        'share': ('паевой взнос', 'ink'),
        'donation': ('пожертвование', 'teal'),
        'prepay': ('предоплата', 'gold'),
        'investment': ('инвестиции', 'slate'),
    }

    @api.depends('contribution_ids.state', 'contribution_ids.value',
                 'contribution_ids.kind', 'contribution_ids.accepted_on',
                 'contribution_ids.contribution_basis', 'need_ids.price')
    def _compute_analytics_money(self):
        """Финансовые вклады: четыре плитки (собрано, вкладчиков, средний,
        возвращено) и поступления по дням за восемь недель клетками
        (`BlockChart`, задача 449)."""
        today = fields.Date.context_today(self)
        for project in self:
            money = project.contribution_ids.filtered(lambda c: c.kind == 'money')
            if not money:
                project.analytics_money = analytics_html(
                    [], empty=_('Денежных вкладов пока нет.'))
                continue
            taken = money.filtered(lambda c: c.state == 'accepted')
            returned = money.filtered(lambda c: c.state in ('returned', 'compensated'))
            total = sum(taken.mapped('value'))
            people = len(set(taken.mapped('partner_id').ids))
            need = sum(project.need_ids.filtered(
                lambda n: n.resource_type == 'financial').mapped('price'))
            values = sorted(taken.mapped('value'))
            median = values[len(values) // 2] if values else 0
            basis_values = dict(self.env['coop.project.contribution']
                                ._fields['contribution_basis'].selection)

            # Восемь недель до сегодня; если сбор шёл раньше — восемь
            # недель до последнего поступления, иначе график пуст.
            # Дата поступления — принятие; у перенесённых вкладов её нет,
            # тогда день предложения.
            def when(c):
                return c.accepted_on or c.offered_on
            dates = [when(c) for c in taken if when(c)]
            last = max(dates) if dates else today
            end = today if last >= today - timedelta(days=55) else last
            first = end - timedelta(days=55)
            days = {}
            for c in taken:
                day = when(c)
                if day and first <= day <= end:
                    basis = c.contribution_basis or project.contribution_basis
                    days.setdefault(day, {})
                    days[day][basis] = days[day].get(basis, 0) + c.value
            peak = max((sum(values.values()) for values in days.values()), default=0)
            # Полная высота — круглое число тысяч, клеток десять: при
            # пике 37 тыс. ось «0 · 20 · 40», клетка — 4 тыс. ₽.
            step, scale = 1000, 1
            while True:
                found = next((m * scale * 1000 for m in (1, 2, 4, 5)
                              if m * scale * 1000 * 10 >= peak), None)
                if found:
                    step = found
                    break
                scale *= 10
            top = step * 10
            columns = []
            for i in range(56):
                day = first + timedelta(days=i)
                amounts = days.get(day, {})
                amount = sum(amounts.values())
                parts = [(value, self._MONEY_BASIS_TONES.get(
                    basis, ('вклад', 'ink'))[1])
                    for basis, value in sorted(amounts.items()) if value]
                columns.append({
                    'parts': parts,
                    'title': '%s · %s ₽' % (day.strftime('%d.%m'), _money(amount)),
                    'now': day == today,
                })
            groups = [('%d.%02d' % ((first + timedelta(weeks=w)).day, (first + timedelta(weeks=w)).month),
                       7, w == 7 and end == today) for w in range(8)]
            used_bases = sorted({c.contribution_basis or project.contribution_basis
                                 for c in taken})
            chart = block_chart_html(
                columns, rows=10, top=top,
                ticks=['0', _money(top / 2000), _money(top / 1000)],
                keys=[(basis_values.get(basis, basis),
                       self._MONEY_BASIS_TONES.get(basis, ('вклад', 'ink'))[1])
                      for basis in used_bases], groups=groups,
                label=_('Поступления деньгами по дням, тысячи рублей'),
                caption=_('Столбец — день, клетка — %s ₽. Наведите на столбец — '
                          'сумма за день.', _money(step)))
            project.analytics_money = analytics_html(
                stats=[(_('Собрано деньгами'), '%s ₽' % _money(total),
                        _('из %s ₽ финансовых потребностей', _money(need)) if need else ''),
                       (_('Вкладчиков'), str(people),
                        (_('разные основания') if len(used_bases) > 1 else
                         _('основание — %s', basis_values.get(used_bases[0], '')))
                        if people and used_bases else ''),
                       (_('Средний вклад'), '%s ₽' % _money(total / people if people else 0),
                        _('медиана %s ₽', _money(median)) if values else ''),
                       (_('Возвращено'), '%s ₽' % _money(sum(returned.mapped('value'))),
                        _('отзывов не было') if not returned else
                        _('отозвано вкладов: %s', len(returned)))],
                chart=chart)

    @api.depends('contribution_ids.state', 'contribution_ids.need_id')
    def _compute_new_offer_count(self):
        for record in self:
            record.new_offer_count = len(record.contribution_ids.filtered(
                lambda offer: offer.need_id and offer.state == 'offered'))

    @api.depends_context('uid')
    @api.depends('partner_id', 'contribution_ids.state')
    def _compute_coop_offers_visible(self):
        user = self.env.user
        Need = self.env['coop.resource']
        for record in self:
            if not record.id:
                record.coop_offers_visible = False
                continue
            record.coop_offers_visible = bool(
                user in record._project_team_users()
                or Need.search_count([
                    ('project_id', '=', record.id),
                    ('need_manager_id', '=', user.partner_id.id)], limit=1))

    def _coop_need_deciders(self, fallback):
        """Кто утверждает заявки на потребности проекта.

        Владелец 15.11.2026: «сделай что бы только менеджер проекта мог
        редактировать сведения, утверждать заявки на потребности» и
        «инициатор = менеджер проекта»: запуск ставит менеджером самого
        инициатора, за организацию — её представителя (`project_id.user_id`).
        Он и только он; ответственный за потребность больше не утверждает.
        До запуска проекта в управлении нет — тогда как прежде (`fallback`:
        инициатор и ответственный за потребность)."""
        if not self:
            return fallback
        self.ensure_one()
        return self.project_id.user_id.partner_id or fallback

    @api.depends_context('uid')
    @api.depends('partner_id', 'contribution_ids.state')
    def _compute_coop_is_team(self):
        user = self.env.user
        for record in self:
            record.coop_is_team = bool(
                record.id and user in record._project_team_users())

    def action_open_offers(self):
        """Страница разбора заявок: потребности слева, заявки карточками.

        Колонки канбана — потребности проекта, карточки — предложения на
        них. Принять и отклонить — прежние действия вклада, права и
        извещения те же (`action_accept`, `action_decline`)."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Заявки на потребности — %s', self.name),
            'res_model': 'coop.project.contribution',
            'view_mode': 'kanban,list,form',
            'views': [(self.env.ref('coop_projects.view_coop_contribution_offers_kanban').id, 'kanban'),
                      (False, 'list'), (False, 'form')],
            'search_view_id': self.env.ref('coop_projects.view_coop_contribution_offers_search').id,
            'domain': [('project_id', '=', self.id), ('need_id', '!=', False)],
            'context': {'default_project_id': self.id,
                        'search_default_new_offers': 1},
        }

    @api.depends('contribution_ids.value', 'contribution_ids.state')
    def _compute_contribution_total(self):
        for record in self:
            accepted = record.contribution_ids.filtered(
                lambda c: c.state == 'accepted')
            record.contribution_total = sum(accepted.mapped('value'))
            record.contributor_count = len(accepted.mapped('partner_id'))

    @api.depends('contribution_total', 'required_total')
    def _compute_readiness(self):
        """Готовность как есть, без потолка в сто процентов.

        Обрезка прятала перебор: проект, собравший втрое больше нужного,
        показывал ровно сто — и вкладчик не видел ни того, что деньги
        уже не нужны, ни того, что проект собрал вдвое. Ограничивать
        надо ширину полосы в вёрстке, а не само число: полоса и процент
        отвечают на разные вопросы.
        """
        for record in self:
            if record.required_total:
                record.readiness = round(
                    record.contribution_total / record.required_total * 100)
            else:
                record.readiness = 0

    @api.onchange('category_id')
    def _onchange_category(self):
        if self.subcategory_id.parent_id != self.category_id:
            self.subcategory_id = False

    # ── Действия ─────────────────────────────────────────────────────────

    # ── Этапы ведения ────────────────────────────────────────────────────
    #
    # Соответствие штатных этапов Odoo нашим. Нужно один раз — при
    # переходе; дальше проекты заводятся сразу на нашем наборе.
    STAGE_MAP = {
        'project.project_project_stage_0': 'coop_projects.project_stage_preparation',
        'project.project_project_stage_1': 'coop_projects.project_stage_work',
        'project.project_project_stage_2': 'coop_projects.project_stage_settlement',
        'project.project_project_stage_3': 'coop_projects.project_stage_stopped',
    }

    @api.model
    def adopt_project_stages(self):
        """Перевести ведение проектов на кооперативные этапы.

        Штатные этапы Odoo общие для любой конторы: «К выполнению»,
        «В процессе», «Готово», «Отменено». Кооперативный проект после
        запуска идёт иначе — подготовка, закупки, работы, приёмка,
        распределение, — и приёмка там не формальность: результат
        принимают те, кто вкладывался.

        Прежние этапы уводятся в архив, а не удаляются: они объявлены в
        чужом модуле с защитой от обновления, и удалённое вернулось бы
        при первой переустановке. Проекты, стоявшие на них,
        переставляются по соответствию — иначе сотня управляемых
        проектов осталась бы без этапа вовсе.

        Вызов идемпотентный: нечего переставлять — ничего не делает.
        """
        Stage = self.env['project.project.stage'].sudo()
        Project = self.env['project.project'].sudo()
        moved = archived = 0
        for old_xmlid, new_xmlid in self.STAGE_MAP.items():
            old = self.env.ref(old_xmlid, raise_if_not_found=False)
            new = self.env.ref(new_xmlid, raise_if_not_found=False)
            if not old or not new:
                continue
            on_old = Project.with_context(active_test=False).search(
                [('stage_id', '=', old.id)])
            if on_old:
                on_old.write({'stage_id': new.id})
                moved += len(on_old)
            if old.active:
                old.active = False
                archived += 1
        # Этап есть не у всех: проект, заведённый до появления набора,
        # мог остаться вовсе без него.
        first = self.env.ref('coop_projects.project_stage_preparation',
                             raise_if_not_found=False)
        if first:
            homeless = Project.with_context(active_test=False).search(
                [('stage_id', '=', False)])
            if homeless:
                homeless.write({'stage_id': first.id})
                moved += len(homeless)
        if moved or archived:
            _logger.info('Этапы ведения: переставлено проектов %s, '
                         'убрано в архив прежних этапов %s', moved, archived)
        return moved

    @api.model
    def recompute_readiness(self):
        """Пересчитать готовность там, где она осталась обрезанной.

        Поле хранимое, и от правки формулы само не пересчитывается: Odoo
        трогает вычисляемое поле, только когда меняется то, от чего оно
        зависит. Здесь не изменилось ни «собрано», ни «нужно» — изменился
        код, а обновление модуля об этом не знает.

        Ищем признак обрезки: собрано больше нужного, а готовность ровно
        сто. Ничего не нашли — выходим, поэтому вызывать можно при каждом
        обновлении.
        """
        capped = self.search([
            ('readiness', '=', 100),
            ('required_total', '>', 0),
        ]).filtered(
            lambda p: p.contribution_total > p.required_total)
        if not capped:
            return 0
        self.env.add_to_compute(self._fields['readiness'], capped)
        capped.flush_recordset(['readiness'])
        _logger.info('Готовность пересчитана без потолка: %s проектов',
                     len(capped))
        return len(capped)

    def action_open_gathering(self):
        """Открыть сбор.

        Нужна подтверждённая личность: проект собирает чужие деньги и
        чужой труд, и знать, кто его собирает, вправе каждый вкладчик.
        """
        for record in self:
            # Заготовку «Новый проект» в каталоге не найдут и не поймут.
            if not record.name or record.name.strip() == DRAFT_NAME:
                raise UserError(_(
                    'Напишите название проекта. «%s» — это заготовка, по '
                    'ней проект не найдут.') % DRAFT_NAME)
            record.partner_id.coop_require_level(
                'identity', _('открыть сбор по проекту'))
            if not record.required_total:
                raise UserError(_(
                    'У проекта «%s» не указано, сколько нужно. Без этого '
                    'готовность считать не от чего, и вкладчик не увидит, '
                    'сколько ещё собирать.') % record.name)
            record._check_investment_allowed()
            today = fields.Date.context_today(record)
            if not record.date_deadline:
                record.date_deadline = today + timedelta(days=DEFAULT_DAYS)
            days = (record.date_deadline - today).days
            if not MIN_DAYS <= days <= MAX_DAYS:
                raise UserError(_(
                    'Срок сбора — от %(min)s до %(max)s дней. У проекта '
                    '«%(name)s» выходит %(days)s. Меньше двух недель никто '
                    'не успеет узнать о проекте, больше полугода — это уже '
                    'не срок, а его отсутствие.',
                    min=MIN_DAYS, max=MAX_DAYS, name=record.name, days=days))
            record.date_start = today
            # Строки — раньше состояния: иначе «Нужно» на миг считалось бы
            # без них.
            record._coop_publish_needs()
            record.state = 'gathering'
        return True

    def _coop_publish_needs(self):
        """Строки идеи выходят в каталог спроса вместе с открытием сбора."""
        for record in self:
            for need in record.need_ids.filtered(lambda n: n.state == 'draft'):
                need.write({
                    'state': 'published',
                    'owner_id': record.partner_id.id,
                    'city': need.city or record.city,
                })

    @api.model
    def action_new_project(self):
        """«Добавить проект»: завести черновик и открыть страницу добавления.

        Запись нужна сразу, как у ресурса, навыка и вакансии: строки
        потребностей и снимок сохраняются только в существующую запись.
        Идею никто, кроме инициатора, не видит.
        """
        draft = self.create({
            'state': 'draft',
            'name': DRAFT_NAME,
            'city': self.env.user._coop_acting_partner().city or False,
        })
        return draft.action_edit_project()

    def action_edit_project(self):
        """Вернуться к заполнению идеи на странице добавления."""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coop_projects.action_coop_project_add')
        action['res_id'] = self.id
        return action

    def action_open_from_add(self):
        """«Открыть сбор» со страницы добавления — и сразу на витрину."""
        self.ensure_one()
        if not self.date_deadline:
            raise UserError(_('Укажите, до какого дня собираем.'))
        self.action_open_gathering()
        return self.action_done_editing()

    def action_save_idea(self):
        """«Сохранить идею»: запись уже сохранена — к своим проектам."""
        action = self.env['ir.actions.act_window']._for_xml_id(
            'coop_projects.action_coop_my_projects')
        action['target'] = 'main'
        return action

    def action_done_editing(self):
        """На витрину проекта, путь заново."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'coop.project',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(self.env.ref('coop_projects.view_coop_project_form').id, 'form')],
            'target': 'main',
        }

    @api.constrains('contribution_basis', 'kind', 'partner_id')
    def _check_project_contribution_basis(self):
        """Инвестирование — коммерческому проекту и ДАО организации.

        Заём, доля и ЦФА через инвестиционную платформу привлекает
        юридическое лицо или предприниматель, а не человек от своего
        имени; и доля, которая должна приносить прибыль (задача 387),
        бывает только в коммерческом проекте и в ДАО.
        """
        for record in self:
            if (record.contribution_basis == 'share'
                    and (record.kind != 'cooperative'
                         or not record.partner_id.is_company)):
                raise ValidationError(_(
                    'Паевой взнос — основание кооперативного проекта '
                    'организации.'))
            if record.contribution_basis != 'investment':
                continue
            if record.kind not in ('commercial', 'dao'):
                raise ValidationError(_(
                    'Инвестирование возможно в коммерческом проекте или в '
                    'ДАО. В кооперативном вносят паевые взносы, в '
                    'некоммерческом — пожертвования.'))
            if not record.partner_id.is_company:
                raise ValidationError(_(
                    'Инвестиции привлекает организация, а не человек от '
                    'своего имени. Выберите предоплату или пожертвование '
                    'либо разместите проект от имени организации.'))

    def _coop_investment_allowed(self):
        self.ensure_one()
        return self.kind in ('commercial', 'dao') and self.partner_id.is_company

    def _coop_donation_allowed(self):
        self.ensure_one()
        if self.kind == 'commercial':
            return False
        org = self.partner_id
        return not (org.is_company and org.coop_legal_form_id.code
                    in NO_DONATION_FORMS)

    def _coop_basis_for_kind(self, kind, partner):
        """Основание по умолчанию для нового проекта данного вида."""
        basis = {
            'commercial': 'prepay',
            'nonprofit': 'donation',
            'cooperative': 'share',
            'dao': 'investment',
        }.get(kind, 'donation')
        probe = self.new({
            'kind': kind,
            'partner_id': partner.id if partner else False,
        })
        if basis == 'share' and not probe.partner_id.is_company:
            basis = 'donation'
        if basis == 'donation' and not probe._coop_donation_allowed():
            return 'prepay'
        if basis == 'investment' and not probe._coop_investment_allowed():
            return ('donation' if probe._coop_donation_allowed()
                    else 'prepay')
        return basis

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if ('contribution_basis' in fields_list
                and not self.env.context.get('default_contribution_basis')):
            partner = self.env['res.partner'].browse(
                values.get('partner_id')
                or self.env.context.get('default_partner_id')
                or self.env.user._coop_publishing_partner().id)
            values['contribution_basis'] = self._coop_basis_for_kind(
                values.get('kind') or self.env.context.get(
                    'default_kind', 'cooperative'), partner)
        return values

    @api.model_create_multi
    def create(self, vals_list):
        """У нового проекта основание по умолчанию соответствует его виду."""
        Partner = self.env['res.partner']
        for vals in vals_list:
            if vals.get('contribution_basis'):
                continue
            partner = Partner.browse(vals.get('partner_id'))
            if not partner:
                partner = self.env.user._coop_publishing_partner()
            vals['contribution_basis'] = self._coop_basis_for_kind(
                vals.get('kind') or 'cooperative', partner)
        return super().create(vals_list)

    @api.onchange('partner_id', 'kind')
    def _onchange_default_basis(self):
        for record in self:
            if record.kind:
                record.contribution_basis = record._coop_basis_for_kind(
                    record.kind, record.partner_id)

    @api.constrains('contribution_basis', 'kind', 'partner_id')
    def _check_donation_basis(self):
        """Пожертвование — только тому, кто вправе его принять (665 п. 3)."""
        for record in self:
            if (record.contribution_basis == 'donation'
                    and not record._coop_donation_allowed()):
                raise ValidationError(_(
                    'Пожертвования принимают некоммерческие организации, '
                    'ассоциации, потребительские кооперативы и люди. Для '
                    'проекта «%s» выберите «Поддержка — предоплата за '
                    'вознаграждение».') % record.name)

    def _check_investment_allowed(self, basis=None):
        """Инвестиционный сбор — на узле со статусом оператора.

        Решение владельца 294: разрешены все четыре основания, включая
        инвестирование. Заём, доля и ЦФА через платформу требуют статуса
        оператора инвестиционной платформы; решение 633 (28.10.2026) —
        платформа им обладает, поэтому сбор открыт по умолчанию. Узел
        федерации без такого статуса закрывает его параметром
        `coop.investment_operator` = False.
        """
        self.ensure_one()
        if (basis or self.contribution_basis) != 'investment':
            return
        allowed = self.env['ir.config_parameter'].sudo().get_str(
            'coop.investment_operator')
        if allowed in ('False', 'false', '0'):
            raise UserError(_(
                'Узел, на котором размещён проект, не ведёт инвестиционные '
                'сборы: заём, доля и цифровые права идут только через '
                'оператора инвестиционной платформы. Выберите другое '
                'основание — пожертвование, предоплату за вознаграждение '
                'или паевой взнос — или разместите проект на узле '
                'платформы.'))

    def _required_readiness(self):
        """При какой готовности проект считается собранным."""
        self.ensure_one()
        if self.funding_rule == 'all_or_nothing':
            return 100
        if self.funding_rule == 'threshold':
            return self.funding_threshold
        return 0

    @api.depends('contribution_ids.partner_id', 'contribution_ids.state')
    def _compute_coop_participant_ids(self):
        gone = ('declined', 'expired', 'withdrawn')
        for project in self:
            project.coop_participant_ids = project.contribution_ids.filtered(
                lambda c: c.state not in gone).partner_id

    @api.depends_context('uid')
    @api.depends('state', 'partner_id')
    def _compute_can_contribute(self):
        """Условия вклада одним признаком — тем же, что и у проверки.

        Кнопку показывает он, отказ выдаёт окно вклада. Разойдись они
        — и человек увидел бы кнопку, которая отвечает ошибкой.
        """
        mine = self.env.user.coop_actor_partner_ids
        for record in self:
            record.can_contribute = bool(
                record.state == 'gathering'
                and record.partner_id not in mine)

    def _coop_members_only(self):
        """Вклад сюда — только от членов (решение 676).

        Пай бывает только в кооперативе: правило — для кооперативного
        проекта организации кооперативной формы. Рабочая группа платформы
        или ООО с «кооперативным» проектом паевого фонда не имеют.
        """
        self.ensure_one()
        return (self.kind == 'cooperative'
                and self.partner_id._coop_has_shareholders())

    def _coop_is_member(self, partner):
        self.ensure_one()
        return bool(self.env['coop.membership'].sudo().search_count([
            ('partner_id', '=', partner.id),
            ('organization_id', '=', self.partner_id.id),
            ('state', '=', 'active'),
        ], limit=1))

    @api.model
    def _coop_contributor_pairs(self):
        """Пары (вкладчик, кооператив) по решению 676 → день первого вклада.

        Один отбор на приём в члены и на чистку состава в демо
        (`load_memberships.trim_memberships`): чистка, не знавшая этих пар,
        снимала членства вкладчиков сверх предела, а приём заводил их снова —
        каждая выкатка пересоздавала ~130 членств (№ 458).
        """
        contributions = self.env['coop.project.contribution'].sudo().search([
            ('project_id.kind', '=', 'cooperative'),
            ('project_id.partner_id.coop_is_cooperative', '=', True),
        ], order='offered_on, id').filtered(
            lambda c: c.project_id.partner_id._coop_has_shareholders())
        first = {}
        for contribution in contributions:
            key = (contribution.partner_id.id,
                   contribution.project_id.partner_id.id)
            if contribution.partner_id == contribution.project_id.partner_id:
                continue
            day = contribution.offered_on or fields.Date.context_today(self)
            if key not in first or day < first[key]:
                first[key] = day
        return first

    @api.model
    def _coop_admit_contributors(self):
        """Демо по решению 676: вкладчиков-нечленов — в члены.

        Выбор владельца 13.11.2026: вклады и паи остаются, а вкладчик
        оформляется членом кооператива с датой вступления до первого
        вклада. Открытое заявление принимается, прекращённого членства
        нет — заводится новое. Вызывается миграцией и последним шагом
        загрузки демо; повторный вызов ничего не меняет.
        """
        Membership = self.env['coop.membership'].sudo()
        admitted = 0
        for (partner_id, org_id), day in self._coop_contributor_pairs().items():
            open_one = Membership.search([
                ('partner_id', '=', partner_id),
                ('organization_id', '=', org_id),
                ('state', 'in', ('applied', 'active', 'leaving')),
            ], limit=1)
            if open_one.state in ('active', 'leaving'):
                continue
            joined = day - timedelta(days=7 + (partner_id + org_id) % 60)
            basis = _('Решение правления о приёме от %s') % joined.strftime(
                '%d.%m.%Y')
            if open_one:
                open_one.write({'state': 'active', 'joined_on': joined,
                                'admission_basis': basis})
            else:
                org = self.env['res.partner'].browse(org_id)
                values = {
                    'partner_id': partner_id, 'organization_id': org_id,
                    'state': 'active', 'joined_on': joined,
                    'admission_basis': basis,
                }
                # Роль — по правовой форме кооператива: пайщик, если
                # подходит, иначе первое подходящее основание участия.
                group = org.coop_legal_form_group_id
                allowed = self.env['coop.membership.role'].sudo().search(
                    []).filtered(lambda r: r.fits_group(group))
                role = (allowed.filtered(lambda r: r.code == 'member')[:1]
                        or allowed.filtered(lambda r: r.code in (
                            'associate', 'participant', 'founder'))[:1])
                if role:
                    values['role_id'] = role.id
                Membership.create(values)
            admitted += 1
        return admitted

    def action_contribute(self):
        """Открыть окно вклада.

        Вклад описан моделью до мелочей, а внести его было нечем: на
        странице проекта только действия инициатора. Проект собирал
        деньги и вещи, и собирать их было неоткуда.
        """
        self.ensure_one()
        # Нечлену кооператива — «Участвовать»: вклад ему закрыт, но
        # путей три (задача 445).
        me = self.env.user._coop_acting_partner()
        title = (_('Участвовать в проекте «%s»')
                 if self._coop_members_only() and not self._coop_is_member(me)
                 else _('Вклад в проект «%s»'))
        return {
            'type': 'ir.actions.act_window',
            'name': title % self.name,
            'res_model': 'coop.project.contribute',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_project_id': self.id},
        }

    def action_launch(self):
        """Запустить проект и завести его в модуле управления.

        Ровно та точка, о которой говорил владелец: до неё вести нечего,
        после неё — незачем изобретать своё. Задачи, сроки и учёт времени
        берём готовыми.
        """
        for record in self:
            need = record._required_readiness()
            if record.readiness < need:
                raise UserError(_(
                    'Проект «%(name)s» собран на %(done)s%%, а по его '
                    'правилу закрытия нужно %(need)s%%. Запускать '
                    'недособранный проект значит обещать вкладчикам то, на '
                    'что не хватает.',
                    name=record.name, done=record.readiness, need=need))
            if not record.project_id:
                record.project_id = record._create_managed_project()
            record.state = 'running'
        return True

    def _create_managed_project(self):
        """Завести проект в штатном модуле управления.

        Обязательные поля туда добавляют другие модули Odoo — например,
        «Продажи и проекты» требует указать способ выставления счетов, и
        без него запись не создаётся вовсе. Перечислять их списком нельзя:
        набор зависит от того, что установлено на узле. Поэтому
        заполняются те, что действительно есть у модели, и значением по
        умолчанию самой Odoo.
        """
        self.ensure_one()
        Project = self.env['project.project'].sudo()
        values = {
            'name': self.name,
            'partner_id': self.partner_id.id,
            # Название задач у проекта — не перевод, а его собственное
            # поле, и по умолчанию оно английское. На карточке это
            # выглядит как «8 Tasks» посреди русского интерфейса, и
            # никаким обновлением языка не лечится: правится значение, а
            # не строка.
            'label_tasks': 'Задачи',
            # Видимость «по приглашению» — штатная механика Odoo, и она
            # ровно то, что нужно: проект виден подписчикам и тем, на кого
            # назначены задачи. Своих правил доступа для этого писать не
            # надо (решение владельца от 2026-09-14).
            'privacy_visibility': 'followers',
        }
        # Руководитель — сам инициатор, а за организацию — её
        # представитель. Пустым поле оставлять нельзя: движок подставит
        # того, кто запускает, а запуск идёт от системы.
        lead = (self.partner_id.user_ids
                or Project._coop_partner_users(self.partner_id))[:1]
        values['user_id'] = lead.id or False
        # Первый этап ведения ставим сами. Odoo подставила бы свой
        # первый по порядку, а наш набор кооперативный: проект начинается
        # с подготовки, а не с «К выполнению».
        stage = self.env.ref('coop_projects.project_stage_preparation',
                             raise_if_not_found=False)
        if stage:
            values['stage_id'] = stage.id
        # Способ выставления счетов приходит из модуля учёта времени: поле
        # вычисляемое, но обязательное, и его расчёт значения не даёт —
        # он лишь понижает «вручную» до «без счетов». Пустым его колонка
        # не принимает, поэтому заполняем сами.
        if 'billing_type' in Project._fields:
            values['billing_type'] = 'not_billable'
        # Вехи включаем сразу: по ним в управлении видно, чего проект уже
        # достиг. Пункт 16 разбора архитектора.
        if 'allow_milestones' in Project._fields:
            values['allow_milestones'] = True
        # Этапы задач — общие для платформы. Без них движок заведёт
        # проекту свои четыре английских «New / In Progress / Done /
        # Cancelled».
        task_stages = Project._coop_task_stages()
        if task_stages:
            values['type_ids'] = [(6, 0, task_stages.ids)]
        for name, field in Project._fields.items():
            if name in values or not field.store or field.type != 'selection':
                continue
            # Вычисляемое, но правимое поле тоже надо заполнить: расчёт
            # такого поля не обязан дать значение — у «способа выставления
            # счетов» он его и не даёт, а колонка при этом не допускает
            # пустоты. Полностью вычисляемые пропускаем: их считает Odoo.
            if field.compute and field.readonly:
                continue
            if not field.required:
                continue
            default = field.default
            if callable(default):
                default = default(Project)
            options = [code for code, _label in (field.selection or [])]
            values[name] = default or (options[0] if options else False)
        project = Project.create(values)
        project.message_subscribe(partner_ids=self._project_followers().ids)
        self._create_milestones(project)
        project._coop_add_team(self._project_team_users())
        return project

    @api.model
    def backfill_milestones(self):
        """Завести вехи тем, кто запустился раньше их появления.

        Вехи ставятся при запуске, а запущенные проекты на платформе уже
        есть — и без этого прохода веха была бы только у будущих. Идём по
        тем, у кого вех нет, поэтому повторный запуск безвреден.
        """
        if 'project.milestone' not in self.env:
            return 0
        Milestone = self.env['project.milestone'].sudo()
        done = 0
        for fee in self.search([('project_id', '!=', False)]):
            if Milestone.search_count([('project_id', '=', fee.project_id.id)]):
                continue
            fee._create_milestones(fee.project_id)
            if not fee.project_id.allow_milestones:
                fee.project_id.sudo().allow_milestones = True
            done += 1
        if done:
            _logger.info('Вехи заведены проектам: %s', done)
        return done

    def _create_milestones(self, project):
        """Перенести ступени сбора в вехи проекта.

        Пункт 16 разбора архитектора. У сбора две ступени, и обе известны
        до запуска: порог, при котором проект вправе стартовать, и полный
        сбор. Обе переносятся в штатные вехи — по ним в управлении видно,
        с чем проект вышел в работу.

        Ступеней сверх полного сбора («собрали вдвое — сделаем вторую
        очередь») здесь нет намеренно: их назначает инициатор, а такого
        поля у нас пока нет. Выдумывать лестницу за него значит обещать
        вкладчику то, чего никто не обещал.

        Вехи заводятся при запуске, а не при открытии сбора: у штатной
        вехи обязателен проект, а проект в управлении появляется ровно в
        момент запуска.
        """
        self.ensure_one()
        if 'project.milestone' not in self.env:
            return
        Milestone = self.env['project.milestone'].sudo()
        threshold = self.required_total * (self.funding_threshold or 100) / 100.0
        levels = [
            ('Порог запуска — %s ₽' % _money(threshold), threshold, 10),
            ('Полный сбор — %s ₽' % _money(self.required_total),
             self.required_total, 20),
        ]
        # При стопроцентном пороге обе ступени совпадают — вторую не
        # заводим: две одинаковые вехи в управлении выглядят ошибкой.
        if self.funding_threshold and self.funding_threshold >= 100:
            levels = levels[1:]
        for title, amount, sort_order in levels:
            Milestone.create({
                'name': title,
                'project_id': project.id,
                'sequence': sort_order,
                'deadline': self.date_deadline or False,
                # Достигнута — если к моменту запуска собрано столько.
                # Это не оценка, а факт вкладов на сегодня.
                'is_reached': self.contribution_total >= amount,
            })

    def _project_followers(self):
        """Кто получает ленту проекта: инициатор и принятые вкладчики.

        Подписка даёт ленту, но не доступ: в Odoo 20 видимость «followers»
        означает команду проекта (`allowed_internal_user_ids`), а не
        подписчиков. Решение 286 исходило из обратного, и проект видел
        один инициатор (разбор ux 08.10.2026). Доступ — `_project_team_users`.
        """
        self.ensure_one()
        partners = self.partner_id
        partners |= self.contribution_ids.filtered(
            lambda c: c.state == 'accepted').mapped('partner_id')
        return partners

    def _project_team_users(self):
        """Кто видит проект в управлении: те же, кто получает ленту.

        Вкладчик видит проект, даже если задач у него нет (решение 452).
        За организацию — её действующие члены с полномочием действовать от
        её имени: тот же круг, что `coop_actor_partner_ids`.
        """
        self.ensure_one()
        return self.env['project.project']._coop_partner_users(
            self._project_followers())

    # ── Лента новостей проекта ────────────────────────────────────────
    #
    # Владелец 14.11.2026 (№ 446): «надо сделать что бы на стену могли
    # писать только участники проекта, поле кому убрать, просто стена
    # должна быть». Первая запись «123» в «Общественной библиотеке»
    # висела с красным крестиком: штатный чаттер подставил в «Кому»
    # инициатора — АНО «Мастерская будущего» — и слал запись письмом, а
    # почты у людей платформы нет. Стена писем не шлёт.

    def message_post(self, **kwargs):
        """Писать в ленту — только команде проекта: инициатор и принятые
        вкладчики, за организацию — её члены с полномочием
        (`_project_team_users`, тот же круг, что `coop_is_team`).

        Проверяется пользователь запроса, а не `env.su`: поле ленты движок
        публикует через `sudo()` (`/mail/message/post`), и проверка по
        `su` пропускала бы любого. Служебные извещения (не `comment`) и
        записи суперпользователя — загрузчики, кроны — как прежде.
        """
        if (kwargs.get('message_type') == 'comment'
                and not self.env.user._is_superuser()):
            user = self.env.user
            if any(user not in project.sudo()._project_team_users()
                   for project in self):
                raise AccessError(_(
                    'Писать в ленту проекта могут только его участники.'))
        return super().message_post(**kwargs)

    def _message_get_suggested_recipients_batch(self, *args, **kwargs):
        """Строки «Кому» у ленты проекта нет — и адресатов она не предлагает.

        Словарь по номерам записей: штатный
        `_message_get_suggested_recipients` берёт из ответа `[self.id]`
        (так же у карточки участника, `coop_base/models/res_partner.py`).
        """
        return {record.id: [] for record in self}

    def _notify_get_recipients(self, message, **kwargs):
        """Лента — не рассылка: то же правило, что у ленты «Управления
        проектом» (`project.project._notify_get_recipients`, владелец
        15.11.2026). Подписчикам — ничего, отмеченным через @ людям
        платформы — во «Входящие», писем нет вовсе.
        """
        kwargs['notify_skip_followers'] = True
        recipients = super()._notify_get_recipients(message, **kwargs)
        recipients = [r for r in recipients if r.get('uid') and not r.get('ushare')]
        for rdata in recipients:
            rdata['notif'] = 'inbox'
        return recipients

    @api.model
    def grant_project_access(self):
        """Право вести проекты — каждому участнику платформы.

        Решение владельца от 2026-09-14: раздел «Управление проектами»
        виден всем. Без права пользователя проектов штатный модуль
        прячет и меню, и сами записи — участник не увидел бы ни своих
        задач, ни сроков.

        Записью в XML это не сделать: `base.group_user` помечена как
        необновляемая, и правка молча пропускается — проверено, поле
        осталось прежним при нулевых ошибках в журнале.

        Роль руководителя проектов не выдаётся намеренно: она открывает
        все проекты узла целиком.
        """
        base_group = self.env.ref('base.group_user', raise_if_not_found=False)
        project_group = self.env.ref('project.group_project_user',
                                     raise_if_not_found=False)
        if not base_group or not project_group:
            return False
        # Право видеть и менять этапы ведения — оттуда же. Без него
        # штатный модуль прячет столбцы канбана целиком: этапы заведены,
        # проекты по ним разложены, а участник видит один общий список.
        stages_group = self.env.ref('project.group_project_stages',
                                    raise_if_not_found=False)
        wanted = project_group
        if stages_group:
            wanted |= stages_group
        # Зависимости задач — тоже всем (решение 452, этап 3): без группы
        # поле «Ждёт» и состояние «Ожидание» скрыты, и шаг, который нельзя
        # начать до предыдущего, выглядит просто незапущенным.
        dependencies_group = self.env.ref('project.group_project_task_dependencies',
                                          raise_if_not_found=False)
        if dependencies_group:
            wanted |= dependencies_group
        missing = wanted - base_group.implied_ids
        if not missing:
            return True
        base_group.sudo().write({
            'implied_ids': [(4, group.id) for group in missing]})
        _logger.info('Права на ведение проектов выданы всем участникам: %s',
                     ', '.join(missing.mapped('name')))
        return True

    @api.model
    def backfill_managed_projects(self, limit=None):
        """Завести управляемый проект тем, кто запущен, но связи не имеет.

        Связь `project_id` заполняется при запуске — но запущенные
        проекты появились на платформе иначе: их завёл загрузчик
        наполнения сразу в нужном состоянии, минуя `action_launch`. В
        итоге поле объявлено, механика написана, а в базе пусто у всех
        двухсот записей: две вселенные проектов без единой точки
        касания.

        Добор идёт только по запущенным и завершённым. Идее и сбору
        управляемый проект не нужен: вести там пока нечего, и заводить
        его заранее значило бы засорить раздел управления пустыми
        карточками.

        Вызывается при обновлении модуля и безопасен к повторению: тем,
        у кого связь уже есть, ничего не делает.
        """
        # Заодно чиним название задач: по умолчанию оно английское, и на
        # карточке выходит «8 Tasks» посреди русского интерфейса. Это не
        # перевод, а поле проекта, и обновлением языка не лечится.
        #
        # Не трогаем то, что завела сама Odoo своими данными: у её
        # служебных проектов название не наше дело. Всё остальное на
        # платформе — наше, включая заглушки, оставшиеся от наполнения.
        Project = self.env['project.project'].sudo()
        theirs = self.env['ir.model.data'].sudo().search([
            ('model', '=', 'project.project')]).mapped('res_id')
        stale = Project.with_context(active_test=False).search([
            ('id', 'not in', theirs)])
        stale = stale.filtered(lambda p: p.label_tasks in (False, 'Tasks'))
        if stale:
            stale.write({'label_tasks': 'Задачи'})
            _logger.info('Название задач поправлено у %s проектов', len(stale))

        # Видимость и подписки у уже заведённых проектов: они создавались
        # до того, как видимость стала «по приглашению», и остались
        # открытыми всем.
        linked = self.search([('project_id', '!=', False)])
        opened = linked.filtered(
            lambda c: c.project_id.privacy_visibility != 'followers')
        for record in opened:
            record.project_id.sudo().privacy_visibility = 'followers'
        for record in linked:
            wanted = record._project_followers()
            missing = wanted - record.project_id.message_partner_ids
            if missing:
                record.project_id.sudo().message_subscribe(
                    partner_ids=missing.ids)
        # Команда: проекты заводились, когда доступ считали подпиской, и
        # в команде у них один инициатор. Исполнители задач — туда же.
        Project.with_context(active_test=False).search([
            ('privacy_visibility', '=', 'followers'),
        ])._coop_sync_team()
        if opened:
            _logger.info('Видимость «по приглашению» проставлена у %s проектов',
                         len(opened))

        records = self.search([
            ('state', 'in', ('running', 'done')),
            ('project_id', '=', False),
        ], limit=limit, order='id')
        made = 0
        for record in records:
            # Своя точка отката на каждую запись: обязательные поля
            # `project.project` приходят из чужих модулей, и падение на
            # одной записи не должно уносить весь добор.
            with self.env.cr.savepoint():
                record.project_id = record._create_managed_project()
                made += 1
        if made:
            _logger.info('Управляемых проектов заведено: %s из %s',
                         made, len(records))
        return made

    def action_finish(self):
        self.write({'state': 'done'})
        return True

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        return True

    def action_freeze(self):
        """Заморозить проект: приостановить, не закрывая.

        Между «идёт» и «отменён» есть промежуток, и он занимает месяцы:
        инициатор уехал, поставщик сорвался, ждут разрешения. Отменять
        такой проект нечестно — вклады остаются, участники остаются, —
        а оставлять его в сборе нечестно вдвойне: он продолжает звать
        людей, которых сейчас некому встретить.
        """
        for record in self:
            if record.state not in ('gathering', 'running'):
                raise UserError(_(
                    'Заморозить можно проект в сборе или запущенный. '
                    'Проект «%(name)s» сейчас в состоянии «%(state)s».',
                    name=record.name,
                    state=dict(STATES).get(record.state, record.state)))
            record.write({'resume_state': record.state, 'state': 'frozen'})
            record.message_post(body=_(
                'Проект заморожен. Объявления сняты с публикации; вклады '
                'и участники сохранены. При возобновлении проект вернётся '
                'в состояние «%s».') % dict(STATES)[record.resume_state])
        return True

    def action_resume(self):
        """Разморозить проект и вернуть его туда, откуда заморозили.

        Объявления обратно не поднимаются намеренно: пока проект стоял,
        часть потребностей закрылась сама, часть устарела. Возвращать их
        скопом значило бы позвать людей на работу, которой уже нет.
        """
        for record in self:
            if record.state != 'frozen':
                raise UserError(_(
                    'Возобновлять нечего: проект «%s» не заморожен.')
                    % record.name)
            back = record.resume_state or 'gathering'
            record.write({'state': back, 'resume_state': False})
            record.message_post(body=_(
                'Проект возобновлён, состояние — «%(state)s». Объявления '
                'нужно опубликовать заново: пока проект стоял, часть '
                'потребностей могла отпасть.',
                state=dict(STATES)[back]))
        return True

    def action_fail(self):
        """Признать сбор несостоявшимся.

        Отдельно от отмены, и это не косметика. Отмена — волевое действие
        человека, за неё отвечает инициатор; несостоявшийся сбор —
        обстоятельство, вины ничьей нет. От разницы зависит доверие: если
        склеить их в одно состояние, честные сборы перестанут открывать.
        """
        for record in self:
            if record.state != 'gathering':
                raise UserError(_(
                    'Признать сбор несостоявшимся можно только пока он '
                    'идёт. Проект «%s» сейчас не в сборе.') % record.name)
            record.state = 'failed'
            record.message_post(body=_(
                'Сбор не удался: к сроку собрано %(done)s%% при нужных '
                '%(need)s%%. Объявления сняты. Денежные вклады подлежат '
                'возврату, обещанное трудом и вещами — снятию.',
                done=record.readiness, need=record._required_readiness()))
        return True

    @api.model
    def close_expired_gatherings(self):
        """Закрыть сборы, у которых вышел срок.

        Раз в сутки. Без этого прохода срок — просто число на карточке:
        проект, у которого он давно вышел, продолжает стоять в каталоге и
        собирать.
        """
        today = fields.Date.context_today(self)
        expired = self.sudo().search([
            ('state', '=', 'gathering'),
            ('date_deadline', '!=', False),
            ('date_deadline', '<', today),
        ])
        launched = failed = 0
        for project in expired:
            need = project._required_readiness()
            if project.readiness >= need:
                # Запускаем тем же кодом, что и кнопка: иначе крон
                # создавал бы состояние, которого платформа сама достичь
                # не умеет.
                with self.env.cr.savepoint():
                    project.action_launch()
                    launched += 1
            else:
                with self.env.cr.savepoint():
                    project.action_fail()
                    failed += 1
        if launched or failed:
            _logger.info('Сроки сбора: запущено %s, не удалось %s',
                         launched, failed)
        return launched + failed

    # Состояния, в которых проект больше никого не ищет. Отмена — совсем,
    # заморозка — до поры, несостоявшийся сбор — по сроку; объявления
    # снимаются во всех трёх случаях, потому что снаружи разницы нет:
    # человек откликается на потребность, которой уже не существует.
    SILENT_STATES = ('cancelled', 'frozen', 'failed')

    def write(self, vals):
        # При смене вида/инициатора пересчитываем только автоматическое
        # основание. Пользовательский выбор сохраняем, пока он допустим.
        if ('partner_id' in vals or 'kind' in vals) \
                and 'contribution_basis' not in vals:
            for project in self:
                kind = vals.get('kind', project.kind)
                partner = self.env['res.partner'].browse(
                    vals.get('partner_id', project.partner_id.id))
                probe = project.new({'kind': kind, 'partner_id': partner.id})
                basis = project.contribution_basis
                old_default = project._coop_basis_for_kind(
                    project.kind, project.partner_id)
                invalid = (
                    (basis == 'donation'
                     and not probe._coop_donation_allowed())
                    or (basis == 'investment'
                        and not probe._coop_investment_allowed())
                    or (basis == 'share'
                        and (kind != 'cooperative' or not partner.is_company)))
                own = dict(vals)
                if basis == old_default or invalid:
                    own['contribution_basis'] = project._coop_basis_for_kind(
                        kind, partner)
                super(CoopProject, project).write(own)
                project._coop_after_write(vals)
            return True
        result = super().write(vals)
        self._coop_after_write(vals)
        return result

    def _coop_after_write(self, vals):
        """Снять объявления, когда проект перестал искать.

        Не в `action_cancel`, а в `write`: отменить проект можно и
        загрузчиком, и переносом, и правкой из списка — а объявление в
        каталоге живёт своей жизнью и само о проекте не узнает.
        """
        if vals.get('state') in self.SILENT_STATES:
            stopped = self.filtered(
                lambda record: record.state in record.SILENT_STATES)
            stopped._withdraw_listings()
            # Расчёт с вкладчиками — тоже здесь, а не в кнопке: сбор
            # закрывает крон, отменить проект можно из списка, и человек,
            # отдавший деньги, не должен зависеть от того, каким путём
            # проект остановили.
            stopped.filtered(
                lambda record: record.state == 'failed'
            )._settle_contributions()

    recovery_share = fields.Integer(
        string='Доля остатка на покрытие невозвратного, %', default=50,
        help='Покрыть труд целиком — денежный вкладчик оплатил чужой труд '
             'и ушёл ни с чем. Не покрывать вовсе — человек отдал месяц '
             'жизни, а деньги соседу вернулись. Половина остатка — '
             'осознанный компромисс между двумя этими провалами.')

    def _settle_contributions(self):
        """Рассчитаться с вкладчиками остановленного проекта.

        Запускается само при переходе в «Сбор не удался» и «Отменён»
        (решение владельца 294): молчаливый инициатор иначе оставляет
        людей без денег и без ответа.

        Провал сбора: проект ничего не начинал, физической передачи по
        правилу не было — деньги возвращаются целиком, обещанное трудом и
        вещами снимается.

        Отмена запущенного: часть потрачена, часть сделана. Здесь считать
        по очередям, и это отдельное действие — распределение чужих денег
        должно быть видно до нажатия, а не случиться молча.
        """
        settled = 0
        for project in self:
            live = project.contribution_ids.filtered(
                lambda c: c.state in ('offered', 'accepted'))
            if not live:
                continue
            # Непринятые просто истекают: проект на них не рассчитывал, и
            # отклонением это назвать нельзя — никто их не отклонял.
            pending = live.filtered(lambda c: c.state == 'offered')
            if pending:
                pending.sudo().write({'state': 'expired'})

            accepted = live.filtered(lambda c: c.state == 'accepted')
            if project.state == 'failed':
                money = accepted.filtered(lambda c: c.kind == 'money')
                if money:
                    money.sudo().write({
                        'state': 'returned',
                        'refund_amount': 0,
                    })
                    for record in money:
                        record.sudo().refund_amount = record.value
                rest = accepted - money
                if rest:
                    rest.sudo().write({'state': 'released'})
                settled += len(accepted)
            project.message_post(body=_(
                'Расчёт с вкладчиками: истёкших предложений %(pending)s, '
                'закрыто принятых вкладов %(accepted)s.',
                pending=len(pending), accepted=len(accepted)))
        if settled:
            _logger.info('Рассчитано вкладов остановленных проектов: %s',
                         settled)
        return settled

    def _withdraw_listings(self):
        """Снять с публикации потребности и вакансии проекта.

        Обратно они сами не возвращаются: проект, который снова открыли,
        решает заново, что ему нужно. Возвращать всё скопом значило бы
        воскресить и то, что уже не актуально.
        """
        withdrawn = 0
        for record in self:
            # Счётчик на запись, а не общий: при отмене пачкой проектов
            # общий счётчик писал в ленту каждого проекта итог всей пачки.
            here = 0
            needs = record.need_ids.filtered(
                lambda need: need.state == 'published')
            if needs:
                needs.sudo().write({'state': 'closed'})
                here += len(needs)
            if 'coop.vacancy' in self.env:
                vacancies = self.env['coop.vacancy'].sudo().search([
                    ('coop_project_id', '=', record.id),
                    ('state', '=', 'published'),
                ])
                if vacancies:
                    vacancies.write({'state': 'closed'})
                    here += len(vacancies)
            if here:
                record.message_post(body=_(
                    'Объявления сняты с публикации, снято всего '
                    '%(count)s.', count=here))
            withdrawn += here
        if withdrawn:
            _logger.info('Снято объявлений остановленных проектов: %s',
                         withdrawn)
        return withdrawn

    @api.depends('project_id')
    def _compute_update_count(self):
        # Считаем одним запросом на всю выборку: у каталога карточек
        # двести, и по запросу на каждую он встанет.
        by_projects = {}
        projects = self.mapped('project_id')
        if projects:
            groups = self.env['project.update'].sudo()._read_group(
                [('project_id', 'in', projects.ids)], ['project_id'],
                ['__count'])
            by_projects = {project.id: how_many for project, how_many in groups}
        for record in self:
            record.update_count = by_projects.get(record.project_id.id, 0)

    def action_open_updates(self):
        """Отчёты о ходе проекта — штатные, Odoo.

        Своей ленты новостей у нас нет намеренно: отчёт о ходе это
        документ, а не сообщение, и он уже есть в движке вместе с
        рассылкой подписчикам и показом в канбане управления.
        """
        self.ensure_one()
        if not self.project_id:
            raise UserError(
                'Проект ещё не запущен: вести пока нечего. Отчёт о ходе '
                'пишется тогда, когда работы начались.')
        action = self.env['ir.actions.actions']._for_xml_id(
            'project.project_update_all_action')
        # Заголовок свой: у штатного действия он «Dashboard», и на
        # русской платформе это выглядит как чужая страница.
        action['name'] = 'Ход проекта: %s' % self.name
        action['domain'] = [('project_id', '=', self.project_id.id)]
        action['context'] = {
            'default_project_id': self.project_id.id,
            'active_id': self.project_id.id,
        }
        return action

    def action_open_project(self):
        self.ensure_one()
        if not self.project_id:
            raise UserError(_(
                'Проект ещё не запущен — в модуле управления его нет.'))
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'project.project',
            'res_id': self.project_id.id,
            'view_mode': 'form',
        }


class CoopProjectContribution(models.Model):
    """Вклад в проект — не обязательно деньгами.

    Здесь и живёт краудресурсинг. Смена экскаваторщика, месяц аренды
    склада, пятьдесят тысяч рублей и переданный чертёж — всё это вклады, и
    свести их можно только через денежную оценку. Она и записывается.

    Оценка ставится соглашением сторон и потому требует принятия
    инициатором: вклад, оценённый в одностороннем порядке, размывал бы
    доли всех остальных.
    """
    _name = 'coop.project.contribution'
    _description = 'Вклад в проект'
    _inherit = ['mail.thread']
    _order = 'value desc, id desc'

    project_id = fields.Many2one(
        'coop.project', string='Проект', required=True, index=True,
        ondelete='cascade')
    partner_id = fields.Many2one(
        'res.partner', string='Вкладчик', required=True, index=True,
        default=lambda self: self.env.user._coop_acting_partner(), tracking=True)
    contribution_basis = fields.Selection(
        CONTRIBUTION_BASIS, string='Основание денежного вклада',
        tracking=True,
        help='Условия именно этого денежного вклада. По умолчанию взято '
             'основание проекта; участник может выбрать другое.')

    kind = fields.Selection([
        ('money', 'Деньги'),
        ('labour', 'Труд'),
        ('resource', 'Ресурс или техника'),
        ('material', 'Материалы'),
        ('space', 'Помещение'),
        ('knowledge', 'Знания и документация'),
    ], string='Чем', required=True, default='money', index=True, tracking=True)

    name = fields.Char(
        string='Что именно', required=True,
        help='Смена экскаваторщика, месяц аренды склада, комплект досок.')
    ownership_kind = fields.Selection([
        ('property', 'В собственность'),
        ('use', 'В пользование'),
    ], string='Передаётся', default='property', required=True,
        help='Насовсем или на время. Приходит из строки потребности: '
             'арендованное возвращают, подаренное — нет.')
    resource_id = fields.Many2one(
        'coop.resource', string='Из моих ресурсов', index=True,
        ondelete='set null',
        help='Объявление каталога, которым закрывают потребность. Словами '
             'описанный вклад никуда не ведёт: по этой связи видно, что '
             'именно человек отдаёт проекту.')
    value = fields.Monetary(
        string='Оценка, ₽', currency_field='currency_id', required=True,
        tracking=True,
        help='Денежная оценка вклада по соглашению сторон. Только через '
             'неё труд и деньги сводятся в одну величину.')
    currency_id = fields.Many2one(
        related='project_id.currency_id', string='Валюта', store=True)

    state = fields.Selection(CONTRIBUTION_STATES,
        string='Состояние', default='offered', required=True, index=True,
        tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Для денег берём основание проекта по умолчанию, но храним отдельно."""
        projects = self.env['coop.project'].browse(
            [vals.get('project_id') for vals in vals_list if vals.get('project_id')])
        by_id = {project.id: project for project in projects}
        for vals in vals_list:
            if vals.get('kind', 'money') == 'money':
                if not vals.get('contribution_basis'):
                    project = by_id.get(vals.get('project_id'))
                    vals['contribution_basis'] = (
                        project.contribution_basis if project else 'donation')
            else:
                vals['contribution_basis'] = False
        return super().create(vals_list)

    def write(self, vals):
        if 'contribution_basis' in vals and any(
                record.contribution_basis != vals['contribution_basis']
                for record in self):
            raise UserError(_(
                'Основание выбирает участник при предложении вклада. '
                'Изменить уже отправленное предложение нельзя.'))
        return super().write(vals)

    @api.constrains('contribution_basis', 'kind', 'partner_id', 'project_id')
    def _check_contribution_basis(self):
        """Проверить правовые условия выбранного денежного вклада."""
        for record in self:
            if record.kind != 'money':
                continue
            project = record.project_id
            basis = record.contribution_basis
            if not basis:
                raise ValidationError(_('Выберите основание денежного вклада.'))
            if basis == 'donation' and not project._coop_donation_allowed():
                raise ValidationError(_(
                    'Этот проект не может принять пожертвование. Выберите '
                    'поддержку с вознаграждением или другое допустимое основание.'))
            if basis == 'investment':
                if not project._coop_investment_allowed():
                    raise ValidationError(_(
                        'Инвестирование доступно для коммерческого проекта или '
                        'ДАО, которое ведёт организация.'))
                if not record.partner_id.is_company:
                    raise ValidationError(_(
                        'Инвестиционное предложение подаёт организация.'))
                project._check_investment_allowed(basis=basis)
            if basis == 'share' and project.kind != 'cooperative':
                raise ValidationError(_(
                    'Паевой взнос можно предложить только кооперативному проекту.'))

    # ── Возврат ──────────────────────────────────────────────────────────
    #
    # Решение владельца 294. Два принципа, из которых выводится всё
    # остальное: возвращается то, что ещё не потрачено; и участник не
    # может оказаться должен проекту — максимум, чем он рискует, это его
    # вклад. За этой границей кооперация превращается в кабалу.
    delivered_on = fields.Date(
        string='Передано по акту', readonly=True, copy=False,
        help='Пока проект не запущен, передавать нечего: при провале '
             'сбора по определению ничего не передано, и «вернуть смену '
             'экскаваторщика» не возникает как задача.')
    withdraw_until = fields.Date(
        string='Отозвать можно до', compute='_compute_withdraw_until',
        store=True,
        help='Семь дней с принятия, но не позже закрытия сбора и не '
             'после передачи по акту. Окно открывается заново, если '
             'проект существенно изменился.')
    can_withdraw = fields.Boolean(
        string='Можно отозвать', compute='_compute_can_withdraw')
    refund_amount = fields.Monetary(
        string='Возвращено', currency_field='currency_id', readonly=True,
        copy=False)
    unrecovered_amount = fields.Monetary(
        string='Не возмещено', currency_field='currency_id', readonly=True,
        copy=False,
        help='Невозмещённая часть невозвратного вклада. Это не долг '
             'проекта, а признанная потеря участника: она видна в его '
             'профиле и идёт в минус доверию инициатора.')
    return_mode = fields.Selection([
        ('money_back', 'Вернуть деньгами'),
        ('in_kind', 'Вернуть вещь'),
        ('compensation', 'Возместить оценку деньгами'),
        ('irrevocable', 'Безвозвратный'),
    ], string='Как возвращается', compute='_compute_return_mode',
        store=True, readonly=False,
        help='Выводится из вида вклада и основания сбора, но правится: '
             'труд физически не вернуть, а пай возвращается не деньгами '
             'по требованию, а через выход из кооператива.')

    # Форма трудового вклада. Решение владельца 294: требовать выбор там,
    # где этого требует закон страны; где не требует — поле есть, но
    # необязательное, со своим вариантом и отправкой на модерацию.
    # Механика «своего варианта» — открытый вопрос, пока перечень закрыт.
    labour_form = fields.Selection([
        ('member', 'Трудовое участие члена кооператива'),
        ('contract', 'Договор подряда или услуг'),
        ('selfemployed', 'Самозанятый'),
        ('employment', 'Трудовой договор'),
    ], string='Как оформлен труд',
        help='Неустранимые сомнения толкуются в пользу трудовых '
             'отношений. Без выбора инициатор рискует штрафом и '
             'доначислением взносов.')
    # Сопроводительный текст заявки (образец OffersReviewPage, № 449):
    # до 15.11.2026 «пара слов инициатору» уходила только в извещение, и
    # при разборе заявок её было не найти.
    note = fields.Text(string='Пара слов инициатору')

    share_percent = fields.Float(
        string='Пай, %', compute='_compute_share_percent', store=True,
        digits=(5, 2),
        help='Вклад, делённый на сумму принятых вкладов проекта. Меняется, '
             'когда в проект вносят что-то ещё, — так и должно быть.')
    # То же число под другой подписью — для коммерческих проектов и ДАО.
    # Владелец 15 сентября 2026: «пай только в кооперативных проектах,
    # доля в коммерческих, а в некоммерческих вообще нет долей и паёв».
    # Слово не украшение: пай — имущественное участие в кооперативе с
    # возвратом по уставу, доля — часть в капитале общества.
    share_ratio = fields.Float(
        string='Доля, %', related='share_percent', readonly=True,
        digits=(5, 2))

    # На какую потребность откликнулись. Пусто у вкладов, предложенных
    # проекту вообще, а не в ответ на объявленную нужду: так вносили до
    # появления потребностей, и так же вносят деньги «просто в проект».
    need_id = fields.Many2one(
        'coop.resource', string='Потребность', index=True,
        domain="[('project_id', '=', project_id), ('listing_type', '=', 'request')]",
        help='Объявление спроса, на которое это предложение.')

    offered_on = fields.Date(
        string='Предложен', default=fields.Date.context_today)
    accepted_on = fields.Date(string='Принят')

    # Для страницы разбора заявок (№ 395, образец OffersReviewPage):
    # оценку заявки сравнивают со стоимостью потребности, а человека
    # смотрят по доверию. Ничего не хранится — всё читается из соседних
    # записей, и правка потребности или отзыва сразу меняет карточку.
    need_price = fields.Float(
        string='Стоимость потребности', compute='_compute_offer_review',
        digits=(16, 2))
    value_diff = fields.Float(
        string='Разница со стоимостью, %', compute='_compute_offer_review',
        digits=(7, 1))
    value_diff_label = fields.Char(
        string='К стоимости', compute='_compute_offer_review')
    partner_trust = fields.Integer(
        string='Доверие, %', related='partner_id.coop_trust')
    partner_deals_done = fields.Integer(
        string='Сделок', related='partner_id.coop_deals_done')

    @api.depends('value', 'need_id.price')
    def _compute_offer_review(self):
        for record in self:
            price = record.need_id.price if record.need_id else 0.0
            record.need_price = price
            if price:
                diff = (record.value - price) / price * 100.0
                record.value_diff = diff
                sign = '+' if diff > 0 else ('−' if diff < 0 else '')
                record.value_diff_label = _('%(sign)s%(num)d %% к стоимости',
                                            sign=sign, num=round(abs(diff)))
            else:
                record.value_diff = 0.0
                record.value_diff_label = _('стоимость потребности не задана')

    @api.depends('value', 'state', 'project_id.contribution_total')
    def _compute_share_percent(self):
        for record in self:
            total = record.project_id.contribution_total
            if record.state == 'accepted' and total:
                record.share_percent = round(record.value / total * 100, 2)
            else:
                record.share_percent = 0

    # ── Только члены (решение 676) ───────────────────────────────────────
    #
    # Владелец 13.11.2026: «как можно внести в кооператив ресурс, если ты
    # не пайщик, и какой в этом смысл?» — нечлену вклад в кооперативный
    # проект организации закрыт любым видом. Ему два пути: вступить или
    # предложить сделку. Пай — только у членов.
    #
    # Проверка — там, где человек действует: в окне вклада и при принятии.
    # Перенос и загрузчики заводят вклады мимо них, и демо приводится к
    # правилу отдельно (`coop.project._coop_admit_contributors`).

    def _check_members_only(self):
        for record in self:
            project = record.project_id
            if not project._coop_members_only():
                continue
            if not project._coop_is_member(record.partner_id):
                raise UserError(_(
                    '%(who)s не состоит в «%(org)s». Вклад в кооперативный '
                    'проект вносит только член кооператива: вступите в него '
                    'или предложите инициатору сделку.',
                    who=record.partner_id.display_name,
                    org=project.partner_id.display_name))

    @api.constrains('state', 'kind', 'partner_id', 'project_id',
                    'contribution_basis')
    def _check_member_for_share_basis(self):
        """Паевой взнос вносит только пайщик.

        Условие из заключения юриста, и оно жёсткое: как только в сборе
        паевых взносов участвует человек, который не член кооператива, —
        это уже не пай, а привлечение средств от постороннего, со всем
        259-ФЗ следом. Решение владельца 294: проверять членство.

        Проверяется только денежный вклад: труд и техника в предмет
        закона об инвестиционных платформах не попадают, а вносить их
        может кто угодно.
        """
        Membership = self.env['coop.membership'].sudo()
        for record in self:
            project = record.project_id
            if (record.state != 'accepted' or record.kind != 'money'
                    or record.contribution_basis != 'share'):
                continue
            org = project.partner_id
            if not org.is_company:
                # Инициатор-человек кооперативом не бывает, и паевого
                # фонда у него нет. Основание выбрано ошибочно.
                raise ValidationError(_(
                    'Проект «%s» собирает паевые взносы, но его инициатор '
                    'не организация. Пай вносят в паевой фонд '
                    'кооператива — выберите другое основание сбора.')
                    % project.name)
            member = Membership.search([
                ('partner_id', '=', record.partner_id.id),
                ('organization_id', '=', org.id),
                ('state', '=', 'active'),
            ], limit=1)
            if not member:
                raise ValidationError(_(
                    '%(who)s не состоит в «%(org)s», а проект собирает '
                    'паевые взносы. Пай вносит пайщик: вступите в '
                    'кооператив или внесите вклад иначе — трудом, '
                    'техникой, материалами.',
                    who=record.partner_id.display_name, org=org.name))

    def action_accept(self):
        """Принять вклад, а если он на потребность — утвердить предложение.

        Принимает инициатор проекта: оценка — это соглашение, и вклад,
        принятый вкладчиком самостоятельно, размывал бы доли остальных.
        У потребности может быть свой ответственный — тогда утверждает и
        он (решение владельца от 2026-09-14): на проекте в три десятка
        потребностей инициатор становится узким местом.

        Потребность закрывается одним предложением, остальные отклоняются
        сразу: держать откликнувшихся в ожидании после того, как выбор
        сделан, — неуважение к их времени.
        """
        self._check_members_only()
        for record in self:
            record._check_can_decide()
            record.write({
                'state': 'accepted',
                'accepted_on': fields.Date.context_today(record),
            })
            record._close_need()
            # Вклад приняли после запуска — вкладчик входит в команду
            # сразу. До запуска команды нет: её заводит запуск.
            if record.project_id.project_id:
                record.project_id.project_id._coop_add_team(
                    record.project_id._project_team_users())
            # Вкладчику: он предложил и ждёт ответа. Без извещения
            # узнать о принятии можно было только вернувшись на
            # страницу проекта по своей воле.
            record.env['coop.notification']._notify(
                record.partner_id,
                _('Ваш вклад в проект «%(project)s» принят: '
                  '%(what)s, оценка %(how_many)s ₽.',
                  project=record.project_id.name, what=record.name,
                  how_many=_money(record.value)),
                record=record.project_id, kind='project')
        return True

    def _close_need(self):
        """Закрыть потребность и отклонить остальные предложения по ней."""
        self.ensure_one()
        need = self.need_id
        if not need:
            return
        # Дальше — последствия уже принятого решения, а не новое
        # решение: право утверждать проверено выше по существу. Права на
        # сами записи у утвердившего может не быть — у представителя
        # организации полномочие на сделки есть, а на публикации нет, и
        # закрыть объявление он без этого не может.
        others = need.need_offer_ids.filtered(
            lambda offer: offer.id != self.id and offer.state == 'offered')
        if others:
            others.sudo().write({'state': 'declined'})
        # Владелец 11.11.2026: смета — примерная; утвердили отклик — в
        # строке встаёт сумма сделки, «Нужно» пересчитывается, и паи
        # устаканиваются по мере закрытия строк (решение 652).
        values = {'need_accepted_id': self.id, 'state': 'closed'}
        if self.value:
            values['price'] = self.value
        need.sudo().write(values)
        need.sudo().message_post(body=_(
            'Потребность закрыта: утверждено предложение «%(what)s» от '
            '%(who)s. Прочих предложений отклонено: %(count)s.',
            what=self.name, who=self.partner_id.name,
            count=len(others)))

    def _check_can_decide(self):
        """Вправе ли текущий пользователь принять или отклонить вклад.

        Заявку на потребность после запуска решает только менеджер проекта
        в управлении (владелец 15.11.2026); до запуска и вклад без
        потребности — инициатор, ответственный за потребность или тот, кому
        организация поручила сделки."""
        self.ensure_one()
        if self.env.su:
            return
        deciders = self.project_id.partner_id
        if self.need_id:
            deciders = self.need_id._need_deciders()
        user = self.env.user
        if user.partner_id in deciders or any(
                user.coop_has_power('deal', partner) for partner in deciders):
            return
        if self.need_id and self.project_id.project_id.user_id:
            raise UserError(_(
                'Решать по заявкам на потребности проекта «%(project)s» '
                'может только инициатор — менеджер проекта, %(manager)s.',
                project=self.project_id.name,
                manager=self.project_id.project_id.user_id.name))
        raise UserError(_(
            'Утверждать предложения по проекту «%s» может его '
            'инициатор, ответственный за потребность или тот, кому '
            'организация поручила сделки.') % self.project_id.name)

    def action_decline(self):
        # Отклонить заявку на потребность — такое же решение, как принять:
        # решает тот же человек (раньше проверки не было вовсе).
        for record in self.filtered('need_id'):
            record._check_can_decide()
        self.write({'state': 'declined'})
        for record in self:
            # Отказ извещают так же, как принятие: не зная о нём,
            # человек считает свой вклад в деле и не предлагает его
            # другому проекту.
            record.env['coop.notification']._notify(
                record.partner_id,
                _('Вклад в проект «%(project)s» отклонён: %(what)s.',
                  project=record.project_id.name, what=record.name),
                record=record.project_id, kind='project')
        return True

    # ── Вычисления возврата ──────────────────────────────────────────────

    @api.depends('kind', 'contribution_basis')
    def _compute_return_mode(self):
        for record in self:
            if record.kind == 'labour':
                # Смену экскаваторщика не вернуть. Закон этого и не
                # требует — он требует другого: вернуть деньгами по
                # согласованной оценке, если работа уже сделана.
                record.return_mode = 'compensation'
            elif record.kind == 'money':
                basis = record.contribution_basis
                # Пай по требованию не возвращают: только при выходе из
                # кооператива и в сроки устава. Исключение — несостоявшийся
                # сбор: основание отпало, проекта не будет (решение 294).
                record.return_mode = ('money_back' if basis != 'share'
                                      else 'money_back')
            elif record.kind in ('material', 'knowledge', 'intangible'):
                record.return_mode = 'compensation'
            else:
                record.return_mode = 'in_kind'

    # Два вычисления, а не одно на оба поля. Одно хранимое, другое нет, и
    # Odoo на общий метод ругается: обращение к нехранимому пересчитывает
    # и перезаписывает хранимое. Предупреждение в журнале при каждой
    # загрузке реестра — верный способ перестать его замечать.
    @api.depends('state', 'accepted_on', 'delivered_on',
                 'project_id.date_deadline')
    def _compute_withdraw_until(self):
        for record in self:
            record.withdraw_until = False
            if record.state != 'accepted' or not record.accepted_on:
                continue
            if record.delivered_on:
                # Переданное назад не отзывают.
                continue
            until = record.accepted_on + timedelta(days=WITHDRAW_DAYS)
            deadline = record.project_id.date_deadline
            if deadline and deadline < until:
                until = deadline
            record.withdraw_until = until

    @api.depends('state', 'withdraw_until', 'delivered_on',
                 'project_id.state')
    def _compute_can_withdraw(self):
        today = fields.Date.context_today(self)
        for record in self:
            gathering = record.project_id.state == 'gathering'
            if record.state == 'offered':
                # Непринятый вклад отзывается свободно: проект на него
                # ещё не рассчитывал. Запущенный тоже принимает отклики
                # на открытые потребности — и их тоже можно отозвать.
                record.can_withdraw = record.project_id.state in (
                    'gathering', 'running')
            elif record.state == 'accepted' and record.withdraw_until:
                record.can_withdraw = (gathering
                                       and not record.delivered_on
                                       and today <= record.withdraw_until)
            else:
                record.can_withdraw = False

    # ── Действия возврата ────────────────────────────────────────────────

    def action_withdraw(self):
        """Отозвать свой вклад.

        Непринятый — свободно: проект на него ещё не рассчитывал.
        Принятый — в период отзыва; дальше только с согласия инициатора,
        потому что готовность проекта уже посчитана с этим вкладом, и
        другие вкладывались, глядя на неё.
        """
        for record in self:
            if self.env.user.partner_id != record.partner_id:
                raise UserError(_(
                    'Отозвать вклад может только тот, кто его внёс.'))
            if not record.can_withdraw:
                raise UserError(_(
                    'Вклад «%(name)s» отозвать уже нельзя: срок отзыва '
                    'вышел %(until)s либо вклад передан по акту. '
                    'Договаривайтесь с инициатором проекта.',
                    name=record.name, until=record.withdraw_until or '—'))
            record.write({'state': 'withdrawn'})
            record.project_id.sudo().message_post(body=_(
                'Вклад «%(what)s» отозван вкладчиком %(who)s.',
                what=record.name, who=record.partner_id.display_name))
        return True

    def action_mark_delivered(self):
        """Отметить передачу по акту.

        До запуска проекта передавать нечего — и это не формальность.
        Пока передачи нет, при провале сбора нечего возвращать натурой, и
        весь расчёт сводится к деньгам.
        """
        for record in self:
            if record.project_id.state != 'running':
                raise UserError(_(
                    'Передавать вклад можно только в запущенном проекте. '
                    'Проект «%s» ещё не запущен: пока сбор не закрыт, '
                    'передача не нужна и лишь мешает вернуть вклад, если '
                    'сбор не удастся.') % record.project_id.name)
            if record.state != 'accepted':
                raise UserError(_(
                    'Передавать можно принятый вклад.'))
            record.delivered_on = fields.Date.context_today(record)
        return True

    def action_consume(self):
        """Отметить вклад израсходованным — точка невозврата."""
        for record in self:
            if record.state != 'accepted':
                raise UserError(_('Израсходовать можно принятый вклад.'))
            record.state = 'consumed'
        return True

    def action_release(self):
        """Снять обязательство по неденежному вкладу.

        Возвращать нечего: смена экскаваторщика не передавалась, а была
        обещана. Снимается именно обещание.
        """
        for record in self:
            if record.kind == 'money':
                raise UserError(_(
                    'Денежный вклад так не закрывают: его возвращают.'))
            record.state = 'released'
        return True

    def action_return(self, amount=None):
        """Вернуть денежный вклад."""
        for record in self:
            if record.kind != 'money':
                raise UserError(_(
                    'Вернуть деньгами можно денежный вклад. Для '
                    'остальных — «Возместить» или «Снять обязательство».'))
            record.write({
                'state': 'returned',
                'refund_amount': record.value if amount is None else amount,
            })
        return True

    def action_compensate(self, amount=None):
        """Возместить деньгами то, что нельзя вернуть в натуре."""
        for record in self:
            paid = record.value if amount is None else amount
            record.write({
                'state': 'compensated',
                'refund_amount': paid,
                'unrecovered_amount': max(record.value - paid, 0),
            })
        return True

    def action_waive(self):
        """Оставить вклад проекту.

        Отдельным действием вкладчика, а не умолчанием: молчание
        согласием не считается.
        """
        for record in self:
            if self.env.user.partner_id != record.partner_id:
                raise UserError(_(
                    'Оставить вклад проекту может только тот, кто его '
                    'внёс. Решить это за него нельзя.'))
            record.state = 'waived'
        return True
