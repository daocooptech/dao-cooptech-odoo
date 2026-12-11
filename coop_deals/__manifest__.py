# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — сделки',
    'summary': 'Сделки между равноправными сторонами: продажа, аренда, обмен, дар, доля в проекте',
    'description': """
Сделка платформы — не заказ.

В заказе роли жёсткие: есть продавец и есть покупатель, и всё считается
от продавца. На платформе стороны равноправны, а сделка бывает обменом,
даром, вкладом в проект и взаимным кредитом — там продавца нет вовсе.

Деньги через платформу не ходят. График платежей — учёт договорённости:
стороны согласовали рассрочку, а факт получения отмечает получатель.
Держать чужие средства и переводить их по команде — банковская операция,
и на неё нужна лицензия.

Сделка исполнена, когда акт подтвердили обе стороны. Отзывы открываются
одновременно, когда написаны оба: иначе второй пишется с оглядкой на
первый.
""",
    'author': 'ДАО КООПТЕХ',
    'category': 'Cooperative',
    'version': '20.0.1.4.15',
    'license': 'LGPL-3',
    # website — ради порядка загрузки: в движке 20 его поле вида `visibility`
    # обязательное, и новый вид модуля, загруженного раньше website, падает
    # при `-u` (список отзывов, 19.10.2026; грабли «Odoo 20: новый вид»).
    'depends': ['coop_base', 'coop_resources', 'coop_skills', 'coop_vacancies',
                'coop_projects', 'mail', 'website'],
    'data': [
        'data/coop_deal_data.xml',
        'data/coop_contribute_ways.xml',
        'report/coop_deal_reports.xml',
        # Заказ у продавца — раньше видов сделки: его наследник формы
        # ресурса обновляется первым, иначе проверка формы при обновлении
        # спотыкается о старое поле корзины в базе (06.12.2026).
        'views/coop_cart_views.xml',
        'views/coop_deal_views.xml',
        'views/coop_deal_registry_views.xml',
        'views/coop_contribute_deal_views.xml',
        'views/coop_deal_inquiry_views.xml',
        'security/ir.access.csv',
    ],
    'assets': {
        'web.assets_backend': [
            'coop_deals/static/src/scss/coop_deals.scss',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
