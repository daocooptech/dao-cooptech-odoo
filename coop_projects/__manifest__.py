# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — проекты (краудресурсинг)',
    'summary': 'Проекты, которые собирают не только деньги, но труд, технику и материалы',
    'description': """
Краудресурсинг — следующая ступень после краудинвестинга.

Разница в том, чем скидываются. В краудфандинге и краудинвестинге — только
деньгами; здесь — чем угодно, что имеет стоимость: трудом, техникой,
материалами, помещением, знаниями, деньгами.

Отсюда всё устройство раздела. Доля участника не вписывается руками, а
складывается: его вклад, делённый на сумму всех вкладов. Иначе смену
экскаваторщика и перевод на счёт не свести в одну величину, и
«коллективный проект» распадётся на инвесторов и наёмных.

Управление проектом здесь не ведётся: для этого есть штатный модуль Odoo,
и он подключается, когда проект собран и запущен.
""",
    'author': 'ДАО КООПТЕХ',
    'category': 'Cooperative',
    'version': '20.0.1.3.50',
    'license': 'LGPL-3',
    'depends': ['coop_base', 'coop_resources', 'coop_skills', 'project', 'project_todo', 'hr_timesheet', 'mail'],
    'data': [
        'security/coop_project_groups.xml',
        'views/project_catalog_views.xml',
        'views/coop_contribution_dispute_views.xml',
        'views/coop_contribution_settlement_views.xml',
        'views/coop_project_dao_poll_views.xml',
        'views/coop_project_views.xml',
        'views/coop_project_add_views.xml',
        'views/coop_project_need_views.xml',
        'views/coop_contribution_offers_views.xml',
        'views/coop_need_skill_views.xml',
        'views/project_note_views.xml',
        'views/project_project_views.xml',
        'data/project_task_stage_data.xml',
        'data/coop_project_backfill.xml',
        'data/coop_project_readiness.xml',
        'data/coop_project_cron.xml',
        'data/project_stage_data.xml',
        'data/coop_project_public_actions.xml',
        'security/ir.access.csv',
    ],
    'assets': {
        'web.assets_backend': [
            'coop_projects/static/src/scss/coop_projects.scss',
            'coop_projects/static/src/js/notes_board.js',
            'coop_projects/static/src/xml/notes_board.xml',
            'coop_projects/static/src/js/readiness_ring.js',
            'coop_projects/static/src/xml/readiness_ring.xml',
            'coop_projects/static/src/js/project_preview.js',
            'coop_projects/static/src/xml/project_preview.xml',
            'coop_projects/static/src/js/offer_counter.js',
            'coop_projects/static/src/xml/offer_counter.xml',
            'coop_projects/static/src/js/offers_review.js',
            'coop_projects/static/src/xml/offers_review.xml',
            'coop_projects/static/src/js/need_matches.js',
            'coop_projects/static/src/xml/need_matches.xml',
            'coop_projects/static/src/js/project_summary.js',
            'coop_projects/static/src/xml/project_summary.xml',
            'coop_projects/static/src/xml/task_create_button.xml',
            'coop_projects/static/src/js/task_control_panel.js',
            'coop_projects/static/src/xml/task_control_panel.xml',
            'coop_projects/static/src/js/pm_settings_toggle.js',
            'coop_projects/static/src/js/pm_chatter.js',
            'coop_projects/static/src/js/public_join.js',
            'coop_projects/static/src/xml/pm_chatter.xml',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
