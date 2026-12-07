{
    "name": "Translation Helper",
    "summary": "Помощник для ручного перевода полей и представлений Odoo",
    "description": """
Помощник по переводам
=====================

Инструмент для ручного перевода полей, представлений и меню Odoo с поддержкой
глоссариев, памяти переводов и сохранением в локальные PO-файлы модулей.

Возможности:
------------
* Ручной перевод полей через контекстное меню
* Перевод нескольких полей одновременно
* Поддержка переводимых полей типа char, text и html
* Поддержка глоссариев для согласованной терминологии
* Память переводов для повторного использования
* Интеграция с режимом разработчика
* Настраиваемые параметры перевода
* Поддержка перевода меню и представлений
* Сохранение переводов в локальные PO-файлы модулей

Технические детали:
-------------------
* Расширяет модели ir.http, ir.qweb, base
* JavaScript-компоненты для интеграции с UI
* Слой абстракции сервисов перевода
* Парсинг PO-файлов и управление глоссариями
* Контекстно-зависимый перевод с метаданными полей
    """,
    "author": "MK.Lab, RuOdoo",
    "website": "https://ruodoo.ru",
    "category": "Productivity/Translations",
    "version": "20.0.1.0.1",
    "depends": ["web"],
    "external_dependencies": {
        "python": ["polib"],
    },
    "license": "LGPL-3",
    "data": [
        "security/ir.access.csv",
        "views/res_config_settings_views.xml",
        "views/templates.xml",
        "wizards/translation_helper_wizard.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "translation_helper/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
    "maintainers": ["mklab", "ruodoo"],
}
