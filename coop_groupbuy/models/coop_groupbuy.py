# -*- coding: utf-8 -*-
"""Совместные закупки: оптовая цена в складчину.

Механика описана в макете тремя плитками, и они же задают устройство:
организатор находит поставщика и минимальный объём, цена падает по
уровням по мере набора, к дате «стопа» сбор закрывается, товар приходит
одной партией и раздаётся через точку самовывоза.

**Ролей пять, и живут они на одном экране.** Заказчик, организатор,
поставщик, оператор пункта выдачи, администратор витрины (решение 260).
Отдельных «столов» под каждую роль нет и переключателя «я заказчик / я
поставщик» тоже: человек видит свою роль, а не выбирает её из списка.
Чужие участки показаны **состоянием, а не кнопками** — заказчик читает
«поставщик отгрузил 3 сентября», а не жмёт «подтвердить отгрузку»
(решение 77).

Пятая роль — организатор — наше расхождение со столом заказов
Coopenomics, и расхождение осознанное: там закупку открывает
администрация, у нас — любой пайщик. Инициатива идёт снизу.

Два решения, которые стоит держать в голове при чтении кода.

**Цена пересчитывается для всех сразу, а не для тех, кто заказал
позже.** Иначе набравшийся объём премировал бы опоздавших: первые
заказали дорого, последние сбили цену и получили её только себе. В
складчине так нельзя — она перестаёт быть складчиной.

**Оргсбор входит в цену, но показывается разбивкой.** Участник видит
одно число и сравнивает его с магазином, а не считает в уме, сколько
выйдет с надбавкой, — и тут же видит, из чего это число сложилось: цена
поставщика, оргсбор, итого.

Владелец требовал этого трижды: решениями 70 и 76 от 8 сентября и ещё
раз 22 сентября, разбирая расхождения. Прежде здесь была записана
обратная формулировка — «оргсбор входит в цену, а не добавляется
сверху», — и следующий читатель кода делал по ней, а не по решению.
Одно число вместо трёх выглядит как сокрытие: покупатель не понимает,
сколько он платит кооперативу, и подозревает худшее.
"""
import base64
import logging
import secrets

from odoo import _, api, fields, models
from odoo.exceptions import UserError


def _rub(value):
    """Сумма в тексте: «50 000», копейки — только если есть (№ 336).

    В извещение и ленту сумма уходит строкой, и «50000.0 ₽» читается как
    ошибка ввода.
    """
    value = round(value or 0, 2)
    if value == int(value):
        return '{:,.0f}'.format(value).replace(',', ' ')
    return '{:,.2f}'.format(value).replace(',', ' ').replace('.', ',')

_logger = logging.getLogger(__name__)

# Комиссия платформы — 5 % оргсбора: решение 532 (было 10 %), уточнено
# владельцем 13.11.2026 (решение 674: «загрубил 10% давай сделаем 5%»).
PLATFORM_SHARE = 0.05


class CoopGroupBuy(models.Model):
    _name = 'coop.groupbuy'
    _description = 'Совместная закупка'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'coop.page.mixin', 'coop.media.mixin']
    _order = 'stop_date, id desc'

    name = fields.Char(string='Что закупаем', required=True, tracking=True)
    active = fields.Boolean(default=True)

    organizer_id = fields.Many2one(
        'res.partner', string='Организатор', required=True, index=True,
        default=lambda self: self.env.user._coop_publishing_partner(),
        tracking=True,
        help='Находит поставщика, ведёт сбор заказов, принимает партию и '
             'раздаёт её участникам.')
    # Поставщик двумя полями, а не одним. Участник платформы — связью:
    # тогда у него своя роль, свои кнопки и своя карточка. Не участник —
    # просто названием: закупают у кого придётся, и требовать от каждого
    # поставщика регистрации значило бы запретить половину закупок.
    supplier_id = fields.Many2one(
        'res.partner', string='Поставщик на платформе', index=True,
        tracking=True,
        help='Если поставщик — участник платформы, он отмечает отгрузку '
             'сам и видит закупку у себя.')
    supplier_name = fields.Char(
        string='Поставщик', help='У кого закупаем. Может не быть участником '
                                 'платформы — это обычное дело.')

    pickup_operator_id = fields.Many2one(
        'res.partner', string='Оператор пункта выдачи', index=True,
        tracking=True,
        help='Принимает партию и выдаёт заказы. Если не указан, принимает '
             'и выдаёт сам организатор.')
    showcase_admin_id = fields.Many2one(
        'res.partner', string='Администратор витрины', index=True,
        help='Решает, попадёт ли закупка в общий каталог.')

    # Сообщество, которому закупка интересна. Решение 7 от 2 сентября:
    # экономические события сообщества идут в его ленту отдельным видом
    # записи. Без этой связи «набрано 7 из 12» не видел никто, кроме
    # тех, кто уже открыл карточку закупки, — то есть тех, кому об этом
    # сообщать поздно.
    community_id = fields.Many2one(
        'coop.community', string='Сообщество', index=True,
        help='Ход закупки попадает в ленту этого сообщества.')
    city = fields.Char(string='Город', index=True)

    # Снимок. Заводится тем же образом, что у объявлений о ресурсах:
    # большой хранится, малый считается от него и тоже хранится —
    # каталог показывает малый, и пересчитывать его на каждую карточку
    # значило бы гонять мегабайты на каждый экран.
    image_1920 = fields.Image(
        string='Изображение', max_width=1920, max_height=1920)
    image_512 = fields.Image(
        string='Изображение (малое)', related='image_1920',
        max_width=512, max_height=512, store=True)

    pickup_point = fields.Char(
        string='Точка самовывоза',
        help='Куда приезжать за своим после довоза.')

    # Рубрика складчины. Своя, а не общий справочник ресурсов: вскладчину
    # берут не то же, что продают поштучно, — корма, топливо, тару, — и в
    # разделах каталога ресурсов этих строк просто нет. Город рубрикой не
    # годится: по нему каталог рассыпается на четыре десятка полок по три
    # записи, а полка из трёх карточек выглядит ошибкой.
    category = fields.Selection([
        ('feed', 'Корма'),
        ('grocery', 'Продовольствие и бакалея'),
        ('fuel', 'Топливо'),
        ('seed', 'Семена и удобрения'),
        ('build', 'Стройматериалы'),
        ('pack', 'Тара и упаковка'),
        ('other', 'Прочее'),
    ], string='Раздел', default='other', required=True, index=True)

    unit_label = fields.Char(string='Единица', default='шт.', required=True)
    min_volume = fields.Float(
        string='Минимальный выкуп', digits=(16, 3), required=True,
        help='Меньше этого объёма поставщик партию не отгрузит.')
    base_price = fields.Float(
        string='Цена при минимальном объёме', digits=(16, 2), required=True,
        help='Итоговая цена за единицу: оргсбор уже внутри. Из чего она '
             'сложилась, участник видит разбивкой.')
    # Решение 532: от 1 до 200 %, вводом или ползунком. Процент — наценка
    # к цене поставщика (кооперативная наценка и оргсбор — одно и то же,
    # решение 76), а не доля итоговой цены: при доле 200 % поставщику
    # досталась бы отрицательная цена.
    org_fee_percent = fields.Float(
        string='Оргсбор, %', default=7.0, digits=(5, 2),
        help='Наценка организатора к цене поставщика, от 1 до 200 %. '
             '5 % оргсбора — комиссия платформы.')

    stop_date = fields.Date(
        string='Стоп', required=True, index=True, tracking=True,
        help='До этого дня можно заказывать; после — сбор закрыт.')
    delivery_date = fields.Date(string='Ожидаемый довоз')

    # Отметки участков. Дата, а не галочка: «поставщик отгрузил» без
    # числа не отвечает на вопрос, который задаёт ждущий заказчик.
    shipped_on = fields.Date(
        string='Отгружено', readonly=True, copy=False, tracking=True)
    received_on = fields.Date(
        string='Партия принята', readonly=True, copy=False, tracking=True)

    showcase_state = fields.Selection([
        ('draft', 'Не на витрине'),
        ('published', 'На витрине'),
        ('rejected', 'Отклонена'),
    ], string='Витрина', default='draft', required=True, index=True,
        tracking=True,
        help='Попадает ли закупка в общий каталог. Решает администратор '
             'витрины.')
    showcase_note = fields.Char(
        string='Почему отклонена', copy=False,
        help='Отказ без причины участник читает как произвол.')

    description = fields.Html(string='Условия')

    _org_fee_range = models.Constraint(
        'check(org_fee_percent >= 1 and org_fee_percent <= 200)',
        'Оргсбор — от 1 до 200 %.',
    )

    tier_ids = fields.One2many(
        'coop.groupbuy.tier', 'groupbuy_id', string='Уровни цены')
    order_ids = fields.One2many(
        'coop.groupbuy.order', 'groupbuy_id', string='Заказы')

    state = fields.Selection([
        ('collecting', 'Идёт сбор'),
        ('stopped', 'Сбор закрыт'),
        ('delivering', 'Ждём довоз'),
        ('handout', 'Раздача'),
        ('done', 'Завершена'),
        ('cancelled', 'Не состоялась'),
    ], string='Состояние', default='collecting', required=True, index=True,
        tracking=True)

    total_quantity = fields.Float(
        string='Набрано', compute='_compute_totals', store=True, digits=(16, 3))
    total_amount = fields.Float(
        string='Сумма заказов', compute='_compute_totals', store=True,
        digits=(16, 2))
    participant_count = fields.Integer(
        string='Участников', compute='_compute_totals', store=True)
    current_price = fields.Float(
        string='Цена сейчас', compute='_compute_current_price', store=True,
        digits=(16, 2))
    progress = fields.Float(
        string='Набрано, %', compute='_compute_current_price', store=True,
        digits=(5, 1))

    # Разбивка цены. Хранимая, а не считаемая на лету: по ней ищут и
    # сортируют, и она попадает в печатные формы, где пересчитывать
    # поздно.
    supplier_price = fields.Float(
        string='Цена поставщика', compute='_compute_price_breakdown',
        store=True, digits=(16, 2),
        help='Сколько из цены уходит поставщику — без оргсбора.')
    org_fee_amount = fields.Float(
        string='Оргсбор, ₽', compute='_compute_price_breakdown',
        store=True, digits=(16, 2),
        help='Сколько с единицы получает организатор вместе с комиссией '
             'платформы.')
    platform_fee_amount = fields.Float(
        string='Комиссия платформы, ₽', compute='_compute_price_breakdown',
        store=True, digits=(16, 2),
        help='5 % оргсбора с единицы (решения 532, 674).')

    my_quantity = fields.Float(
        string='Мой заказ', compute='_compute_my_order', digits=(16, 3))
    my_pickup_code = fields.Char(
        string='Мой код выдачи', compute='_compute_my_order',
        help='Назовите его на пункте выдачи.')
    my_pickup_qr = fields.Binary(
        string='Код картинкой', compute='_compute_my_pickup_qr',
        help='Тот же код выдачи — чтобы не диктовать вслух.')

    # Две роли в складчине — не одно и то же, и человеку они видны
    # по-разному. Организатор следит за набором объёма, договором с
    # поставщиком и раздачей; участник — за своим заказом и своей
    # долей в цене. Решение владельца 15 сентября 2026: «в мои закупки
    # добавь вкладку Организую».
    is_organizer = fields.Boolean(
        string='Я организую', compute='_compute_my_roles',
        search='_search_is_organizer')
    is_participant = fields.Boolean(
        string='Я участвую', compute='_compute_my_roles',
        search='_search_is_participant')
    is_supplier = fields.Boolean(
        string='Я поставщик', compute='_compute_my_roles')
    is_pickup_operator = fields.Boolean(
        string='Я выдаю', compute='_compute_my_roles')
    is_showcase_admin = fields.Boolean(
        string='Я веду витрину', compute='_compute_my_roles')

    _min_volume_positive = models.Constraint(
        'check(min_volume > 0)',
        'Минимальный выкуп должен быть больше нуля.',
    )
    _base_price_positive = models.Constraint(
        'check(base_price > 0)',
        'Цена должна быть больше нуля.',
    )

    @api.depends('order_ids.quantity', 'order_ids.amount', 'order_ids.state')
    def _compute_totals(self):
        for record in self:
            live = record.order_ids.filtered(lambda o: o.state != 'cancelled')
            record.total_quantity = sum(live.mapped('quantity'))
            record.total_amount = sum(live.mapped('amount'))
            record.participant_count = len(live.mapped('partner_id'))

    @api.depends('total_quantity', 'base_price', 'min_volume',
                 'tier_ids.from_quantity', 'tier_ids.price')
    def _compute_current_price(self):
        """Цена по набранному объёму — одна на всех.

        Берётся самый выгодный уровень, порог которого уже пройден. Если
        уровней нет или ни один не пройден, действует цена минимального
        выкупа.
        """
        for record in self:
            price = record.base_price
            for tier in record.tier_ids.sorted('from_quantity'):
                if record.total_quantity >= tier.from_quantity:
                    price = tier.price
            record.current_price = price
            record.progress = (
                min(record.total_quantity / record.min_volume * 100, 999.9)
                if record.min_volume else 0.0)

    @api.depends('current_price', 'org_fee_percent')
    def _compute_price_breakdown(self):
        """Из чего сложилась цена: поставщику и кооперативу.

        Считается от итоговой цены назад, а не от цены поставщика
        вперёд: итог — то, о чём организатор договорился с поставщиком и
        что видит участник, и он не должен «плыть» из-за округления
        доли. Округляем составляющие, а не итог.
        """
        for record in self:
            pct = record.org_fee_percent or 0.0
            fee = record.current_price * pct / (100.0 + pct)
            record.org_fee_amount = round(fee, 2)
            record.platform_fee_amount = round(fee * PLATFORM_SHARE, 2)
            record.supplier_price = round(record.current_price - fee, 2)

    @api.depends_context('uid')
    @api.depends('order_ids.quantity', 'order_ids.partner_id', 'order_ids.state')
    def _compute_my_order(self):
        me = self.env.user._coop_acting_partner()
        for record in self:
            mine = record.order_ids.filtered(
                lambda o: o.partner_id == me and o.state != 'cancelled')
            record.my_quantity = sum(mine.mapped('quantity'))
            record.my_pickup_code = mine[:1].pickup_code or False

    @api.depends('my_pickup_code')
    def _compute_my_pickup_qr(self):
        """Код выдачи картинкой.

        Через отчётный механизм движка, а не ссылкой `/report/barcode/`
        в разметке: вид формы — не шаблон QWeb, и подстановка значения в
        `src` там просто не выполняется. Поле же приходит на экран
        готовой картинкой и работает одинаково и в форме, и в печати.
        """
        reports = self.env['ir.actions.report']
        for record in self:
            if not record.my_pickup_code:
                record.my_pickup_qr = False
                continue
            try:
                image = reports.barcode(
                    'QR', record.my_pickup_code, width=180, height=180)
                record.my_pickup_qr = base64.b64encode(image).decode()
            except Exception as error:
                # Картинка — удобство, а код и так виден рядом числом.
                # Уронить из-за неё весь экран было бы несоразмерно.
                _logger.warning('Код выдачи не нарисовался: %s', error)
                record.my_pickup_qr = False

    @api.depends_context('uid')
    def _compute_my_roles(self):
        # Организации считаются вместе с человеком: складчину ведёт
        # кооператив, а нажимает кнопки тот, кому он это поручил.
        mine = self.env.user._coop_partner_ids()
        for record in self:
            record.is_organizer = record.organizer_id.id in mine
            record.is_participant = bool(record.order_ids.filtered(
                lambda o: o.partner_id.id in mine and o.state != 'cancelled'))
            record.is_supplier = record.supplier_id.id in mine
            # Пункта выдачи может не быть вовсе — тогда выдаёт
            # организатор, и кнопки приёмки должны достаться ему, а не
            # пропасть.
            record.is_pickup_operator = (
                record.pickup_operator_id.id in mine
                if record.pickup_operator_id
                else record.organizer_id.id in mine)
            record.is_showcase_admin = record.showcase_admin_id.id in mine

    def _wants(self, operator, value):
        """Что именно спросили: «да» или «нет».

        Odoo приводит `= True` к `in {True}` и передаёт множество, а не
        список — значение разбирается как последовательность.
        """
        if isinstance(value, (list, tuple, set, frozenset)):
            want = True in value
        else:
            want = bool(value)
        if operator in ('!=', 'not in'):
            want = not want
        return want

    def _search_is_organizer(self, operator, value):
        mine = list(self.env.user._coop_partner_ids())
        yes = self._wants(operator, value)
        return [('organizer_id', 'in' if yes else 'not in', mine)]

    def _search_is_participant(self, operator, value):
        mine = list(self.env.user._coop_partner_ids())
        yes = self._wants(operator, value)
        condition = [('order_ids.partner_id', 'in', mine),
                   ('order_ids.state', '!=', 'cancelled')]
        if yes:
            return condition
        return ['!', ('id', 'in', self.search(condition).ids)]

    # ── Действия ─────────────────────────────────────────────────────────

    can_join = fields.Boolean(
        string='Можно участвовать', compute='_compute_can_join',
        help='Сбор идёт, и я его не организую.')
    my_order_id = fields.Many2one(
        'coop.groupbuy.order', string='Мой заказ', compute='_compute_can_join')

    @api.depends_context('uid')
    @api.depends('state', 'organizer_id', 'order_ids.partner_id',
                 'order_ids.state')
    def _compute_can_join(self):
        """Тот же вопрос, что решает кнопку, и тот же, что решает отказ.

        Заодно находим свой заказ: у кого он уже есть, тому показываем
        его, а не вторую кнопку «участвовать».
        """
        mine = self.env.user.coop_actor_partner_ids
        for record in self:
            own = record.order_ids.filtered(
                lambda entry: entry.partner_id in mine and entry.state != 'cancelled')[:1]
            record.my_order_id = own
            record.can_join = bool(
                record.state == 'collecting'
                and record.organizer_id not in mine
                and not own)

    def action_join(self):
        """«Участвовать» — как в макете (`ext-group-buying.html`).

        Открывает окно заказа: сколько беру. Сколько — не мелочь: от
        общего количества зависит, какая ступень цены сработает, и
        участник должен назвать число сам.
        """
        self.ensure_one()
        if not self.can_join:
            raise UserError(_(
                'Участвовать можно в идущем сборе, не в своём, и один раз.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Участие в складчине «%s»') % self.name,
            'res_model': 'coop.groupbuy.join',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_groupbuy_id': self.id},
        }

    def _post_to_community(self, body):
        """Сказать сообществу, что произошло.

        Отдельным видом записи (`subtype` «Событие»), а не обычным
        сообщением: иначе ход закупок утонет в разговорах, и отличить
        одно от другого в общей ленте будет нечем.

        Молчит, если сообщество не указано, и не падает, если запись не
        прошла: лента — это рассказ о событии, а не само событие.
        Уронить закрытие сбора из-за неудачной записи в ленту было бы
        несоразмерно.
        """
        self.ensure_one()
        if not self.community_id:
            return
        try:
            subtype = self.env.ref(
                'coop_communities.mt_community_economics',
                raise_if_not_found=False)
            self.community_id.message_post(
                body=body,
                subtype_id=subtype.id if subtype else None,
                message_type='comment')
        except Exception as error:
            _logger.warning(
                'Событие закупки %s не попало в ленту сообщества: %s',
                self.id, error)

    def action_stop(self):
        """Закрыть сбор заказов.

        Если минимальный выкуп не набран, закупка не состоялась: партию
        поставщик не отгрузит, и делать вид, что всё идёт своим чередом,
        нечестно по отношению к тем, кто уже заказал.
        """
        for record in self:
            if record.state != 'collecting':
                raise UserError(_('Сбор по этой закупке уже закрыт.'))
            if record.total_quantity < record.min_volume:
                record.write({'state': 'cancelled'})
                record.message_post(body=_(
                    'Закупка не состоялась: набрано %(got)s из %(need)s '
                    '%(unit)s. Заказы отменены.',
                    got=record.total_quantity, need=record.min_volume,
                    unit=record.unit_label))
                record.order_ids.write({'state': 'cancelled'})
                record._post_to_community(_(
                    'Закупка «%(name)s» не состоялась: набрано %(got)s из '
                    '%(need)s %(unit)s.',
                    name=record.name, got=record.total_quantity,
                    need=record.min_volume, unit=record.unit_label))
                continue
            record.write({'state': 'stopped'})
            record.order_ids.filtered(lambda o: o.state == 'draft').write(
                {'state': 'confirmed'})
            record.message_post(body=_(
                'Сбор закрыт: %(got)s %(unit)s по цене %(price)s ₽.',
                got=record.total_quantity, unit=record.unit_label,
                price=_rub(record.current_price)))
            record._post_to_community(_(
                'Закупка «%(name)s» набралась: %(got)s %(unit)s, '
                '%(people)s участников, цена %(price)s ₽ за %(unit)s.',
                name=record.name, got=record.total_quantity,
                unit=record.unit_label, people=record.participant_count,
                price=_rub(record.current_price)))
        return True

    def action_delivering(self):
        """Поставщик отгрузил партию.

        Действие поставщика, а не безликий переход состояния. Отмечает
        его сам поставщик, если он на платформе, либо организатор —
        поставщик может быть и не зарегистрирован.
        """
        today = fields.Date.context_today(self)
        for record in self:
            if record.state != 'stopped':
                raise UserError(_(
                    'Отгружать нечего: сбор по этой закупке ещё не '
                    'закрыт или партия уже в пути.'))
            record.write({'state': 'delivering', 'shipped_on': today})
            record.message_post(body=_(
                'Поставщик отгрузил партию %(when)s. Ждём довоз%(eta)s.',
                when=today,
                eta=_(' к %s') % record.delivery_date
                if record.delivery_date else ''))
        return True

    def action_handout(self):
        """Оператор пункта выдачи принял партию — начинается раздача."""
        today = fields.Date.context_today(self)
        for record in self:
            if record.state != 'delivering':
                raise UserError(_(
                    'Принимать нечего: партия ещё не отгружена.'))
            record.write({'state': 'handout', 'received_on': today})
            record._post_to_community(_(
                'Закупка «%(name)s»: партия пришла, раздача началась. '
                'Забирать: %(where)s.',
                name=record.name,
                where=record.pickup_point or _('уточняется')))
            record.message_post(body=_(
                'Партия принята %(when)s. Забирать: %(where)s. Назовите '
                'свой код выдачи — он есть в вашем заказе.',
                when=today,
                where=record.pickup_point or _('уточняется')))
        return True

    def action_showcase_publish(self):
        """Администратор витрины пускает закупку в общий каталог."""
        for record in self:
            record.write({'showcase_state': 'published',
                          'showcase_note': False})
            record.message_post(body=_('Закупка выставлена на витрину.'))
        return True

    def action_showcase_reject(self):
        """Отклонить закупку с витрины.

        Причина обязательна: отказ без причины участник читает как
        произвол, и следующую закупку он просто не заведёт.
        """
        for record in self:
            if not (record.showcase_note or '').strip():
                raise UserError(_(
                    'Напишите, почему закупка не идёт на витрину. Отказ '
                    'без причины читается как произвол.'))
            record.write({'showcase_state': 'rejected'})
            record.message_post(body=_(
                'Закупка снята с витрины: %s', record.showcase_note))
        return True

    def action_done(self):
        """Закупка завершена — все забрали своё."""
        for record in self:
            waiting = record.order_ids.filtered(
                lambda o: o.state == 'confirmed')
            if waiting:
                raise UserError(_(
                    'Ещё %s участников не забрали заказ. Пока они не '
                    'забрали, закупка не завершена.') % len(waiting))
            record.write({'state': 'done'})
        return True


class CoopGroupBuyTier(models.Model):
    """Уровень цены: сколько набрали — столько стоит.

    Уровни задаёт организатор по договорённости с поставщиком. Порог —
    общий объём заказа, а не объём одного участника: в этом весь смысл
    складчины.
    """
    _name = 'coop.groupbuy.tier'
    _description = 'Уровень цены совместной закупки'
    _order = 'from_quantity'

    groupbuy_id = fields.Many2one(
        'coop.groupbuy', string='Закупка', required=True, ondelete='cascade',
        index=True)
    from_quantity = fields.Float(
        string='От объёма', required=True, digits=(16, 3))
    price = fields.Float(string='Цена за единицу', required=True, digits=(16, 2))

    _price_positive = models.Constraint(
        'check(price > 0)',
        'Цена уровня должна быть больше нуля.',
    )


class CoopGroupBuyOrder(models.Model):
    """Заказ участника в складчине."""
    _name = 'coop.groupbuy.order'
    _description = 'Заказ в совместной закупке'
    _order = 'create_date desc, id desc'

    groupbuy_id = fields.Many2one(
        'coop.groupbuy', string='Закупка', required=True, ondelete='cascade',
        index=True)
    partner_id = fields.Many2one(
        'res.partner', string='Участник', required=True, index=True,
        default=lambda self: self.env.user._coop_acting_partner())
    quantity = fields.Float(string='Сколько', required=True, digits=(16, 3))
    amount = fields.Float(
        string='К оплате', compute='_compute_amount', store=True,
        digits=(16, 2))
    supplier_amount = fields.Float(
        string='Поставщику', compute='_compute_amount', store=True,
        digits=(16, 2),
        help='Сколько из вашей суммы уходит поставщику.')
    fee_amount = fields.Float(
        string='Оргсбор', compute='_compute_amount', store=True,
        digits=(16, 2),
        help='Сколько из вашей суммы получает организатор вместе с '
             'комиссией платформы.')
    platform_fee_amount = fields.Float(
        string='Комиссия платформы', compute='_compute_amount', store=True,
        digits=(16, 2),
        help='5 % оргсбора из вашей суммы.')

    state = fields.Selection([
        ('draft', 'В сборе'),
        ('confirmed', 'Подтверждён'),
        ('taken', 'Забран'),
        ('cancelled', 'Отменён'),
    ], string='Состояние', default='draft', required=True, index=True)

    # Код выдачи. Короткий и читаемый вслух: в пункте выдачи телефон с
    # экраном достают не все и не всегда, а продиктовать шесть знаков
    # может каждый. QR — это тот же код картинкой, чтобы не диктовать.
    pickup_code = fields.Char(
        string='Код выдачи', readonly=True, copy=False, index=True,
        help='Назовите его на пункте выдачи. QR — тот же код картинкой.')

    _quantity_positive = models.Constraint(
        'check(quantity > 0)',
        'Заказать можно только положительное количество.',
    )

    @api.depends('quantity', 'groupbuy_id.current_price',
                 'groupbuy_id.supplier_price', 'groupbuy_id.org_fee_amount')
    def _compute_amount(self):
        """Сумма считается по текущей цене — она общая для всех.

        Поэтому заказавший первым платит столько же, сколько заказавший
        последним: набранный объём удешевляет партию целиком, а не
        отдельные заказы.

        Разбивка считается тут же: человеку важнее не общий процент, а
        сколько из его собственных денег уходит кооперативу.
        """
        for record in self:
            buy = record.groupbuy_id
            record.amount = record.quantity * buy.current_price
            record.supplier_amount = round(
                record.quantity * buy.supplier_price, 2)
            record.fee_amount = round(record.quantity * buy.org_fee_amount, 2)
            record.platform_fee_amount = round(record.fee_amount * PLATFORM_SHARE, 2)

    @api.model_create_multi
    def create(self, vals_list):
        """Код выдачи заводится вместе с заказом.

        Сразу, а не в момент раздачи: участник должен знать его заранее
        и не бегать за ним, когда очередь уже стоит.
        """
        for vals in vals_list:
            if not vals.get('pickup_code'):
                vals['pickup_code'] = self._new_pickup_code()
        return super().create(vals_list)

    @api.model
    def _new_pickup_code(self):
        """Шесть знаков без похожих друг на друга.

        Ни `0` и `O`, ни `1` и `I`: код диктуют вслух и набирают руками,
        и пара неразличимых знаков превращает выдачу в спор.
        """
        alphabet = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
        while True:
            code = ''.join(secrets.choice(alphabet) for _unused in range(6))
            if not self.sudo().search_count([('pickup_code', '=', code)]):
                return code

    def action_take(self):
        """Отметить, что заказ забран."""
        for record in self:
            if record.groupbuy_id.state != 'handout':
                raise UserError(_(
                    'Раздача ещё не началась — забирать нечего.'))
            record.state = 'taken'
        return True

    def action_cancel(self):
        """Отказаться от заказа.

        До «стопа» — свободно: участник передумал, объём пересчитается.
        После — нельзя: партия уже заказана у поставщика, и отказ одного
        означает, что за него платят остальные.
        """
        for record in self:
            if record.groupbuy_id.state != 'collecting':
                raise UserError(_(
                    'Сбор закрыт, партия заказана у поставщика. Отказ '
                    'сейчас означал бы, что за вас доплачивают остальные.'))
            record.state = 'cancelled'
        return True
