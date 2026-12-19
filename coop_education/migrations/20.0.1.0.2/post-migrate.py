# -*- coding: utf-8 -*-
"""Publish the AI Agents course introduced in version 20.0.1.0.1.

The course data file is intentionally noupdate=1 to protect learning content
and quiz data from being overwritten on every module upgrade. This migration
publishes the existing records once, without rewriting their content.
"""


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    course = env.ref('coop_education.course_ai_agents', raise_if_not_found=False)
    if not course:
        return

    course.write({
        'visibility': 'public',
        'enroll': 'public',
        'website_published': True,
    })
    slides = env['slide.slide'].search([
        ('channel_id', '=', course.id),
        ('is_category', '=', False),
    ])
    slides.write({
        'is_published': True,
        'website_published': True,
    })
