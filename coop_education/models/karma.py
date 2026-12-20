# -*- coding: utf-8 -*-
"""Register laboratory attempts as valid gamification karma origins."""
from odoo import _, models


class GamificationKarmaTracking(models.Model):
    _inherit = 'gamification.karma.tracking'

    def _get_origin_selection_values(self):
        return super()._get_origin_selection_values() + [
            ('coop.education.attempt', _('Laboratory work')),
        ]
