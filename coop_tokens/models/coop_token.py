# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class CoopTokenTransaction(models.Model):
    """Движение внутренних токенов платформы.

    Токен — внутренняя расчётная единица платформы, и границы у неё узкие
    намеренно. Ими оплачиваются услуги самой платформы (пока — продвижение
    объявления в каталоге), и только это.

    Чем токен здесь **не** является и почему:

    - не средство расчёта между участниками за товары и услуги:
      рассчитываться собственной единицей нельзя — введение денежных
      суррогатов запрещено (ст. 75 Конституции, ст. 27 ФЗ от 10.07.2002
      № 86-ФЗ). Продать сами токены другому участнику за рубли можно
      (решения 674, 715, модуль `coop_token_sale`): деньги идут продавцу
      через платёжный сервис, платформа на время оплаты держит токены;
    - платформа не выкупает их обратно сама: обратный выкуп превратил бы
      токен в средство платежа;
    - не цифровая валюта и не ЦФА по 259-ФЗ: токен не удостоверяет прав
      требования и не обращается вне платформы.

    Что он есть: предоплаченная единица услуги платформы плюс механизм
    поощрения. Пополнить баланс можно рублями (аванс за услугу) или
    получить начислением за вклад в общее дело — второе решает владелец,
    правила начисления согласуются отдельно.

    Курс к рублю — один к одному, и на экранах участник видит рубли
    (решение владельца от 7 сентября). Держать в голове второй счёт ради
    платы за место в выдаче незачем, а паритет избавляет от переоценки:
    списание в сто единиц и есть сто рублей. Единица при этом остаётся
    учётной — обратно в деньги не выкупается и за пределы платформы не
    выходит, иначе она стала бы средством платежа со всеми вытекающими.
    Перепродажа между участниками за рубли — `coop_token_sale`.

    Хранятся движения, а не остаток. Остаток считается как их сумма:
    иначе первое же расхождение между «сколько было» и «откуда взялось»
    станет неразрешимым — по остатку нельзя восстановить историю, по
    истории остаток восстанавливается всегда.
    """
    _name = 'coop.token.transaction'
    _description = 'Движение токенов COOP'
    _order = 'create_date desc, id desc'

    partner_id = fields.Many2one(
        'res.partner', string='Участник', required=True,
        ondelete='cascade', index=True)
    amount = fields.Integer(
        string='Сумма, ₽', required=True,
        help='Положительное — начисление, отрицательное — списание. '
             'Единица платформы приравнена к рублю один к одному.')
    kind = fields.Selection([
        ('topup', 'Пополнение'),
        ('grant', 'Начисление за вклад'),
        ('promotion', 'Оплата продвижения'),
        ('refund', 'Возврат'),
        ('correction', 'Корректировка'),
    ], string='Основание', required=True, index=True)
    description = fields.Char(string='Пояснение')

    # Ссылка на то, за что списано. Без неё через месяц никто не скажет,
    # какое именно объявление продвигали за эти токены.
    res_model = fields.Char(string='Модель объекта')
    res_id = fields.Integer(string='Объект')

    _amount_not_zero = models.Constraint(
        'check(amount != 0)',
        'Движение на ноль токенов не имеет смысла.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.partner_id._compute_coop_token_balance()
        return records

    def write(self, vals):
        """Правится только пояснение.

        Сумма, основание, участник и ссылка на объект — это история, а не
        текущее состояние. Исправлять её задним числом значит потерять
        возможность объяснить остаток: по нему нельзя восстановить, откуда
        он взялся, а по истории остаток восстанавливается всегда.

        Ошибочное движение компенсируется встречным, с пояснением, — так
        же, как исправляют проводку в бухгалтерии.
        """
        protected = set(vals) - {'description'}
        if protected:
            raise UserError(_(
                'Движение токенов не изменяется: это история. Ошибку '
                'исправляют встречным движением с пояснением, а не правкой '
                'прежнего.'))
        return super().write(vals)

    def unlink(self):
        raise UserError(_(
            'Движение токенов не удаляется: по остатку без истории нельзя '
            'объяснить, откуда он взялся. Ошибку исправляют встречным '
            'движением.'))


class ResPartner(models.Model):
    _inherit = 'res.partner'

    coop_token_ids = fields.One2many(
        'coop.token.transaction', 'partner_id', string='Движения токенов')
    coop_token_balance = fields.Integer(
        string='Баланс, ₽', compute='_compute_coop_token_balance',
        help='Сумма всех начислений и списаний. Видна только тем, кому '
             'видны движения этого участника (решение 487): самому '
             'человеку и держателям казны его организаций. Не хранится в '
             'карточке участника — иначе чужие деньги читались бы с его '
             'записи в обход правила доступа.')

    @api.depends('coop_token_ids.amount')
    def _compute_coop_token_balance(self):
        Transaction = self.env['coop.token.transaction']
        totals = {
            partner.id: total
            for partner, total in Transaction.sudo()._read_group(
                [('partner_id', 'in', self.ids)],
                groupby=['partner_id'], aggregates=['amount:sum'])
        } if self.ids else {}
        # Правило доступа у движений одно, и баланс ему не противоречит:
        # сумму показывает только тому, кто видит хотя бы одно движение
        # этого участника (казначей своей организации, сам человек, админ).
        visible = set(Transaction.search(
            [('partner_id', 'in', self.ids)]).mapped('partner_id').ids)
        for record in self:
            record.coop_token_balance = (
                totals.get(record.id, 0) if record.id in visible else 0)

    def coop_token_spend(self, amount, kind, description=None, record=None):
        """Списать токены. Возвращает созданное движение.

        Проверка баланса здесь, а не в вызывающем коде: списание в минус
        означало бы, что платформа оказала услугу в долг, а правил
        задолженности у нас нет и заводить их незачем.
        """
        self.ensure_one()
        amount = abs(int(amount))
        if self.coop_token_balance < amount:
            raise UserError(_(
                'Не хватает токенов: нужно %(need)s, на балансе %(have)s.',
                need=amount, have=self.coop_token_balance))
        values = {
            'partner_id': self.id,
            'amount': -amount,
            'kind': kind,
            'description': description,
        }
        if record is not None:
            values.update({'res_model': record._name, 'res_id': record.id})
        return self.env['coop.token.transaction'].sudo().create(values)
