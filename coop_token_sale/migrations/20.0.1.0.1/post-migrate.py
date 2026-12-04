# -*- coding: utf-8 -*-
"""Решение 668 п. 3: объявления резидентов Беларуси снимаются.

Прямая продажа токенов за деньги для них закрыта, пока не подключён
оператор Парка высоких технологий. Открытые объявления без сделок,
ждущих оплаты, — «Снято»; начатые сделки доживают своё.
"""


def migrate(cr, version):
    cr.execute("""
        UPDATE coop_token_sale s SET state = 'cancelled'
          FROM res_partner p JOIN res_country c ON c.id = p.country_id
         WHERE p.id = s.seller_id AND c.code = 'BY' AND s.state = 'open'
           AND NOT EXISTS (SELECT 1 FROM coop_token_sale_deal d
                            WHERE d.sale_id = s.id AND d.state = 'awaiting')
    """)
