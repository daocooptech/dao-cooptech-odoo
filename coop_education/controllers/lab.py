# -*- coding: utf-8 -*-
"""Student-facing laboratory pages and submission endpoint.

The controller stores source code only. It never executes student code.
Execution is delegated to a separate sandboxed Runner in a later stage.
"""
from odoo import http
from odoo.exceptions import AccessError, ValidationError
from odoo.http import request


class CoopEducationLabController(http.Controller):

    @http.route('/my/labs', type='http', auth='user', website=True, sitemap=False)
    def my_labs(self, **kwargs):
        labs = request.env['coop.education.lab'].search([
            ('active', '=', True),
            ('state', '=', 'published'),
            ('channel_id.is_published', '=', True),
        ], order='channel_id, sequence, id')
        return request.render('coop_education.portal_lab_list', {'labs': labs})

    @http.route('/my/labs/<int:lab_id>', type='http', auth='user', website=True, sitemap=False)
    def lab_detail(self, lab_id, **kwargs):
        lab = request.env['coop.education.lab'].browse(lab_id).exists()
        if not lab or not lab.active or lab.state != 'published' or not lab.channel_id.is_published:
            return request.not_found()
        attempts = request.env['coop.education.attempt'].search([
            ('lab_id', '=', lab.id),
            ('user_id', '=', request.env.user.id),
        ], order='submitted_at desc, id desc')
        return request.render('coop_education.portal_lab_detail', {
            'lab': lab,
            'attempts': attempts,
            'submission_error': False,
        })

    @http.route('/my/labs/<int:lab_id>/submit', type='http', auth='user',
                website=True, methods=['POST'], csrf=True, sitemap=False)
    def lab_submit(self, lab_id, source_code='', **kwargs):
        lab = request.env['coop.education.lab'].browse(lab_id).exists()
        if not lab or not lab.active or lab.state != 'published' or not lab.channel_id.is_published:
            return request.not_found()
        try:
            request.env['coop.education.attempt'].create({
                'lab_id': lab.id,
                'source_code': source_code,
            })
        except (AccessError, ValidationError) as error:
            return request.render('coop_education.portal_lab_detail', {
                'lab': lab,
                'attempts': request.env['coop.education.attempt'].search([
                    ('lab_id', '=', lab.id),
                    ('user_id', '=', request.env.user.id),
                ], order='submitted_at desc, id desc'),
                'submission_error': str(error),
            }, status=400)
        return request.redirect('/my/labs/%s?submitted=1' % lab.id)
