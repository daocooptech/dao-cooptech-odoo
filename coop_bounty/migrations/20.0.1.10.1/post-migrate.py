# -*- coding: utf-8 -*-
"""Владелец платформы — в рабочей группе: голосует о дополнительном выпуске."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})

    # Владелец платформы — в рабочей группе (владелец 03.12.2026).
    owner = env['res.users'].search([('login', '=', 'dashkevich')], limit=1)
    Membership = env['coop.membership']
    group = Membership.search([('role', '=', 'platform'), ('state', '=', 'active')], limit=1)
    if owner and group and not Membership.search([
            ('partner_id', '=', owner.partner_id.id), ('role', '=', 'platform'),
            ('state', '=', 'active')], limit=1):
        Membership.create({
            'partner_id': owner.partner_id.id, 'organization_id': group.organization_id.id,
            'role': 'platform', 'state': 'active', 'has_vote': False,
            'joined_on': '2026-12-03',
            'admission_basis': 'Решение владельца платформы от 03.12.2026'})
