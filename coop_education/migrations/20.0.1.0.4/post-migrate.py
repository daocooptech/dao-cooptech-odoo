# -*- coding: utf-8 -*-
"""Assign a stable ASCII SEO slug to the AI Agents course.

Odoo's website slug builder prefers slide.channel.seo_name when it is set.
This avoids Cyrillic characters in shared URLs while preserving the course
record, its title, and the numeric record identifier in the route.
"""


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    course = env.ref('coop_education.course_ai_agents', raise_if_not_found=False)
    if course:
        course.write({'seo_name': 'ai-agents-from-basics-to-production'})
