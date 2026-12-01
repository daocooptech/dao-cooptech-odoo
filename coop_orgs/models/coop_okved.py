# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class CoopOkved(models.Model):
    """Вид экономической деятельности по ОКВЭД.

    Зачем отдельный справочник. До 15 сентября 2026 организации в
    каталоге раскладывались по «сфере деятельности» — справочнику из
    мира вакансий. Результат был виден по данным: у одиннадцати
    кооперативов сфера значилась как «Рабочий персонал», у десяти —
    «Финансы, бухгалтерия». Для человека, ищущего работу, это
    осмысленно; для организации нет: это не то, чем она занимается.

    ОКВЭД лучше тремя вещами. Он официальный — на него ссылаются устав,
    отчётность и налоговый режим. Он **уже есть** у каждого
    зарегистрированного юрлица, и заполнять его руками не нужно: он
    приходит из выписки. И он один на всю страну, поэтому по нему
    сходятся кооператив в Вологде и союз в Иркутске.

    Дерево двухуровневое: раздел (буква A–U) и класс (две цифры).
    Полных кодов в классификаторе около двух с половиной тысяч — по ним
    полку не построишь, да и организации редко нужен такой разбор.
    Полный код, как он написан в выписке, хранится строкой у самой
    организации: он нужен для точного поиска и для сверки с реестром.
    """
    _name = 'coop.okved'
    _description = 'Вид деятельности по ОКВЭД'
    _order = 'code'
    _parent_store = True

    name = fields.Char(string='Название', required=True, translate=False)
    code = fields.Char(
        string='Код', required=True, index=True,
        help='Буква раздела (A) или две цифры класса (01).')
    parent_id = fields.Many2one(
        'coop.okved', string='Раздел', index=True, ondelete='cascade',
        help='У класса — раздел, в который он входит. У раздела пусто.')
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('coop.okved', 'parent_id', string='Классы')
    active = fields.Boolean(default=True)

    display_name = fields.Char(compute='_compute_display_name', store=True)

    # Место раздела на витрине каталога (`coop_shelf_rank` в действии
    # каталога организаций): полки идут по месту, при равном — по числу
    # организаций. «Прочие виды услуг» (S) — сборный раздел, куда попадают
    # общественные организации, и он всегда самый большой; владелец
    # 01.12.2026: «надо сделать, чтобы он был в конце».
    shelf_rank = fields.Integer(
        string='Место на витрине', compute='_compute_shelf_rank', store=True)

    _code_uniq = models.Constraint(
        'unique(code)',
        'Такой код ОКВЭД уже заведён: классификатор один на всех.',
    )

    @api.depends('code')
    def _compute_shelf_rank(self):
        for record in self:
            record.shelf_rank = 1 if record.code == 'S' else 0

    @api.depends('code', 'name', 'parent_id')
    def _compute_display_name(self):
        for record in self:
            # У класса код первым: по нему сверяют с выпиской, и искать
            # удобнее по нему же. У раздела буквы нет (владелец 01.12.2026:
            # «удалить английские буквы» в каталоге организаций) — латинская
            # буква A–U в русском заголовке полки читается как опечатка.
            if record.parent_id:
                record.display_name = '%s %s' % (record.code or '', record.name or '')
            else:
                record.display_name = record.name or ''

    @api.constrains('parent_id')
    def _check_depth(self):
        """Дерево ровно в два уровня.

        Классификатор глубже — до шести знаков, — но нам нужны раздел и
        класс: первый для полок, второй для отбора. Третий уровень
        означал бы, что мы копируем справочник целиком, а он большой и
        меняется приказами Росстандарта.
        """
        for record in self:
            if record.parent_id and record.parent_id.parent_id:
                raise ValidationError(_(
                    'Справочник ОКВЭД здесь двухуровневый: раздел и класс. '
                    'Полный код хранится у самой организации строкой.'))

    @api.model
    def _coop_by_code(self, code):
        """Запись по коду. Пусто, если такого кода нет."""
        if not code:
            return self.browse()
        return self.search([('code', '=', code)], limit=1)
