# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — образование',
    'summary': 'Курсы для участников на штатном eLearning Odoo: каталог полками по темам, мои курсы',
    'description': """
Решение 411: «Образование — стандартный модуль Odoo по курсам»
(eLearning, `website_slides`). Сами курсы, уроки, прохождение, тесты и
отзывы — штатные; здесь только то, чего у штатного модуля нет для
платформы: каталог курсов в общем виде каталогов (полки по темам, плитка
с обложкой, автором, числом уроков и учеников, оценкой и моим
прогрессом) и раздел «Образование» в левом меню.

Курс открывается на штатной странице курса — там уроки, прогресс и
отзывы.
""",
    'author': 'ДАО КООПТЕХ',
    'website': 'https://daocooptech.ru',
    'category': 'Cooperative',
    'version': '20.0.1.0.10',
    'license': 'LGPL-3',
    'depends': ['website_slides', 'coop_base', 'coop_theme'],
    'data': [
        'security/ir.model.access.csv',
        'security/lab_rules.xml',
        'data/ai_agents_course.xml',
        'data/ai_agents_labs.xml',
        'data/lab_runner_cron.xml',
        'views/coop_education_views.xml',
        'views/lab_views.xml',
        'views/lab_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'coop_education/static/src/scss/coop_education.scss',
        ],
    },
    'post_init_hook': '_post_init',
    'installable': True,
    'application': True,
}
