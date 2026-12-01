# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — сообщить об ошибке',
    'summary': 'Обращения в поддержку: «Сообщить об ошибке», «Мои обращения», очередь поддержки',
    'description': """
Обращение в поддержку платформы — своя модель с перепиской (решение 713,
задача № 478).

Автор видит только свои обращения, поддержка — все. Статусов три:
Новое, В работе, Закрыто, без подтверждения автором. Вход — пункт
«Сообщить об ошибке» в меню учётной записи и ссылка в подвале; гостю
ссылка на сайте предлагает войти: обращения принимаем только после входа.

Окно — снимок страницы с карандашом, рамкой и ластиком поверх,
технические сведения с ошибками консоли. Внутренние заметки переписки
видит только поддержка. Снимок — html-to-image (MIT, копия из point_of_sale).
""",
    'author': 'ДАО КООПТЕХ',
    'category': 'Cooperative',
    'version': '20.0.1.0.0',
    'license': 'LGPL-3',
    'depends': ['coop_base', 'coop_theme', 'coop_website', 'mail'],
    'data': [
        'security/coop_support_groups.xml',
        'security/ir.access.csv',
        'data/coop_support_sequence.xml',
        'views/coop_support_ticket_views.xml',
        'views/coop_support_footer.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'coop_support/static/src/lib/html_to_image.js',
            'coop_support/static/src/js/console_errors.js',
            'coop_support/static/src/js/report_dialog.js',
            'coop_support/static/src/xml/report_dialog.xml',
            'coop_support/static/src/scss/report_dialog.scss',
            'coop_support/static/src/js/support_menu.js',
            'coop_support/static/src/xml/support_footer.xml',
            'coop_support/static/src/xml/chatter_note.xml',
        ],
    },
    'installable': True,
    'application': False,
}
