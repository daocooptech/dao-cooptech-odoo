# -*- coding: utf-8 -*-
"""Участие в проекте — направления интересных проектов (решение 530).

Владелец 06.12.2026: под географией — галочки направлений, те же темы,
что в каталоге проектов; ничего не отмечено — интересны все направления.
Темы живут в «Проектах», поэтому поле — здесь, а не в «Ресурсах».
"""
from odoo import fields, models

from .coop_resource import OPEN_FOR_NEEDS


class CoopResourceTerm(models.Model):
    _inherit = 'coop.resource.term'

    interest_category_ids = fields.Many2many(
        'coop.project.category', 'coop_resource_term_project_category_rel',
        'term_id', 'category_id', string='Направления проектов',
        domain=[('parent_id', '=', False)])

    def _coop_directions_text(self):
        names = self.interest_category_ids.mapped('name')
        if not names:
            return super()._coop_directions_text()
        # «ИТ» — аббревиатура, строчной её не делаем.
        return ', '.join(n if n[1:2].isupper() else n[:1].lower() + n[1:] for n in names)


    def _coop_fits_project(self, project):
        """Подходит ли проект по отмеченным месту и темам (решение 530):
        ничего не отмечено — подходит любой."""
        self.ensure_one()
        if self.interest_category_ids:
            theme = project.category_id.parent_id or project.category_id
            if theme not in self.interest_category_ids:
                return False
        if not (self.interest_region_ids or self.interest_city_ids):
            return True
        if not project.city:
            return False
        region = self.env['coop.city']._coop_region_of(project.city)
        return bool(region & self.interest_region_ids) or \
            project.city in self.interest_city_ids.mapped('name')


# Сколько показываем в блоке: дальше его не читают.
SHOWN = 12


def _open_needs(env, domain):
    """Открытые потребности идущих проектов: в каталоге, не закрыты принятой заявкой."""
    return env['coop.resource'].sudo().search([
        ('project_id', '!=', False), ('listing_type', '=', 'request'),
        ('state', '=', 'published'), ('need_accepted_id', '=', False),
        ('project_id.state', 'in', OPEN_FOR_NEEDS)] + domain)


class CoopProject(models.Model):
    _inherit = 'coop.project'

    # Решение 530, уточнение владельца 07.12.2026: проекту предлагаются
    # ресурсы и навыки, подобранные под его открытые потребности, — ресурс
    # той же рубрики, чей владелец готов к участию и отметил место и тему
    # проекта; навык или услуга той же специализации, что трудовая
    # потребность. Тот же подбор — в «Управлении проектом».
    coop_offered_resource_ids = fields.Many2many(
        'coop.resource', string='Предлагают ресурсы к участию',
        compute='_compute_coop_offered')
    coop_offered_skill_ids = fields.Many2many(
        'coop.skill.offer', string='Предлагают навыки и услуги',
        compute='_compute_coop_offered')
    coop_offered_count = fields.Integer(compute='_compute_coop_offered')
    coop_offered_skill_count = fields.Integer(compute='_compute_coop_offered')

    def _compute_coop_offered(self):
        Term = self.env['coop.resource.term']
        Offer = self.env['coop.skill.offer']
        for project in self:
            needs = _open_needs(self.env, [('project_id', '=', project.id)]) \
                if project.id and project.state in OPEN_FOR_NEEDS else self.env['coop.resource']
            things = needs.filtered(lambda n: n.resource_type != 'labour')
            specs = needs.filtered(lambda n: n.resource_type == 'labour').need_specialization_id
            terms = Term.browse()
            if things.category_id:
                terms = Term.search([
                    ('code', '=', 'project'),
                    ('resource_id.state', '=', 'published'),
                    ('resource_id.listing_type', '=', 'offer'),
                    ('resource_id.category_id', 'in', things.category_id.ids),
                    ('resource_id.owner_id', '!=', project.partner_id.id)])
                terms = terms.filtered(lambda t: t._coop_fits_project(project))
                # Сперва отметившие место проекта, потом готовые везде.
                terms = terms.sorted(lambda t: (not (t.interest_city_ids or t.interest_region_ids), -t.id))
            resources = terms.resource_id
            offers = Offer.browse()
            if specs:
                city = (project.city or '').strip().lower()
                offers = Offer.search([
                    ('state', '=', 'published'),
                    ('coop_specialization_id', 'in', specs.ids),
                    ('partner_id', '!=', project.partner_id.id)])
                offers = offers.sorted(lambda o: (
                    (o.city or '').strip().lower() != city, -(o.partner_trust or 0), o.id))
            project.coop_offered_count = len(resources)
            project.coop_offered_resource_ids = resources[:SHOWN]
            project.coop_offered_skill_count = len(offers)
            project.coop_offered_skill_ids = offers[:SHOWN]


class CoopResourceFit(models.Model):
    _inherit = 'coop.resource'

    # На странице ресурса, готового к участию, — проекты, которым он нужен.
    coop_fit_project_ids = fields.Many2many(
        'coop.project', string='Подходящие проекты', compute='_compute_coop_fit_projects')
    coop_fit_project_count = fields.Integer(compute='_compute_coop_fit_projects')

    def _compute_coop_fit_projects(self):
        for resource in self:
            term = resource.term_ids.filtered(lambda t: t.code == 'project')[:1]
            projects = self.env['coop.project']
            if term and resource.listing_type == 'offer' and resource.category_id:
                needs = _open_needs(self.env, [
                    ('category_id', '=', resource.category_id.id),
                    ('project_id.partner_id', '!=', resource.owner_id.id)])
                projects = needs.project_id.filtered(term._coop_fits_project)
            resource.coop_fit_project_count = len(projects)
            resource.coop_fit_project_ids = projects.sorted(lambda p: -p.id)[:SHOWN]


class CoopSkillOfferFit(models.Model):
    _inherit = 'coop.skill.offer'

    # На странице навыка или услуги — проекты, где нужна эта специализация.
    coop_fit_project_ids = fields.Many2many(
        'coop.project', string='Подходящие проекты', compute='_compute_coop_fit_projects')
    coop_fit_project_count = fields.Integer(compute='_compute_coop_fit_projects')

    def _compute_coop_fit_projects(self):
        for offer in self:
            projects = self.env['coop.project']
            if offer.coop_specialization_id:
                needs = _open_needs(self.env, [
                    ('resource_type', '=', 'labour'),
                    ('need_specialization_id', '=', offer.coop_specialization_id.id),
                    ('project_id.partner_id', '!=', offer.partner_id.id)])
                city = (offer.city or '').strip().lower()
                projects = needs.project_id.sorted(lambda p: (
                    (p.city or '').strip().lower() != city, -p.id))
            offer.coop_fit_project_count = len(projects)
            offer.coop_fit_project_ids = projects[:SHOWN]


class ProjectProjectOffered(models.Model):
    _inherit = 'project.project'

    # «Управление проектом» — тот же подбор, что на карточке проекта.
    coop_card_offered_resource_ids = fields.Many2many(
        related='coop_card_id.coop_offered_resource_ids', string='Предлагают ресурсы к участию')
    coop_card_offered_skill_ids = fields.Many2many(
        related='coop_card_id.coop_offered_skill_ids', string='Предлагают навыки и услуги')
    coop_card_offered_count = fields.Integer(related='coop_card_id.coop_offered_count')
    coop_card_offered_skill_count = fields.Integer(related='coop_card_id.coop_offered_skill_count')
