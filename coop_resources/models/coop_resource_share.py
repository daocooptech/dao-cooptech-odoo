# -*- coding: utf-8 -*-
"""Совладение ресурсом — решение владельца 529 от 26.10.2026.

Вопрос был «ресурс у нескольких совладельцев (общая техника, склад) — кто
ставит цену и как делится выручка?». Владелец: «по долям владения».
Отсюда три правила:

1. У ресурса — список совладельцев с долями, в сумме ровно 100 %.
   Владелец объявления (`owner_id`) — один из них: он разместил и
   отвечает за объявление, но его доля — такая же строка, как у всех.
2. Цену и условия ставит любой совладелец с полномочием на объявление
   (`can_manage`) — правило записи на `coop.resource` пускает его править.
   Состав совладельцев и доли меняет только владелец объявления: иначе
   совладелец с полномочием мог бы переписать доли в свою пользу.
3. Выручка сделки делится по долям автоматически — снимком долей на
   момент сделки (`coop.deal.share` в `coop_deals`): доли, изменённые
   после, на прошлые сделки не влияют.

Пустой список значит «весь ресурс у владельца объявления» — так у
подавляющего большинства объявлений, и заводить им строку «100 %» незачем.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class CoopResourceShare(models.Model):
    _name = 'coop.resource.share'
    _description = 'Доля совладельца ресурса'
    _order = 'resource_id, share_pct desc, id'

    resource_id = fields.Many2one(
        'coop.resource', string='Ресурс', required=True, index=True,
        ondelete='cascade')
    partner_id = fields.Many2one(
        'res.partner', string='Совладелец', required=True, index=True,
        help='Человек или организация.')
    share_pct = fields.Float(
        string='Доля, %', digits=(5, 2), required=True,
        help='Доли всех совладельцев в сумме — 100 %.')
    can_manage = fields.Boolean(
        string='Ставит цену и условия', default=True,
        help='Полномочие на объявление: менять цену, способы и условия.')
    is_listing_owner = fields.Boolean(
        string='Разместил объявление', compute='_compute_is_listing_owner')

    _partner_once = models.Constraint(
        'UNIQUE(resource_id, partner_id)',
        'Совладелец уже есть в списке — поправьте его долю.')
    _share_positive = models.Constraint(
        'CHECK(share_pct > 0 AND share_pct <= 100)',
        'Доля — больше нуля и не больше 100 %.')

    @api.depends('partner_id', 'resource_id.owner_id')
    def _compute_is_listing_owner(self):
        for share in self:
            share.is_listing_owner = share.partner_id == share.resource_id.owner_id

    # Строки долей правят и напрямую (демо, другие модули), и через форму
    # ресурса. Через форму правка приходит пачкой команд — одной строке
    # −10, другой +10, — и проверка после каждой строки отвергла бы
    # правильный итог. Поэтому форма ресурса ставит `coop_shares_batch` и
    # проверяет сама, один раз, после всей пачки.

    def _coop_check_after(self, resources):
        if not self.env.context.get('coop_shares_batch'):
            resources.exists()._coop_check_shares()

    @api.model_create_multi
    def create(self, vals_list):
        shares = super().create(vals_list)
        self._coop_check_after(shares.resource_id)
        return shares

    def write(self, vals):
        resources = self.resource_id
        result = super().write(vals)
        self._coop_check_after(resources | self.resource_id)
        return result

    def unlink(self):
        resources = self.resource_id
        result = super().unlink()
        self._coop_check_after(resources)
        return result


class CoopResourceCoOwners(models.Model):
    _inherit = 'coop.resource'

    share_ids = fields.One2many(
        'coop.resource.share', 'resource_id', string='Совладельцы',
        help='Пусто — весь ресурс у владельца объявления.')
    co_owned = fields.Boolean(
        string='Совместный ресурс', compute='_compute_co_owned', store=True,
        index=True, help='У ресурса несколько совладельцев.')
    co_owner_count = fields.Integer(
        string='Совладельцев', compute='_compute_co_owned', store=True)
    owner_share_pct = fields.Float(
        string='Доля владельца объявления, %', compute='_compute_co_owned',
        store=True, digits=(5, 2))

    @api.depends('share_ids.partner_id', 'share_ids.share_pct', 'owner_id')
    def _compute_co_owned(self):
        for record in self:
            partners = record.share_ids.partner_id
            record.co_owner_count = len(partners)
            record.co_owned = len(partners) > 1
            own = record.share_ids.filtered(lambda s: s.partner_id == record.owner_id)
            record.owner_share_pct = own.share_pct if record.share_ids else 100.0

    def _coop_check_shares(self):
        """Доли в сумме 100 %, владелец объявления — среди совладельцев.

        Вызывается после записи строк, а не в `@api.constrains`: правка
        долей в форме приходит пачкой команд (одной строке −10, другой
        +10), и проверка на каждой строке отвергла бы правильный итог."""
        for record in self:
            if not record.share_ids:
                continue
            total = round(sum(record.share_ids.mapped('share_pct')), 2)
            if abs(total - 100.0) > 0.01:
                raise ValidationError(_(
                    'Доли совладельцев «%(name)s» в сумме %(total)s %% — '
                    'должно быть ровно 100 %%.',
                    name=record.name, total=('%g' % total).replace('.', ',')))
            if record.owner_id not in record.share_ids.partner_id:
                raise ValidationError(_(
                    'Владелец объявления «%(owner)s» тоже совладелец — '
                    'добавьте его долю в список.',
                    owner=record.owner_id.display_name))

    def write(self, vals):
        # Состав совладельцев и смену владельца объявления — только он сам
        # (или администратор узла). Совладелец с полномочием правит цену и
        # условия, но не доли: иначе переписал бы их в свою пользу.
        if ('share_ids' in vals or 'owner_id' in vals) and not self.env.su \
                and not self.env.user.has_group('base.group_system'):
            mine = self.env.user.coop_publisher_partner_ids
            foreign = self.filtered(lambda r: r.owner_id not in mine)
            if foreign:
                raise UserError(_(
                    'Состав совладельцев и доли меняет только тот, кто '
                    'разместил объявление: %s.') % foreign[:1].owner_id.display_name)
        if 'share_ids' in vals:
            self = self.with_context(coop_shares_batch=True)
        result = super().write(vals)
        if 'share_ids' in vals or 'owner_id' in vals:
            self._coop_check_shares()
        return result

    @api.model_create_multi
    def create(self, vals_list):
        records = super(CoopResourceCoOwners, self.with_context(
            coop_shares_batch=True)).create(vals_list)
        records._coop_check_shares()
        return records.with_context(coop_shares_batch=False)

    def coop_revenue_split(self, amount):
        """Как делится сумма сделки: [(партнёр, доля %, сумма), …].

        Копейки округляем у каждого, остаток округления — владельцу
        объявления: сумма частей обязана совпасть с суммой сделки до
        копейки, иначе зачёт по долям разойдётся с самой сделкой."""
        self.ensure_one()
        amount = amount or 0.0
        if not self.share_ids:
            return [(self.owner_id, 100.0, amount)]
        rows = [(s.partner_id, s.share_pct, round(amount * s.share_pct / 100.0, 2))
                for s in self.share_ids]
        rest = round(amount - sum(r[2] for r in rows), 2)
        if rest:
            rows = [(p, pct, round(a + rest, 2) if p == self.owner_id else a)
                    for p, pct, a in rows]
        return rows


class CoopResourceSharesEdit(models.Model):
    _inherit = 'coop.resource'

    coop_can_edit_shares = fields.Boolean(
        string='Могу менять доли', compute='_compute_coop_can_edit_shares')

    @api.depends('owner_id')
    @api.depends_context('uid')
    def _compute_coop_can_edit_shares(self):
        mine = self.env.user.coop_publisher_partner_ids
        admin = self.env.user.has_group('base.group_system')
        for record in self:
            record.coop_can_edit_shares = bool(record.id) and (
                admin or record.owner_id in mine)
