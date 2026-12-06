# -*- coding: utf-8 -*-
{
    'name': 'ДАО КООПТЕХ — данные для проверки',
    'summary': 'Немного данных в разделы МВП, чтобы экраны не были пустыми',
    'description': """
Небольшой набор данных в разделы платформы: ресурсы, проект, навыки,
сделка. Взяты из прототипа — так стенд и макет говорят об одних и тех же
вещах, и расхождение между нарисованным и работающим видно сразу.

Это demo-данные: при установке без демо-режима они не ставятся и в боевую
базу не попадают.
""",
    'author': 'ДАО КООПТЕХ',
    'category': 'Cooperative',
    'version': '20.0.1.0.93',
    'license': 'LGPL-3',
    'depends': ['coop_base', 'coop_people', 'coop_orgs', 'coop_resources', 'coop_skills', 'coop_vacancies', 'coop_projects', 'coop_communities', 'coop_attributes', 'coop_profile', 'coop_deals', 'coop_documents', 'coop_wallet', 'coop_bounty', 'coop_messages', 'coop_wall', 'coop_programs', 'coop_groupbuy', 'coop_events', 'coop_auctions', 'coop_warehouse', 'product', 'project', 'hr_skills', 'sale_management', 'purchase', 'coop_invoicing', 'coop_crm', 'coop_mrp', 'coop_tokenomics', 'coop_support', 'coop_token_sale'],
    'data': [
        'data/coop_admin_rights.xml',
        'data/coop_reference_data.xml',
        'data/coop_operator_data.xml',
        'data/coop_showcase_user.xml',
        'data/coop_demo_data.xml',
        'data/coop_people_data.xml',
        'data/coop_load.xml',
        'security/ir.access.csv',
    ],
    'installable': True,
}
