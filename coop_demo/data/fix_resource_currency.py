# -*- coding: utf-8 -*-
"""Валюта объявлений ресурсов — по стране города (владелец 02.12.2026).

В демо 305 объявлений были не в рублях, в том числе в российских городах
(«от 2 100 $» за бетономешалку в Ярославле, тенге в Калининграде), а в
Белграде, Дубае, Стамбуле — наоборот, рубли. Ставим валюту страны
города и пересчитываем цену по курсу, чтобы сумма осталась
правдоподобной: в рубли — по курсу валюты, из рублей — обратно.
Курсов в базе нет, поэтому — примерные курсы конца 2026 года, рублей
за единицу. Цена округляется до двух значащих цифр «по-человечески».

Повторный запуск ничего не меняет: берёт только записи, где валюта
не совпадает со страной города.
"""
import math

# Город вне России → валюта страны. Всё прочее (российские города,
# «Удалённо», край, пусто) — рубли.
CITY_CURRENCY = {
    'Алматы': 'KZT', 'Астана': 'KZT', 'Минск': 'BYN', 'Ташкент': 'UZS',
    'Ереван': 'AMD', 'Тбилиси': 'GEL', 'Белград': 'RSD', 'Берлин': 'EUR',
    'Рига': 'EUR', 'Стамбул': 'TRY', 'Дубай': 'AED', 'Пхукет': 'THB',
    'Бангалор': 'INR', 'Нью-Йорк': 'USD',
}
# Рублей за единицу валюты — примерно, конец 2026 года.
RUB_PER = {
    'RUB': 1.0, 'USD': 80.0, 'EUR': 92.0, 'CNY': 11.0, 'KZT': 0.16,
    'BYN': 25.0, 'UZS': 0.0065, 'AMD': 0.21, 'GEL': 29.0, 'RSD': 0.78,
    'TRY': 2.0, 'AED': 21.8, 'THB': 2.4, 'INR': 0.95,
}


def _round(value):
    if value <= 0:
        return value
    digits = 2 if value >= 100 else 3
    step = 10 ** (int(math.floor(math.log10(value))) - digits + 1)
    return round(value / step) * step


def fix_resource_currency(env):
    Currency = env['res.currency'].sudo().with_context(active_test=False)
    by_code = {c.name: c for c in Currency.search([('name', 'in', list(RUB_PER))])}
    resources = env['coop.resource'].sudo().with_context(active_test=False).search([])
    fixed = 0
    for res in resources:
        code = CITY_CURRENCY.get((res.city or '').strip(), 'RUB')
        old = res.currency_id.name or 'RUB'
        if old == code or code not in by_code or old not in RUB_PER:
            continue
        target = by_code[code]
        if not target.active:
            target.active = True
        vals = {'currency_id': target.id}
        if res.price:
            vals['price'] = _round(res.price * RUB_PER[old] / RUB_PER[code])
        res.write(vals)
        fixed += 1
    return fixed
