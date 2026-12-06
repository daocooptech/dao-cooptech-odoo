# -*- coding: utf-8 -*-
import logging

from odoo import api, models

from ..data import rubrics
from ..data import load_registries
from ..data import load_project_updates
from ..data import load_project_work
from ..data import load_work_cards
from ..data import load_market_mix
from ..data import load_deal_specs
from ..data import load_task_tokens
from ..data import load_token_sale
from ..data import load_token_history
from ..data import load_project_follows
from ..data import load_wall_posts
from ..data import load_wall_media
from ..data import load_wall_comments
from ..data import load_wall_polls
from ..data import load_trade
from ..data import load_crypto
from ..data import load_mining
from ..data import load_barter
from ..data import load_markets
from ..data import load_farm
from ..data import load_courses
from ..data import load_resource_terms
from ..data import load_documents_more
from ..data import load_favorites
from ..data import load_co_owners
from ..data import load_cart
from ..data import load_project_interest
from ..data import load_okved
from ..data import load_accounts
from ..data import load_vat
from ..data import load_social_dates
from ..data import load_staff
from ..data import load_crm
from ..data import load_mrp
from ..data import load_sales
from ..data import load_showcase_stock
from ..data import load_showcase_timesheets
from ..data import load_showcase_events
from ..data import load_showcase_crm
from ..data import load_showcase_shares
from ..data import load_showcase_listings
from ..data import load_showcase_trust
from ..data import load_org_notes
from ..data import load_deal_leads
from ..data import load_deal_activities
from ..data import load_requisites
from ..data import (emblems, load_attributes, load_biography, load_bounty,
                    load_cessions,
                    load_tokens,
                    load_intangibles,
                    load_faces,
                    load_communities,
                    load_deals,
                    load_examples, load_memberships, load_messages,
                    load_join_terms, load_public_docs, load_org_profiles, load_orgs, load_people, load_projects,
                    load_auctions,
                    load_events,
                    load_groupbuy,
                    load_programs,
                    load_promotions,
                    load_reference, load_residency, load_resources, load_sections,
                    load_skills,
                    load_project_needs, load_project_tasks,
                    load_intangible_needs, load_rights_history, load_project_deals,
                    load_photos,
                    load_media_gallery,
                    load_documents,
                    load_notifications,
                    load_spread,
                    load_descriptions,
                    load_vacancies, load_verification, load_wallets, load_share_kinds,
                    load_warehouses)


_logger = logging.getLogger(__name__)


def _resource_tree_built(env):
    """Девять разделов ресурсов уже стоят: прежних названий нет, новые есть.

    Судим по самим рубрикам, а не по пометке: если загрузчик снова заведёт
    рубрику по старой карте, дерево станет «не построенным» и перестройка
    пройдёт ещё раз.
    """
    from odoo.addons.coop_resources.models import coop_resource_tree as tree
    names = set(env['coop.resource.category'].sudo().search([]).mapped('name'))
    old = ({o for o, n, _parent in tree.RENAMES if o != n}
           | {o for o, n in tree.RENAMES_398 if o != n})
    new = ({n for n, _parent, _copy in tree.NEW}
           | {path[-1] for path in tree.TREE_398})
    stale, missing = old & names, new - names
    if stale or missing:
        _logger.info('Дерево ресурсов не построено: прежние %s, нет %s',
                     sorted(stale), sorted(missing))
    return not (stale or missing)


class CoopDemoLoader(models.AbstractModel):
    """Точка входа для наполнения каталогов из макета.

    Абстрактная модель, а не хук установки: хук выполняется только при
    установке, а данные каталогов нужно перезаливать и при обновлении
    модуля — иначе изменения в макете не доезжают до стенда, пока кто-то
    не пересоберёт базу с нуля.
    """
    _name = 'coop.demo.loader'
    _description = 'Загрузчик данных из макета'

    @api.model
    def load_all(self):
        # Без журнала изменений полей: синхронизация с макетом переписывает
        # владельца и состояние по исходнику, шаги ниже меняют их обратно,
        # и каждая выкатка оставляла в истории записей ~700 сообщений
        # «X → Y» (стенд 07.10.2026). Записи о создании и посты остаются.
        # Проверка ИНН по стране: участникам безопасных сделок выданы
        # российские ИНН, а наполнение переселяет часть людей и филиалов за
        # рубеж — формат той страны российский ИНН не пропускает.
        self = self.with_context(mail_notrack=True, no_vat_validation=True)
        # Порядок важен: справочник специализаций общий, и каталоги на
        # него ссылаются. Строить его внутри каждого загрузчика значит
        # получить два дерева, которые разойдутся при первой же правке.
        _categories, specializations = load_reference.load_specializations(self.env)
        load_people.load_people(self.env, specializations)
        # Один раздатчик знаков на весь прогон: иначе каталог и
        # заполненные карточки разберут одни и те же файлы дважды.
        marks = emblems.MarkAllocator()
        load_orgs.merge_duplicate_orgs(self.env)
        load_orgs.load_organizations(self.env, specializations, marks)
        # Всем организациям — разные названия (владелец 28.09.2026):
        # сразу, чтобы загрузчики ниже искали организации по уже
        # однозначным названиям.
        load_orgs.unique_org_names(self.env)
        load_org_profiles.fill_specializations(self.env)
        load_orgs.repair_empty_logos(self.env)
        load_org_profiles.load_org_profiles(self.env, specializations, marks)
        load_org_profiles.fill_org_contacts(self.env)
        # Условия вступления кооперативов (задача 445): документы, взносы,
        # закрытый набор, нет устава.
        load_public_docs.forms_by_prefix(self.env)
        load_join_terms.load_join_terms(self.env)
        load_public_docs.load_charters(self.env)
        # Состав организаций — до каталогов: правила доступа смотрят на
        # полномочия в членстве, и объявления организаций должны попадать
        # к людям, которым эта организация поручила публикации.
        load_memberships.load_memberships(self.env)
        # Ресурсы последними: им нужны владельцы, а владельцы — это
        # люди и организации, загруженные выше.
        load_resources.load_resources(self.env)
        load_skills.load_skills(self.env)
        load_projects.load_projects(self.env)
        load_vacancies.load_vacancies(self.env)
        # Сообщества после каталогов: часть из них привязана к проектам,
        # а состав набирается из уже загруженных людей.
        load_communities.load_communities(self.env)
        # Характеристики после ресурсов: значения проставляются уже
        # заведённым объявлениям, и рубрики к этому моменту есть.
        # Рубрики ничьим объявлениям (хвост 483): набор висит на рубрике.
        from ..data import load_483_tail
        load_483_tail.load_rubrics(self.env)
        load_attributes.load_attributes(self.env)
        # Биография после людей и членства: заполняется тем, кто уже
        # состоит на платформе.
        load_biography.load_biography(self.env)
        load_biography.age_listings(self.env)
        load_biography.add_followers(self.env)
        # Лица: раздача и перестановка по полу одним проходом — двумя
        # они перебирали снимок заново на каждой выкатке.
        # Имена — до лиц: снимок раздаётся по отчеству.
        load_people.repair_names(self.env)
        load_faces.ensure_faces(self.env)
        # Последним: дополняет то, чего не досталось витринной
        # странице при обычной раздаче.
        load_biography.enrich_showcase(self.env)
        # Образование — к справочнику заведений: записи заводились
        # свободной строкой, а показывать надо сокращение.
        load_biography.link_education(self.env)
        # Связи организаций — после членства: полка «Связанные
        # организации» на карточке иначе пуста у всех.
        load_orgs.link_organizations(self.env)
        # Услуги организациям: полка «Услуги» на карточке иначе не
        # появляется ни у одной.
        load_orgs.give_services(self.env)
        # Учётные записи участникам — после каталога людей и членства:
        # записи заводятся тем, кто уже состоит в организации или имеет
        # специализацию, а до загрузки каталогов таких попросту нет.
        #
        # Без этого шага вторая сторона любого взаимодействия не может
        # действовать: у сделки некому подтвердить акт, у вакансии —
        # ответить на отклик, у торга — перебить ставку.
        load_accounts.load_accounts(self.env)
        # Задачи и токены последними: исполнителей берём из уже
        # загруженного каталога людей.
        # Ступени верификации — после каталогов: загрузчик снимает с
        # публикации то, что по правилам разместить нельзя, и для этого
        # каталоги уже должны быть.
        load_verification.load_verification(self.env)
        # Сделки последними: у них предметом стоят записи каталогов, а
        # сторонами — участники со ступенями, и всё это должно уже быть.
        load_deals.load_deals(self.env)
        # Витрина уступок сразу за сделками и до кошельков: она возвращает
        # части завершённых сделок отсрочку по последнему платежу, а
        # сальдо по контрагентам считается как раз из платежей. Иначе
        # кошельки посчитались бы по данным, которые через шаг изменятся.
        if 'coop.cession' in self.env:
            load_cessions.load_cessions(self.env)
        # Биржа токенов после сделок и уступок: выпуски заводятся на
        # опубликованные объявления, а доли начисляются по уже принятым
        # вкладам в проекты — и то и другое к этому моменту уже есть.
        if 'coop.token.claim' in self.env:
            load_tokens.load_tokens(self.env)
        # «Поставки» — эскроу по первичным сделкам; загрузчик был, а вызова не было.
        load_tokens.load_escrow(self.env)
        # Реестр НМА и заявки ЦФА — после проектов и токенов: активы
        # вносятся вкладом в проекты и получают доли по той же формуле,
        # что труд и техника, а значит механика долей должна уже работать.
        if 'coop.intangible' in self.env:
            load_intangibles.load_intangibles(self.env)
        # Продвижение — после объявлений и токенов: место занимается под
        # объявление и оплачивается токенами платформы.
        if 'coop.promotion' in self.env:
            load_promotions.load_promotions(self.env)
        # Целевые программы — после организаций и людей: организатор
        # программы всегда кооператив, участники — живые люди.
        if 'coop.program' in self.env:
            load_programs.load_programs(self.env)
        # Совместные закупки — после организаций: организатор всегда
        # кооператив, заказчики — участники.
        if 'coop.groupbuy' in self.env:
            load_groupbuy.load_groupbuy(self.env)
        # События — после сообществ: часть событий проводят они.
        if 'coop.event' in self.env:
            load_events.load_events(self.env)
        # Потребности — после сделок и до задач: они объявляются на
        # этапе сбора, и предложения на них становятся вкладами.
        if 'coop.resource' in self.env:
            load_project_needs.load_project_needs(self.env)
            # Разброс по всем четырём видам — после общего наполнения:
            # тот шаг заводит первую потребность проекта, этот доводит
            # число потребностей до правдоподобного и закрывает виды
            # (труд и деньги), которых не бывает у первого шага.
            load_project_needs.diversify_project_needs(self.env)
            load_project_needs.link_offers_to_resources(self.env)
            load_project_needs.set_ownership_kinds(self.env)
            load_project_needs.fill_offer_notes(self.env)
            if 'coop.resource.transfer' in self.env:
                load_rights_history.load_rights_history(self.env)
        # Потребности в нематериальном — после активов и проектов:
        # просить можно только то, что у кого-то уже есть.
        if 'coop.intangible' in self.env:
            load_intangible_needs.load_intangible_needs(self.env)
        # Аналитика проекта (№ 395): контракты проектов и вклады последних
        # недель — после сделок и вкладов, которые они читают.
        if 'coop.deal' in self.env:
            load_project_deals.load_project_deals(self.env)
        load_project_deals.spread_recent_money(self.env)
        load_project_deals.link_cfa_to_projects(self.env)
        load_project_deals.place_project_cfa(self.env)
        # Задачи проектов — после того, как сборы вкладов обзавелись
        # проектами в управлении: задача заводится в управляемом проекте,
        # а исполнители берутся из вкладчиков сбора.
        if 'project.task' in self.env:
            load_project_tasks.load_project_tasks(self.env)
            # Управление проектами как в работающей организации (решение
            # 452, этап 3): закрытые задачи, сроки 2026, подзадачи,
            # зависимости, часы, вложения и проекты без сбора.
            load_project_work.load_project_work(self.env)
            # Карточки сбора рабочим проектам (№ 455, кусок 3): страница
            # проекта в управлении берёт заявки и аналитику с карточки.
            load_work_cards.load_work_cards(self.env)
            load_work_cards.align_economic_forms(self.env)
            load_work_cards.fill_late_forms(self.env)
            # Состояния однобокого наполнения (замечание 11.10): задачи
            # проектов, биржа токенов, DEX, бартер.
            # История торгов токенов — свечам нужны месяцы сделок.
            # Оценка задач в токенах и начисления исполнителям (№ 485).
            load_task_tokens.load_task_tokens(self.env)
            load_token_history.load_token_history(self.env)
            load_market_mix.load_market_mix(self.env)
            # Продажа токенов за рубли (решение 715) — после начислений:
            # продают то, что уже на руках.
            load_token_sale.load_token_sale(self.env)
        # Склады и биржа мощностей — после сделок: сданное другим место
        # склад считает по действующим договорённостям, а не по
        # введённому числу, и договорённости для этого должны уже быть.
        if 'coop.warehouse' in self.env:
            load_warehouses.load_warehouses(self.env)
        # Аукционы — после ресурсов: лот часто ссылается на объявление.
        if 'coop.auction' in self.env:
            load_auctions.load_auctions(self.env)
        # Спецификация и график платежей у сделок, прошедших согласование
        # мимо кнопки (замечание 11.10), — когда все, кто заводит сделки,
        # уже отработали, и до кошельков: сальдо считается из платежей.
        load_deal_specs.load_deal_specs(self.env)
        load_deal_specs.tidy_payment_schedules(self.env)
        # Кошельки последними: состав вкладок зависит от членства, а
        # сальдо по контрагентам считается из платежей по сделкам.
        load_wallets.load_wallets(self.env)
        load_wallets.repair_addresses(self.env)
        load_wallets.repair_tx_hashes(self.env)
        load_wallets.rename_entry_moves(self.env)
        # История кошелька главного участника витрины — до двухсот
        # движений (владелец 27.09.2026); после сделок: часть движений —
        # расчёты по его настоящим сделкам.
        load_wallets.fill_main_history(self.env)
        # История кошельков его организаций за год (владелец 19.10.2026:
        # «полноценный пример аналитики») — тоже после сделок.
        load_wallets.fill_org_history(self.env)
        # Виды пая в портфеле (решение 512).
        load_share_kinds.load_share_kinds(self.env)
        # Договор и способ выплаты у вакансий кооперативов (решение 425) —
        # когда все вакансии, из каталога и из потребностей проектов, уже
        # заведены.
        load_vacancies.spread_contracts(self.env)
        # Вид кооператива у ПО и паевые счета вне кооперативов (СНТ снято
        # с кооперативных 27.09.2026) — после кошельков, где счета заводятся.
        load_orgs.spread_cooperative_kinds(self.env)
        load_orgs.drop_non_coop_shares(self.env)
        # Резидентство участников — с разбросом (решения 118, 414): без
        # него вкладка «Как рассчитаться» в каждой сделке одинакова.
        load_residency.load_residency(self.env)
        # Международные сделки (решения 392, 410) — после организаций и
        # операторов ЦФА: российская сторона — организация участника.
        if 'coop.trade.contract' in self.env:
            load_trade.load_trade(self.env)
            load_trade.repair_trade_names(self.env)
            load_trade.repair_trade_dates(self.env)
            load_trade.repair_trade_ledger(self.env)
        if 'coop.crypto.offer' in self.env:
            load_crypto.load_crypto(self.env)
        if 'coop.miner' in self.env:
            load_mining.load_mining(self.env)
            load_mining.repair_mining_titles(self.env)
        if 'coop.barter.offer' in self.env:
            load_barter.load_barter(self.env)
            load_barter.top_up_exchanges(self.env)
        load_markets.load_market_history(self.env)
        load_farm.load_dex_farm(self.env)
        load_courses.load_courses(self.env)
        load_resource_terms.fill_resource_terms(self.env)
        load_resource_terms.repair_resource_terms(self.env)
        load_resource_terms.fill_term_details(self.env)
        load_resource_terms.fill_term_checks(self.env)
        # Последним — добор примеров по случаям: он смотрит, чего в
        # данных не хватает, и потому должен видеть всё остальное.
        load_examples.load_examples(self.env)
        # «Administrator» — вон из сделок, имя — по решению 126.
        load_people.repair_admin(self.env)
        load_bounty.grant_admin_roles(self.env)
        load_bounty.load_bounty(self.env)
        # Переписки в самом конце: они заводятся вокруг сделок,
        # проектов, сообществ и организаций, и до их появления
        # разговаривать не о чем.
        load_messages.load_messages(self.env)
        # Реестры, пустые на 20: заявки, полномочия, сотрудники, звонки.
        # После переписок — звонки идут по их каналам.
        load_registries.load_registries(self.env)
        # Снимки последними и по всем каталогам разом.
        #
        # Отдельным проходом, а не внутри каждого загрузчика: каталоги
        # наполнялись в разное время и разными людьми, и часть из них
        # снимок не ставила вовсе — сделки, аукционы, реестр НМА,
        # складчина. Владелец 15 сентября 2026: «во всех каталогах
        # должны быть картинки». Проход идёт по тем записям, у которых
        # снимка нет, и потому безвреден при повторном запуске.
        # Отчёты о ходе — после задач и сборов: состояние отчёта
        # выводится из положения проекта, и положение к этому моменту
        # должно быть окончательным.
        if 'project.update' in self.env:
            load_project_updates.load_project_updates(self.env)
            load_project_updates.densify(self.env)
            load_project_updates.repair_authors(self.env)
            load_project_updates.load_management_updates(self.env)
        # Подписки на проекты — после отчётов о ходе: главного участника
        # витрины подписываем на проекты, где новости уже есть.
        load_project_follows.load_project_follows(self.env)
        # Записи на стенах людей и организаций — для их лент подписок
        # (решение 65); подписки на людей к этому моменту уже есть.
        load_wall_posts.load_wall_posts(self.env)
        # Записи с видео, звуком, документом и фото на стене витрины.
        load_wall_media.load_wall_media(self.env)
        # Комментарии к записям стен (решение 404) — после самих записей.
        if 'coop.wall.comment' in self.env:
            load_wall_comments.load_wall_comments(self.env)
            load_wall_comments.load_wall_likes(self.env)
            load_wall_comments.load_wall_reposts(self.env)
            load_wall_comments.load_wall_thanks(self.env)
            load_wall_comments.load_wall_thanks_tokens(self.env)
            load_wall_comments.repair_thanks_hashes(self.env)
            load_wall_comments.load_thanks_sbp_links(self.env)
            load_wall_comments.load_wall_stars(self.env)
        # Опросы и отложенные записи (решение 410) — после записей стен:
        # дата опроса ставится позже последней записи на той же стене.
        if 'coop.wall.poll' in self.env:
            load_wall_polls.load_wall_polls(self.env)
            load_wall_polls.load_wall_scheduled(self.env)
        # Суммы проектов — до всего остального, что на них смотрит:
        # готовность, доли и вехи считаются от «нужно».
        load_projects.repair_scales(self.env)
        # Вехи — после сумм: их названия содержат сами суммы.
        if 'project.milestone' in self.env:
            self.env['coop.project'].sudo().backfill_milestones()
        # Вид деятельности организаций — по названию и правовой форме.
        if 'coop.okved' in self.env:
            load_okved.load_okved(self.env)
        # Рубрики — до снимков: и то и другое выводится из названия, но
        # рубрика ещё и решает, в какой полке запись окажется.
        self._load_rubrics()
        # Выравнивание полок на страницах людей — до снимков: оно заводит
        # личные потребности, и снимок им нужен такой же, как всем.
        load_memberships.trim_memberships(self.env)
        load_spread.spread_all(self.env)
        # Кооперативные участки потребительских обществ (решение 428) — после
        # резидентства и после чистки членств: участок «Шанхай» ставит своим
        # пайщикам проживание, а чистка убрала бы его новые членства.
        load_sections.load_sections(self.env)
        # Город — до снимков и по всем участникам разом. Город карточки
        # ресурса, права и объявления берётся у хозяина, а не у записи:
        # у нематериальных прав это прямо `related='owner_id.city'`.
        # Шесть прав из пятисот двадцати стояли в каталоге без места
        # именно поэтому — чинить надо было не каталог, а карточку
        # правообладателя.
        load_people.ensure_cities(self.env)
        load_people.ensure_phones(self.env)
        # Снимки — последним шагом и одним проходом по всем каталогам:
        # раздача только в пустые поля оставляла записи с тем, что им
        # досталось при первом прогоне, и правка правила до них не
        # доезжала никогда.
        load_photos.ensure_photos(self.env)
        # Ленты фото под главным снимком — после главных снимков: подбор
        # идёт от предмета на главном (задача 444).
        load_media_gallery.load_media_gallery(self.env)
        # Извещения — самым последним: они порождаются из того, что уже
        # произошло, и до того, как события заведены, порождать их не из
        # чего (решение 375).
        load_documents.load_documents(self.env)
        # Документы как у облачных дисков (разбор 25.09.2026): PDF вместо
        # текста, редакции, журнал, ссылки, корзина, избранное.
        if 'coop.document.version' in self.env:
            load_documents_more.pdf_documents(self.env)
            load_documents_more.enrich_documents(self.env)
            load_documents_more.repair_document_logs(self.env)
        load_notifications.load_notifications(self.env)
        # Знаки организаций — тем же порядком: набор эмблем чистили от
        # того, что знаком не было, и у карточек это осталось стоять.
        load_photos.ensure_marks(self.env)
        # Избранное (решение 408) — после всех каталогов: отмечать можно
        # только то, что уже заведено.
        load_favorites.load_favorites(self.env)
        # Совместные ресурсы (решение 529) — после сделок: снимок долей
        # ложится на уже заведённые сделки по этим ресурсам.
        load_co_owners.load_co_owners(self.env)
        load_co_owners.load_co_owned_deals(self.env)
        # Корзины и заказы из них (решение 527).
        load_cart.load_cart(self.env)
        # Интерес к проектам по регионам и городам (решение 530).
        load_project_interest.load_project_interest(self.env)
        # И ещё раз в самом конце: если какой-то загрузчик по пути завёл
        # организацию-тёзку, она получит своё название тем же правилом.
        load_orgs.unique_org_names(self.env)
        # Режимы НДС и счета по сделкам (решение 449) — последними: счёт
        # заводит организации компанию учёта, и её название должно быть
        # уже окончательным.
        # Ответственные (решение 450) — до счетов: выставляет счёт и видит
        # бухгалтерию тот, у кого полномочие, а не загрузчик сверху.
        load_staff.load_staff(self.env)
        if 'coop.vat.regime' in self.env:
            load_vat.load_vat_regimes(self.env)
            load_vat.load_tax_systems(self.env)
            load_vat.load_companies(self.env)
            load_vat.load_invoices(self.env)
        # Реквизиты для документов (задача 297) — после компаний учёта:
        # руководителя и ID ЭДО получает уже заведённая компания.
        load_requisites.load_requisites(self.env)
        # Покупатель-организация вместо человека и данные счёта для УПД
        # (задача 298) — после реквизитов; затем архив выданных УПД.
        if 'coop.vat.regime' in self.env:
            load_vat.orgs_as_buyers(self.env)
            self.env['account.move']._coop_fill_upd_data()
            self.env['account.move']._coop_archive_upd_xml()
        # Лиды CRM (решение 450) — последними: их ведут держатели «Сделок»,
        # которым компании учёта и отделы продаж выданы шагами выше.
        load_crm.load_crm(self.env)
        # Производство организаций и техпроцесс на карточках (решение 630) —
        # тоже после компаний учёта: спецификации и выпуски живут в них.
        load_mrp.load_mrp(self.env)
        # Заказы продаж и закупок (решение 655, задача 431) — после
        # производства: строки берут объявления организаций, а пустые
        # разделы Odoo иначе показывают свой латинский образец.
        load_sales.load_sales(self.env)
        load_sales.load_showcase_sales(self.env)
        load_showcase_stock.load_showcase_stock(self.env)
        load_showcase_timesheets.load_showcase_timesheets(self.env)
        load_showcase_events.load_showcase_events(self.env)
        load_showcase_crm.load_showcase_crm(self.env)
        load_showcase_shares.load_showcase_shares(self.env)
        load_sales.load_purchases(self.env)
        # Общие заметки организаций (решение 655, задача 428).
        load_org_notes.load_org_notes(self.env)
        # Обращения людей (решение 451) — откликами на объявления, когда
        # у организаций уже есть держатели «Сделок», чтобы отвечать.
        load_deal_leads.load_deal_leads(self.env)
        # Просмотры и избранное объявлений (задача 494, кусок 5б) — после
        # обращений: воронка «Аналитики → Объявления».
        load_showcase_listings.load_showcase_listings(self.env)
        # Отзывы витрины для «Доверия» (задача 494).
        load_showcase_trust.load_showcase_trust(self.env)
        # Ответственные сторон и дела по сделкам (решение 450) — после
        # обращений: дела ставятся и по ним.
        load_deal_activities.load_deal_activities(self.env)
        # Даты дружбы и подписок — последними: их заводят шаги выше, и
        # дата каждой выводится из номера записи.
        load_social_dates.spread_social_dates(self.env)
        # Описания объявлений (владелец 27.10.2026) — после городов,
        # названий и проектов: текст собирается из того, что уже есть в записи.
        load_descriptions.words_from_links(self.env)
        load_descriptions.fill_resource_descriptions(self.env)
        # Девять разделов материальных ресурсов (задача 396) — последним
        # шагом: загрузчики выше заводят категории по прежним названиям,
        # перестройка переименует их и сольёт дубли. Идемпотентна.
        from odoo.addons.coop_resources.models.coop_resource_tree import (
            rebuild_category_tree)
        # Только пока дерево не построено: на построенном перестройка
        # заново раскладывала ресурсы по своим словам, а `tidy_names`
        # (задача 406, ниже и окончательно) возвращал их по своим — ~60
        # ресурсов туда-обратно в каждую выкатку (16.11.2026).
        if not _resource_tree_built(self.env):
            rebuild_category_tree(self.env)
        # Земля и гаражи (задача 398): после перестройки — рубрики уже на месте.
        from ..data import load_land_garage
        load_land_garage.load_land_garage(self.env)
        # Пустые листья дерева (задача 399).
        from ..data import load_empty_leaves
        load_empty_leaves.load_empty_leaves(self.env)
        # И ещё раз: на новой базе дерево построено только сейчас.
        load_483_tail.load_rubrics(self.env)
        # Характеристики по веткам дерева (задача 399).
        from ..data import load_branch_attributes
        load_branch_attributes.load_branch_attributes(self.env)
        # Свои поля у каждого каталога по Авито и YouDo, дерево глубже
        # (задача 483) — поверх наборов 399.
        from ..data import load_483
        load_483.load_483(self.env)
        # Прибыль проектов по долям (задача 387): после проектов, вкладов и
        # кошельков — делится то, что уже заведено.
        from ..data import load_profits
        load_profits.load_profits(self.env)
        # Названия без городов и рубрики по смыслу (задача 406) — последним:
        # добор выше различает копии городом, здесь город уходит из
        # названия, а копии различаются содержанием.
        from ..data import tidy_names
        tidy_names.tidy_all(self.env)
        # Условия вакансий (483) — после имён: «на неполный день» из
        # названия задаёт занятость и график.
        # Услуги организаций (хвост 483) — до полей по профессии.
        load_483_tail.load_services(self.env)
        from ..data import tidy_catalogs
        tidy_catalogs.fix_services(self.env)
        from ..data import load_483_work
        load_483_work.load_483_work(self.env)
        # Единицы, опт, занятость в названии — последними.
        load_483_tail.load_tail(self.env)
        # Готовность без перебора в десятки раз — после цен и вкладов.
        from ..data import fit_readiness
        fit_readiness.fit_readiness(self.env)
        # Решение 676: вклад в кооперативный проект — только член.
        # Загрузчики заводят вклады от кого придётся; вкладчиков-нечленов
        # принимаем в члены с датой до первого вклада.
        self.env['coop.project']._coop_admit_contributors()
        return True

    def _load_rubrics(self):
        """Проставить рубрику тем, у кого её нет.

        Отдельным проходом, а не внутри загрузчика потребностей: тот
        пропускает проекты, у которых потребности уже есть, и до старых
        записей никогда не доходит. Владелец увидел это на витрине —
        в полке «Другое» лежала треть каталога.
        """
        # Двойники — до наполнения: иначе часть записей уедет в рубрику,
        # которую через шаг удалим.
        merged = rubrics.merge_duplicate_categories(self.env)
        if merged:
            _logger.info('Рубрики: сведено двойников %s', merged)
        placed, missed = rubrics.fill_resources(self.env)
        if placed or missed:
            _logger.info('Ресурсы: рубрика проставлена %s, не выведена %s',
                         placed, missed)
        placed, missed = rubrics.fill_vacancies(self.env)
        if placed or missed:
            _logger.info('Вакансии: специализация проставлена %s, '
                         'не выведена %s', placed, missed)

