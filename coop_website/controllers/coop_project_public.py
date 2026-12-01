# -*- coding: utf-8 -*-
"""Публичная страница проекта — `/p/<адрес>` без входа (№ 498, решение 709 п. 1).

Инициатор присылает ссылку своим людям; те видят, о чём проект и чего ему
не хватает, и идут вкладываться. Что видно постороннему, согласовано на
холсте «Публичная страница проекта» (01.12.2026):

- видно: название, вид, тема, город, фото, описание; собрано и нужно,
  порог, срок, правило закрытия; потребности по видам ресурсов со
  стоимостью и долей; инициатор с доверием и проверкой; сколько
  участников — числом; открытые задачи; лента проекта;
- не видно: кто сколько вложил, участники поимённо, контакты, заметки,
  документы, финансы, голосования и споры.

Запись читается от суперпользователя, поэтому отбор — здесь, полями
поимённо: в шаблон уходит словарь, а не запись. Шаблону с записью
в руках ничего не стоило бы однажды вывести и вкладчиков.
"""

from odoo import http, _
from odoo.tools import html2plaintext
from odoo.http import request
from werkzeug.exceptions import NotFound

from odoo.addons.coop_projects.models.coop_project import STATES

MONTHS = ('янв.', 'февр.', 'марта', 'апр.', 'мая', 'июня', 'июля',
          'авг.', 'сент.', 'окт.', 'нояб.', 'дек.')

# Слово о том, как устроен проект: гостю «вид — ДАО» ничего не говорит.
KIND_TEXT = {
    'cooperative': 'Вид — кооперативный: за вклад участник получает пай.',
    'commercial': 'Вид — коммерческий: за вклад участник получает долю.',
    'nonprofit': 'Вид — некоммерческий: вклады идут на общее дело, без долей и паёв.',
    'dao': 'Вид — ДАО: за вклад участник получает долю и голос.',
}
SHARE_LABEL = {'cooperative': 'Пай, %', 'commercial': 'Доля, %', 'dao': 'Доля, %'}
RULE_TEXT = {
    'all_or_nothing': 'Правило закрытия — «Только полный сбор»: проект '
                      'запускается, только если собрано всё нужное.',
    'threshold': 'Правило закрытия — «От порога»: при %s %% собранного '
                 'проект запускается, остальное докупаем по ходу.',
    'keep_all': 'Правило закрытия — «Оставляем собранное»: проект '
                'запускается при любом сборе, каждого вкладчика спросим, '
                'вернуть ему вклад или оставить проекту.',
}


def _money(value, cents=False):
    text = ('{:,.2f}' if cents else '{:,.0f}').format(value or 0)
    return text.replace(',', ' ').replace('.', ',') + ' ₽'


def _day(date):
    return '%s %s' % (date.day, MONTHS[date.month - 1]) if date else ''


def _initials(name):
    parts = [p for p in (name or '').replace('«', ' ').replace('»', ' ').split() if p[:1].isalpha()]
    return ''.join(p[0] for p in parts[:2]).upper() or '?'


class CoopProjectPublic(http.Controller):

    def _coop_public_project(self, slug):
        project = request.env['coop.project'].sudo().search([
            ('coop_public', '=', True), ('coop_public_slug', '=', slug),
            ('state', '!=', 'cancelled')], limit=1)
        if not project:
            raise NotFound()
        return project

    def _coop_public_photos(self, project):
        """Главный снимок и лента снимков проекта — ключами для `/img/`."""
        keys = ['main'] if project.image_1920 else []
        media = request.env['coop.media'].sudo().search([
            ('res_model', '=', 'coop.project'), ('res_id', '=', project.id),
            ('kind', '=', 'photo')], order='sequence, id')
        keys += [str(m.id) for m in media if m.image_1920]
        return keys

    def _coop_public_needs(self, project):
        """Потребности по видам — разделами, как на странице проекта."""
        total = project.required_total or 0.0

        def share(price):
            return ('%.1f' % (price / total * 100)).replace('.', ',') if total else ''

        groups = []
        for title, needs in (
                (_('Необходимые материальные ресурсы'), project.need_material_ids),
                (_('Необходимые трудовые ресурсы'), project.need_labour_ids),
                (_('Необходимые финансовые ресурсы'), project.need_financial_ids)):
            rows = [{'name': n.name, 'price': _money(n.price, cents=True),
                     'share': share(n.price), 'closed': n.state == 'closed'}
                    for n in needs]
            if rows:
                groups.append({'title': title, 'rows': rows})
        # Нематериальные — своим модулем (`coop_intangibles`), если стоит.
        if 'need_intangible_all_ids' in project._fields:
            rows = [{'name': n.intangible_id.name or n.note or '',
                     'price': _money(n.price, cents=True),
                     'share': share(n.price), 'closed': n.state == 'closed'}
                    for n in project.need_intangible_all_ids
                    if n.state in ('open', 'closed')]
            if rows:
                groups.insert(2, {'title': _('Необходимые нематериальные ресурсы'),
                                  'rows': rows})
        return groups

    def _coop_public_news(self, project):
        """Лента проекта: сообщения, не внутренние заметки."""
        comment = request.env.ref('mail.mt_comment')
        messages = request.env['mail.message'].sudo().search([
            ('model', '=', 'coop.project'), ('res_id', '=', project.id),
            ('message_type', '=', 'comment'), ('subtype_id', '=', comment.id),
            ('body', '!=', False)], order='date desc, id desc', limit=5)
        return [{'author': m.author_id.name or '',
                 'initials': _initials(m.author_id.name),
                 'date': _day(m.date.date()), 'body': m.body}
                for m in messages if not m.is_internal]

    def _coop_public_tasks(self, project):
        tasks = project.project_id.sudo().task_ids.filtered(
            lambda t: not t.is_closed)[:8] if project.project_id else []
        return [{'name': t.name,
                 'note': _('в работе') if t.user_ids else _('ищем исполнителя')}
                for t in tasks]

    @http.route('/p/<string:slug>', type='http', auth='public',
                website=True, sitemap=False)
    def coop_project_public(self, slug, **kw):
        project = self._coop_public_project(slug)
        user = request.env.user
        # Участнику платформы витрина не нужна — у него есть настоящая
        # страница проекта со всеми вкладками (владелец 01.12.2026).
        if user._is_internal():
            return request.redirect('/odoo/projects/%s' % project.id)
        partner = project.partner_id
        guest = user._is_public()
        join_url = '/p/%s/join' % slug
        readiness = project.readiness or 0
        threshold = project.funding_threshold if project.funding_rule == 'threshold' else 0
        rule = RULE_TEXT.get(project.funding_rule, '')
        if '%s' in rule:
            rule = rule % project.funding_threshold
        category = ' · '.join(filter(None, [
            dict(project._fields['kind'].selection).get(project.kind),
            project.category_id.name, project.subcategory_id.name]))
        photos = ['/p/%s/img/%s' % (slug, key) for key in self._coop_public_photos(project)]
        # Подзаголовок часто — первый абзац описания; дважды подряд один
        # и тот же текст на первом экране и в «О проекте» читается как сбой.
        about = project.description
        if about and project.summary and                 html2plaintext(about).strip() == project.summary.strip():
            about = False
        values = {
            'project': project,
            'about': about,
            'title': project.name,
            'state_label': dict(STATES).get(project.state, ''),
            'category': category,
            'photos': photos,
            'collected': _money(project.contribution_total),
            'required': _money(project.required_total),
            'readiness': readiness,
            'bar': min(readiness, 100),
            'threshold': threshold,
            'deadline': _day(project.date_deadline) if project.state == 'gathering' else '',
            'days_left': project.days_left if project.state == 'gathering' else 0,
            'rule': rule,
            'needs': self._coop_public_needs(project),
            'share_label': SHARE_LABEL.get(project.kind, ''),
            'tasks': self._coop_public_tasks(project),
            'news': self._coop_public_news(project),
            'kind_text': KIND_TEXT.get(project.kind, ''),
            'initiator': {
                'name': partner.name or '',
                'initials': _initials(partner.name),
                'city': partner.city or '',
                'verified': bool(partner.coop_verified) if 'coop_verified' in partner._fields else False,
                'trust': partner.coop_trust or 0,
                'deals': partner.coop_deals_done or 0,
                'projects': request.env['coop.project'].sudo().search_count(
                    [('partner_id', '=', partner.id), ('state', '!=', 'cancelled')]),
            },
            'guest': guest,
            'join_url': join_url if not guest else '/web/login?redirect=%s' % join_url,
            'signup_url': '/web/signup?redirect=%s' % join_url,
            'login_url': '/web/login?redirect=/p/%s' % slug,
            'public_url': request.httprequest.url_root.rstrip('/') + '/p/' + slug,
            'can_join': project.state in ('gathering', 'running'),
        }
        return request.render('coop_website.coop_project_public', values)

    @http.route('/p/<string:slug>/img/<string:key>', type='http',
                auth='public', sitemap=False)
    def coop_project_public_img(self, slug, key, **kw):
        project = self._coop_public_project(slug)
        if key == 'main':
            record, field = project, 'image_1920'
        elif key.isdigit():
            record = request.env['coop.media'].sudo().browse(int(key)).exists()
            if not record or record.res_model != 'coop.project' \
                    or record.res_id != project.id or record.kind != 'photo':
                raise NotFound()
            field = 'image_1920'
        else:
            raise NotFound()
        return request.env['ir.binary']._get_image_stream_from(
            record, field, width=int(kw.get('w', 0) or 0)).get_response()

    @http.route('/p/<string:slug>/join', type='http', auth='user', sitemap=False)
    def coop_project_public_join(self, slug, **kw):
        """После входа — в проект, сразу с окном участия."""
        project = self._coop_public_project(slug)
        if request.env.user._is_internal():
            return request.redirect(
                '/odoo/projects/%s/action-coop_projects.action_coop_project_public_join'
                % project.id)
        return request.redirect('/p/%s' % slug)
