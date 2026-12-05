# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — настройки участника',
    'summary': 'Экран настроек: учётная запись, подтверждения, и дальше по макету',
    'description': """
Настройки участника — то, что в макете лежит за шестерёнкой в шапке
(`settings.html`): шесть вкладок — Профиль, Приватность, Уведомления,
Безопасность, Оформление, Аккаунт.

Здесь они заводятся по одной, начиная с «Аккаунта»: членство и статус,
подтверждения. Владелец 16 сентября 2026 решил показывать подтверждения
участнику в его настройках, а подтверждение организации — в настройках
организации.

Почему отдельный раздел, а не вкладка «Моей страницы». Страница — то, что
человек показывает другим; настройки — то, что он про себя решает. На
странице стоят объявления, полки и лента, в настройках — кто видит
страницу, куда слать уведомления и чем подтверждена личность. Смешивать
их значит показывать посторонним то, что настроено для себя.
""",
    'author': 'ДАО КООПТЕХ',
    'category': 'Cooperative',
    'version': '20.0.1.1.8',
    'license': 'LGPL-3',
    # auth_totp — двухфакторная проверка во вкладке «Безопасность»;
    # auth_passkey — вход по ключу доступа там же (№ 302).
    'depends': ['coop_base', 'coop_theme', 'coop_people', 'coop_profile', 'coop_deals',
                'coop_orgs', 'coop_wallet', 'auth_totp', 'auth_passkey', 'mail'],
    'data': [
        'data/coop_residency_data.xml',
        'data/coop_notification_data.xml',
        'views/coop_settings_views.xml',
        'views/coop_residency_views.xml',
        'views/coop_settings_key_dialogs.xml',
        'views/coop_org_registry_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'coop_settings/static/src/js/settings_button.js',
            'coop_settings/static/src/scss/coop_settings.scss',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
