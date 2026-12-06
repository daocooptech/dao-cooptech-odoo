# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — оформление',
    'summary': 'Палитра, шрифты и скругления платформы в интерфейсе Odoo',
    'description': """
Тема платформы для интерфейса Odoo.

Основное сделано переменными оформления, а не перекрытием готовых правил
селекторами: Odoo собирает интерфейс из переменных, и менять надо их —
перекрытия ломаются на каждом обновлении, переменные переживают его.

Трогается оформление, не раскладка. Переставлять элементы чужого
интерфейса — значит ломать привычки тех, кто уже работает в Odoo, и брать
на себя починку после каждого обновления.

Шрифты локальные и лежат в модуле: узел кооператива может стоять в сети
без выхода наружу, и интерфейс не должен от этого разъезжаться.
""",
    'author': 'ДАО КООПТЕХ',
    'category': 'Cooperative',
    'version': '20.0.1.3.55',
    'license': 'LGPL-3',
    # `mail` в зависимостях не ради моделей, а ради порядка загрузки:
    # ленту в правую колонку уводит сам почтовый модуль, и наша
    # правка должна применяться после его собственной — иначе она
    # молча затирается.
    'depends': ['web', 'mail', 'coop_base'],
    'data': [
        'views/coop_theme_boot.xml',
        'views/coop_sidebar_views.xml',
        'views/coop_contacts_views.xml',
        'views/coop_favorites_views.xml',
        'data/coop_sidebar_resync.xml',
        'security/ir.access.csv',
    ],
    'assets': {
        'web._assets_primary_variables': [
            ('prepend', 'coop_theme/static/src/scss/primary_variables.scss'),
        ],
        'web.assets_backend': [
            'coop_theme/static/src/js/dropdown_place.js',
            'coop_theme/static/src/js/list_columns_toggle.js',
            'coop_theme/static/src/scss/fonts.scss',
            'coop_theme/static/src/scss/palette.scss',
            'coop_theme/static/src/scss/backend.scss',
            'coop_theme/static/src/scss/dark.scss',
            'coop_theme/static/src/scss/catalog_view.scss',
            'coop_theme/static/src/scss/breadcrumb.scss',
            'coop_theme/static/src/scss/form_save.scss',
            'coop_theme/static/src/scss/shell.scss',
            'coop_theme/static/src/js/clipboard_http.js',
            'coop_theme/static/src/js/many2one_all.js',
            'coop_theme/static/src/js/node_path.js',
            'coop_theme/static/src/js/brand.js',
            'coop_theme/static/src/js/boot.js',
            'coop_theme/static/src/js/version_watch.js',
            'coop_theme/static/src/js/form_visibility_guard.js',
            'coop_theme/static/src/js/report_iframe_height.js',
            'coop_theme/static/src/js/platform_page.js',
            'coop_theme/static/src/js/favorite.js',
            'coop_theme/static/src/xml/favorite.xml',
            'coop_theme/static/src/xml/offline_dot.xml',
            'coop_theme/static/src/js/favorites_page.js',
            'coop_theme/static/src/xml/favorites_page.xml',
            'coop_theme/static/src/scss/favorites_page.scss',
            'coop_theme/static/src/js/catalog_sort.js',
            'coop_theme/static/src/js/catalog_map.js',
            'coop_theme/static/src/xml/catalog_map.xml',
            'coop_theme/static/src/js/catalog_filters.js',
            'coop_theme/static/src/xml/catalog_filters.xml',
            'coop_theme/static/src/scss/catalog_filters.scss',
            'coop_theme/static/src/scss/segmented.scss',
            'coop_theme/static/src/scss/steps.scss',
            'coop_theme/static/src/js/record_header.js',
            'coop_theme/static/src/xml/record_header.xml',
            'coop_theme/static/src/scss/add_page.scss',
            'coop_theme/static/src/js/add_page.js',
            'coop_theme/static/src/js/draft_name.js',
            'coop_theme/static/src/xml/add_page.xml',
            'coop_theme/static/src/scss/showcase.scss',
            'coop_theme/static/src/js/media_field.js',
            'coop_theme/static/src/xml/media_field.xml',
            'coop_theme/static/src/js/minimap.js',
            'coop_theme/static/src/xml/minimap.xml',
            'coop_theme/static/src/scss/foreign.scss',
            'coop_theme/static/src/js/catalog_shelves.js',
            'coop_theme/static/src/xml/catalog_shelves.xml',
            'coop_theme/static/src/scss/catalog_shelves.scss',
            'coop_theme/static/src/js/tabs_field.js',
            'coop_theme/static/src/xml/tabs_field.xml',
            'coop_theme/static/src/js/sign_field.js',
            'coop_theme/static/src/xml/sign_field.xml',
            'coop_theme/static/src/js/about_field.js',
            'coop_theme/static/src/xml/about_field.xml',
            'coop_theme/static/src/js/city_field.js',
            'coop_theme/static/src/xml/city_field.xml',
            'coop_theme/static/src/js/inline_field.js',
            'coop_theme/static/src/xml/inline_field.xml',
            'coop_theme/static/src/js/block_field.js',
            'coop_theme/static/src/xml/block_field.xml',
            'coop_theme/static/src/js/contact_lines.js',
            'coop_theme/static/src/js/appearance_widget.js',
            'coop_theme/static/src/xml/appearance_widget.xml',
            'coop_theme/static/src/xml/contact_lines.xml',
            'coop_theme/static/src/js/breadcrumb.js',
            'coop_theme/static/src/xml/breadcrumb.xml',
            'coop_theme/static/src/js/empty_state.js',
            'coop_theme/static/src/xml/empty_state.xml',
            'coop_theme/static/src/js/control_panel.js',
            'coop_theme/static/src/js/form_save.js',
            'coop_theme/static/src/js/readonly_page.js',
            'coop_theme/static/src/xml/form_save.xml',
            'coop_theme/static/src/js/catalog_view.js',
            'coop_theme/static/src/js/icons.js',
            'coop_theme/static/src/xml/icons.xml',
            'coop_theme/static/src/js/shell.js',
            'coop_theme/static/src/js/bell.js',
            'coop_theme/static/src/js/tier_review_gate.js',
            'coop_theme/static/src/xml/tier_review_gate.xml',
            'coop_theme/static/src/xml/bell.xml',
            'coop_theme/static/src/scss/notifications.scss',
            'coop_theme/static/src/js/theme_switch.js',
            'coop_theme/static/src/js/acting_switch.js',
            'coop_theme/static/src/xml/acting_switch.xml',
            'coop_theme/static/src/js/wall.js',
            'coop_theme/static/src/js/bands.js',
            'coop_theme/static/src/scss/wall.scss',
            'coop_theme/static/src/xml/theme_switch.xml',
            'coop_theme/static/src/xml/catalog_view.xml',
            'coop_theme/static/src/xml/shell.xml',
            'coop_theme/static/src/xml/chatter.xml',
        ],
        # Графики и сводная грузятся ленивым пакетом: в основном их модуля
        # ещё нет, и заплатка там не находит `graph_renderer`.
        'web.assets_backend_lazy': [
            'coop_theme/static/src/js/graph_style.js',
        ],
        'web.assets_frontend': [
            'coop_theme/static/src/scss/fonts.scss',
        ],
    },
    'installable': True,
    'auto_install': False,
}
