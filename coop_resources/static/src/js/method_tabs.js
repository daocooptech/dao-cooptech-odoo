/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";

const { DateTime } = luxon;

/**
 * «На каких условиях» — способы передачи вкладками.
 *
 * Владелец 27.10.2026: «должно быть как в браузере вкладками (продажа,
 * аренда и тп) и в конце + . там вносятся данные о стоимости, и тд ни
 * каких таблиц». Вкладка — способ из «Способов передачи», внутри —
 * условия этого способа (строка `coop.resource.term`, решение 412, Н5):
 * у продажи цена, у аренды ещё залог и срок, у обмена — что взамен.
 *
 * Ставится на `term_ids`. «+» отмечает способ в `method_ids` и сразу
 * заводит строку условий на странице, не дожидаясь сохранения: иначе
 * вкладка была бы пустой до записи, а продажа без цены не сохраняется.
 * «×» снимает и то и другое.
 */

/**
 * Что спрашивать у каждого способа (решение 629, владелец 27.10.2026:
 * «продумай какие данные нужно вносить во вкладках»). `fields` — поля
 * строки условий: [имя, вид, подпись, доп.]; в доп. — `request` (подпись у
 * спроса), `offer` (только у предложения), `ph`, `options`, `when`.
 * Подписи выборов — как в модели.
 */
const DOCUMENTS = [["none", "без документов"], ["receipt", "чек ККТ"], ["npd", "чек самозанятого"],
                   ["upd", "УПД"], ["act", "накладная или акт"]];
const VAT = [["none", "без НДС"], ["5", "5 %"], ["7", "7 %"], ["10", "10 %"], ["22", "22 %"]];
const REPAIRS = [["owner", "я"], ["project", "проект"]];
const LOSS = [["compensate", "проект возмещает стоимость"], ["own", "вклад переходит в «насовсем»"]];
const OPERATOR = [["no", "без оператора"], ["yes", "с оператором"], ["option", "оператор за доплату"]];
const PAY_EVERY = [["week", "раз в неделю"], ["month", "раз в месяц"], ["quarter", "раз в квартал"]];
const OWNERSHIP = [["now", "сразу"], ["end", "после последнего платежа"]];
const LESSOR = [["self", "я сам"], ["partner", "партнёрская лизинговая компания"]];
const INSURANCE = [["lessee", "лизингополучатель"], ["lessor", "лизингодатель"], ["none", "без страховки"]];
const CONTRIBUTION = [["own", "насовсем в проект"], ["use", "в пользование на срок проекта"]];
const EXPECT = [["share", "долю"], ["product", "часть продукции"], ["costs", "возмещение расходов"]];
const SURCHARGE = [["none", "без доплаты"], ["pay", "готов доплатить"], ["want", "жду доплату"]];
const AREA = [["city", "только мой город"], ["region", "город и область"], ["country", "по всей стране"]];
const FREE_MODE = [["forever", "насовсем"], ["loan", "на время, с возвратом"]];
const FREE_TO = [["any", "любому"], ["org", "организациям"], ["project", "проектам"]];
const RENT_PERIODS = ["час", "сутки", "неделя", "месяц"];
const INCLUDED = ["топливо", "расходники", "доставка"];

const LAYOUT = {
    sale: {
        price: "Цена, ₽", request: "Готов заплатить, ₽", unit: "шт., кг, м³, комплект",
        fields: [
            ["min_qty", "num", "Наименьшая партия", { request: "Сколько нужно" }],
            ["bulk_qty", "num", "Опт от, единиц", { offer: true }],
            ["bulk_price", "money", "Оптовая цена, ₽", { offer: true }],
            // Ступени опта (решение 634): порог и цену ставит продавец; следующая
            // ступень появляется, когда заполнена предыдущая.
            ["bulk2_qty", "num", "Вторая ступень от, единиц", { offer: true,
                when: (t) => t.data.bulk_qty && t.data.bulk_price }],
            ["bulk2_price", "money", "Цена второй ступени, ₽", { offer: true,
                when: (t) => t.data.bulk_qty && t.data.bulk_price }],
            ["bulk3_qty", "num", "Третья ступень от, единиц", { offer: true,
                when: (t) => t.data.bulk2_qty && t.data.bulk2_price }],
            ["bulk3_price", "money", "Цена третьей ступени, ₽", { offer: true,
                when: (t) => t.data.bulk2_qty && t.data.bulk2_price }],
            ["prepay_pct", "int", "Предоплата, %", { request: "Готов внести предоплату, %" }],
            ["warranty", "text", "Гарантия", { offer: true, ph: "Например, 6 месяцев" }],
            ["documents", "seg", "Документы", { request: "Нужны документы",
                options: (w) => (w.isCompany ? DOCUMENTS.filter(([key]) => key !== "none") : DOCUMENTS) }],
            ["vat", "seg", "НДС", { options: VAT, offer: true, when: (t, w) => w.isCompany }],
        ],
        note: "Оплата, доставка",
    },
    rent: {
        price: "Ставка, ₽", request: "Готов платить, ₽", period: true, deposit: true,
        fields: [
            ["min_term", "text", "Наименьший срок", { request: "На какой срок", ph: "Например, 3 дня" }],
            ["max_term", "text", "Наибольший срок", { offer: true, ph: "Например, 2 месяца" }],
            ["operator", "seg", "Оператор", { options: OPERATOR }],
            ["included", "chips", "Входит в цену", { options: INCLUDED }],
            ["available_from", "date", "Свободно с", { request: "Нужно с" }],
            ["long_discount", "text", "Скидка за длинный срок", { offer: true, ph: "От месяца — 15 %" }],
        ],
        note: "Что ещё важно, как вернуть",
    },
    installment: {
        price: "Полная цена, ₽", request: "Готов заплатить всего, ₽", unit: "шт., комплект",
        calc: true,
        fields: [
            ["down_pct", "pct", "Первый взнос, %", { request: "Готов внести сразу, %" }],
            ["months", "int", "Срок, месяцев"],
            ["pay_every", "seg", "Платежи", { options: PAY_EVERY }],
            ["markup_pct", "pct", "Наценка, %", { offer: true, ph: "0 — без наценки" }],
            ["ownership", "seg", "Право собственности переходит", { options: OWNERSHIP }],
        ],
        note: "Что при просрочке",
        hints: [[() => true, "Договор в рассрочку заключён, только если указаны цена, порядок, сроки " +
                 "и размеры платежей (ГК ст. 489) — срок и периодичность обязательны."]],
    },
    leasing: {
        price: "Стоимость предмета, ₽", request: "Готов взять предмет стоимостью до, ₽", calc: true,
        fields: [
            ["down_pct", "pct", "Аванс, %", { request: "Какой аванс готов внести, %" }],
            ["months", "int", "Срок, месяцев"],
            ["markup_pct", "pct", "Удорожание, %", { offer: true }],
            ["buyout", "money", "Выкупная стоимость, ₽"],
            ["payment_manual", "money", "Платёж в месяц, ₽", { offer: true, ph: "Пусто — посчитаем сами" }],
            ["lessor", "seg", "Лизингодатель", { options: LESSOR, offer: true }],
            ["lessor_name", "text", "Лизинговая компания", { offer: true, when: (t) => t.data.lessor === "partner" }],
            ["seller_name", "text", "Продавец предмета", { offer: true, ph: "У кого покупаете вещь для клиента",
                when: (t) => t.data.lessor === "self" }],
            ["insurance", "seg", "Страховку платит", { options: INSURANCE }],
        ],
        note: "Что ещё важно",
        hints: [[(t, w) => !w.isRequest && t.data.lessor === "self",
                 "Лизинг — когда вы покупаете вещь под заказ клиента у выбранного им продавца (ГК ст. 665). " +
                 "Свою готовую вещь сдавайте через «Аренду» или продавайте в «Рассрочку»."]],
    },
    project: {
        price: "Оценка вклада, ₽", request: "Оценка нужного, ₽",
        fields: [
            ["contribution", "seg", "Как вношу", { options: CONTRIBUTION, request: "Как нужно" }],
            ["months", "int", "Срок пользования, месяцев", { when: (t) => t.data.contribution === "use" }],
            ["use_rate", "money", "Ставка в месяц, ₽", { when: (t) => t.data.contribution === "use" }],
            ["repairs", "seg", "Кто чинит", { options: REPAIRS, when: (t) => t.data.contribution === "use" }],
            ["wear", "text", "Нормальный износ", { ph: "Например, царапины, пробег до 5 000 км",
                when: (t) => t.data.contribution === "use" }],
            ["loss", "seg", "При утрате", { options: LOSS, when: (t) => t.data.contribution === "use" }],
            ["expect", "seg", "Что жду взамен", { options: EXPECT, request: "Что даём взамен" }],
            ["project_scope", "text", "Какие проекты", { ph: "Названия проектов или «любые»" }],
            // Решение 530, вид — владелец 06.12.2026: две колонки «регионы | города»
            // и галочки направлений вместо «Где» и направлений текстом.
            ["interest", "geo", "Где интересны проекты"],
            ["interest_category_ids", "themes", "Направления проектов", { when: (t, w) => w.geo.themes.length }],
        ],
        // `coop-economist` 27.10.2026: доля — только при «долю»; в пользование —
        // от арендной стоимости, а не от оценки вещи.
        hints: [
            [(t) => t.data.expect === "share" && t.data.contribution !== "use",
             "Доля считается от оценки вклада; оценку принимает проект, спор или вклад больше 10 % — общее собрание."],
            [(t) => t.data.expect === "share" && t.data.contribution === "use",
             "Вещь в пользование: доля считается от ставки × срок, а не от оценки вещи. Утверждает проект."],
            [(t) => ["product", "costs"].includes(t.data.expect),
             "Часть продукции и возмещение расходов — обязательство проекта перед вами, а не доля."],
        ],
        note: "Условия",
    },
    barter: {
        price: "Оценка, ₽", note: "Приму взамен", requestNote: "Что дам взамен", noteFirst: true,
        fields: [
            ["surcharge", "seg", "Доплата", { options: SURCHARGE }],
            ["surcharge_amount", "money", "Сумма доплаты, ₽",
             { when: (t) => ["pay", "want"].includes(t.data.surcharge) }],
        ],
        hints: [[(t, w) => w.isCompany,
                 "Для организации мена — продажа своей вещи и покупка чужой: нужна оценка, разница " +
                 "оценок — доплата; оформляются договор мены и документы на обе передачи."]],
    },
    free: {
        estimate: "Оценка, ₽ — по желанию", note: "Как забрать", requestNote: "Как заберу",
        noteFirst: true,
        fields: [
            ["free_mode", "seg", "Отдаю", { options: FREE_MODE, request: "Возьму" }],
            ["free_to", "seg", "Кому", { options: FREE_TO, offer: true }],
        ],
        hints: [
            [(t, w) => !w.isRequest, "Дар оформляется договором дарения и актом передачи."],
            [(t, w) => !w.isRequest && t.data.free_to === "org",
             "Организации нужна оценка: полученное даром для неё — доход по рыночной цене."],
        ],
    },
};

const NUMERIC = ["num", "int", "pct", "money"];

/** «от / до / ровно / по договорённости» — у каждой вкладки своё. */
const PRICE_KINDS = [
    ["from", "от"],
    ["to", "до"],
    ["exact", "ровно"],
    ["none", "по договорённости"],
];

export class CoopMethodTabs extends Component {
    static template = "coop_resources.MethodTabs";
    props = useProps(standardFieldProps);

    setup() {
        this.orm = useService("orm");
        this.ui = proxy({ active: false, menu: false, busy: false, ownUnit: false, region: false });
        onWillStart(async () => {
            // Единицы — справочник с модерацией (решение 634).
            this.units = await this.orm.call("coop.resource.uom", "coop_choices", []);
            this.geo = await this.orm.call("coop.region", "coop_interest_tree", []);
            this.methods = await this.orm.searchRead(
                "coop.resource.method", [], ["name", "code", "sequence"], { order: "sequence, id" });
        });
    }

    get record() {
        return this.props.record;
    }

    get terms() {
        return this.record.data[this.props.name];
    }

    get chosenIds() {
        return this.record.data.method_ids.currentIds || [];
    }

    /** Вкладки — отмеченные способы по порядку справочника. */
    get tabs() {
        const chosen = new Set(this.chosenIds);
        return this.methods.filter((method) => chosen.has(method.id));
    }

    get rest() {
        const chosen = new Set(this.chosenIds);
        return this.methods.filter((method) => !chosen.has(method.id));
    }

    get current() {
        const tabs = this.tabs;
        return tabs.find((tab) => tab.id === this.ui.active) || tabs[0] || false;
    }

    get layout() {
        return (this.current && LAYOUT[this.current.code]) || { note: "Условия" };
    }

    /** Спрос — те же вкладки, подписи от лица того, кто ищет. */
    get isRequest() {
        return this.record.data.listing_type === "request";
    }

    get priceLabel() {
        const lay = this.layout;
        return (this.isRequest && lay.request) || lay.price || lay.estimate;
    }

    get noteLabel() {
        const lay = this.layout;
        return (this.isRequest && lay.requestNote) || lay.note || "Условия";
    }

    get rentPeriods() {
        return RENT_PERIODS;
    }

    /** Поля вкладки: [имя, вид, подпись, доп.] — без чужих спросу и скрытых условием. */
    get extraFields() {
        const term = this.term;
        return (this.layout.fields || [])
            .filter(([, , , opt = {}]) => !(opt.offer && this.isRequest))
            .filter(([, , , opt = {}]) => !opt.when || (term && opt.when(term, this)))
            .map(([name, kind, label, opt = {}]) => ({
                name, kind,
                opt: typeof opt.options === "function" ? { ...opt, options: opt.options(this) } : opt,
                label: (this.isRequest && opt.request) || label,
            }));
    }

    get isCompany() {
        return Boolean(this.record.data.owner_is_company);
    }

    /** Подсказки вкладки — те, чьё условие выполнено (разборы агентов 27.10.2026). */
    get hints() {
        const term = this.term;
        return (this.layout.hints || [])
            .filter(([when]) => term && when(term, this))
            .map(([, text]) => text);
    }

    inputValue(field) {
        const value = this.value(field.name);
        if (field.kind === "date") {
            return value && value.toISODate ? value.toISODate() : "";
        }
        if (NUMERIC.includes(field.kind)) {
            return value ? String(value) : "";
        }
        return value;
    }

    chips(field) {
        const have = String(this.value(field.name) || "").split(",").map((v) => v.trim()).filter(Boolean);
        return field.opt.options.map((option) => ({ option, on: have.includes(option) }));
    }

    async toggleChip(field, option) {
        const term = await this.ensureTerm();
        if (!term) {
            return;
        }
        const have = this.chips(field).filter((c) => c.on).map((c) => c.option);
        const next = have.includes(option) ? have.filter((v) => v !== option) : [...have, option];
        // Порядок — как в списке меток, а не как нажимали.
        const ordered = field.opt.options.filter((v) => next.includes(v));
        await term.update({ [field.name]: ordered.join(", ") || false });
    }

    // ── Где интересны проекты (решение 530) ──────────────────────────────
    ids(name) {
        const list = this.term && this.term.data[name];
        return (list && list.currentIds) || [];
    }

    /** Регионы слева: у целиком отмеченного — «все», у частично — число городов. */
    get geoRegions() {
        const whole = new Set(this.ids("interest_region_ids"));
        const cities = new Set(this.ids("interest_city_ids"));
        return this.geo.regions.map((region) => {
            const picked = region.cities.filter((c) => cities.has(c.id)).length;
            return { ...region, whole: whole.has(region.id), picked };
        });
    }

    /** Открытый справа регион: выбранный, иначе регион города объявления. */
    get geoRegion() {
        const regions = this.geo.regions;
        const city = this.record.data.city;
        return regions.find((r) => r.id === this.ui.region)
            || regions.find((r) => r.cities.some((c) => c.name === city))
            || regions[0];
    }

    get geoCities() {
        const region = this.geoRegion;
        const whole = this.ids("interest_region_ids").includes(region.id);
        const cities = new Set(this.ids("interest_city_ids"));
        return region.cities.map((c) => ({ ...c, on: whole || cities.has(c.id) }));
    }

    get geoWhole() {
        return this.ids("interest_region_ids").includes(this.geoRegion.id);
    }

    /** Выбранное чипами: «Татарстан целиком», «Пермь». */
    get geoChips() {
        const whole = new Set(this.ids("interest_region_ids"));
        const cities = new Set(this.ids("interest_city_ids"));
        const chips = [];
        for (const region of this.geo.regions) {
            if (whole.has(region.id)) {
                chips.push({ key: "r" + region.id, label: region.name + " целиком", region: region.id });
            } else {
                for (const c of region.cities.filter((c) => cities.has(c.id))) {
                    chips.push({ key: "c" + c.id, label: c.name, city: c.id });
                }
            }
        }
        return chips;
    }

    async setGeo(regionIds, cityIds) {
        const term = await this.ensureTerm();
        if (term) {
            // Одним изменением: два `set` подряд — onchange первого затирал второй.
            await term.update({
                interest_region_ids: [[6, false, regionIds]],
                interest_city_ids: [[6, false, cityIds]],
            });
        }
    }

    async toggleRegionWhole() {
        const region = this.geoRegion;
        const own = new Set(region.cities.map((c) => c.id));
        const regions = this.ids("interest_region_ids");
        const cities = this.ids("interest_city_ids").filter((id) => !own.has(id));
        await this.setGeo(regions.includes(region.id)
            ? regions.filter((id) => id !== region.id) : [...regions, region.id], cities);
    }

    async toggleCity(cityId) {
        const region = this.geoRegion;
        const own = region.cities.map((c) => c.id);
        let regions = this.ids("interest_region_ids");
        let cities = this.ids("interest_city_ids");
        if (regions.includes(region.id)) {
            // Снять город из целого региона — остальные остаются отдельными.
            regions = regions.filter((id) => id !== region.id);
            cities = [...cities.filter((id) => !own.includes(id)), ...own.filter((id) => id !== cityId)];
        } else if (cities.includes(cityId)) {
            cities = cities.filter((id) => id !== cityId);
        } else {
            cities = [...cities, cityId];
            // Отмечены все города региона — это и есть регион целиком.
            if (own.length > 1 && own.every((id) => cities.includes(id))) {
                regions = [...regions, region.id];
                cities = cities.filter((id) => !own.includes(id));
            }
        }
        await this.setGeo(regions, cities);
    }

    async removeGeoChip(chip) {
        await this.setGeo(this.ids("interest_region_ids").filter((id) => id !== chip.region),
                          this.ids("interest_city_ids").filter((id) => id !== chip.city));
    }

    get themeChips() {
        const on = new Set(this.ids("interest_category_ids"));
        return this.geo.themes.map((t) => ({ ...t, on: on.has(t.id) }));
    }

    async toggleTheme(id) {
        const term = await this.ensureTerm();
        if (term) {
            const on = this.ids("interest_category_ids");
            await term.update({ interest_category_ids: [[6, false,
                on.includes(id) ? on.filter((v) => v !== id) : [...on, id]]] });
        }
    }

    async setChoice(name, choice) {
        const term = await this.ensureTerm();
        if (term) {
            // Повторное нажатие на выбранное снимает выбор: пустое не показывается.
            await term.update({ [name]: term.data[name] === choice ? false : choice });
        }
    }

    /** Платёж и итог — как в модели (`_compute_payment`), чтобы видеть их до сохранения. */
    get calc() {
        const term = this.term;
        const code = this.current && this.current.code;
        if (!term) {
            return false;
        }
        const d = term.data;
        const rub = (v) => Math.round(v).toLocaleString("ru-RU") + " ₽";
        if (code === "project" && d.contribution === "use" && d.use_rate && d.months > 0) {
            return { lines: [["Вклад для доли", rub(d.use_rate * d.months)]] };
        }
        if (!this.layout.calc) {
            return false;
        }
        if (!d.price || !(d.months > 0)) {
            return false;
        }
        const down = (d.price * (d.down_pct || 0)) / 100;
        const markup = 1 + (d.markup_pct || 0) / 100;
        let payment, total, every;
        if (code === "installment") {
            const per = { week: 52 / 12, month: 1, quarter: 1 / 3 }[d.pay_every || "month"];
            const periods = Math.max(1, Math.round(d.months * per));
            const rest = (d.price - down) * markup;
            payment = rest / periods;
            total = down + rest;
            every = { week: "в неделю", quarter: "в квартал" }[d.pay_every] || "в месяц";
        } else {
            payment = d.payment_manual || (Math.max(0, d.price - down - (d.buyout || 0)) * markup) / d.months;
            total = down + payment * d.months + (d.buyout || 0);
            every = "в месяц";
        }
        const lines = [["Платёж", rub(payment) + " " + every], ["Сразу", rub(down)], ["Всего", rub(total)]];
        if (code === "installment") {
            const per = { week: 52 / 12, month: 1, quarter: 1 / 3 }[d.pay_every || "month"];
            const n = Math.max(1, Math.round(d.months * per));
            const word = n % 10 === 1 && n % 100 !== 11 ? "платёж"
                : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? "платежа" : "платежей";
            lines.push(["График", (down ? "первый взнос " + rub(down) + ", затем " : "") +
                        n + " " + word + " по " + rub(payment) + " " + every]);
        }
        return { lines };
    }

    termOf(method) {
        return method && this.terms.records.find((term) => {
            const value = term.data.method_id;
            return value && value.id === method.id;
        });
    }

    get term() {
        return this.termOf(this.current);
    }

    value(name) {
        const term = this.term;
        const value = term ? term.data[name] : false;
        return value === false || value === undefined || value === null ? "" : value;
    }

    toggleMenu() {
        this.ui.menu = !this.ui.menu;
    }

    get priceKinds() {
        return PRICE_KINDS;
    }

    get priceKind() {
        return this.value("price_kind") || "exact";
    }

    async setKind(kind) {
        const term = await this.ensureTerm();
        if (term) {
            // Сумму при «по договорённости» не обнуляем: она просто не
            // показывается, а вернулся к «от» — она на месте.
            await term.update({ price_kind: kind });
        }
    }

    select(method) {
        this.ui.active = method.id;
        this.ui.menu = false;
    }

    async add(method) {
        if (this.ui.busy) {
            return;
        }
        this.ui.busy = true;
        try {
            await this.record.data.method_ids.addAndRemove({ add: [method.id] });
            if (!this.termOf(method)) {
                await this.terms.addNewRecord({
                    context: { default_method_id: method.id },
                    position: "bottom",
                });
            }
            this.select(method);
        } finally {
            this.ui.busy = false;
        }
    }

    async remove(method) {
        if (this.ui.busy) {
            return;
        }
        this.ui.busy = true;
        try {
            const term = this.termOf(method);
            if (term) {
                await this.terms.delete(term);
            }
            await this.record.data.method_ids.addAndRemove({ remove: [method.id] });
            if (this.ui.active === method.id) {
                this.ui.active = false;
            }
        } finally {
            this.ui.busy = false;
        }
    }

    /** Строки условий у старых объявлений могло не быть — заводим по первому вводу. */
    async ensureTerm() {
        let term = this.term;
        if (!term && this.current) {
            term = await this.terms.addNewRecord({
                context: { default_method_id: this.current.id },
                position: "bottom",
            });
        }
        return term;
    }

    /** Единицы для выбора; единица из старого объявления, которой нет в справочнике, не теряется. */
    get unitChoices() {
        const have = this.value("price_unit_label");
        const names = this.units.map((unit) => unit.name);
        return have && !names.includes(have) ? [...this.units, { name: have, proposed: false }] : this.units;
    }

    get unitOnModeration() {
        const have = this.value("price_unit_label");
        return Boolean(have && (this.units.find((unit) => unit.name === have) || {}).proposed);
    }

    async onUnitChange(ev) {
        if (ev.target.value === "__own__") {
            this.ui.ownUnit = true;
            return;
        }
        await this.onInput("price_unit_label", ev);
    }

    /** «Своя единица»: уходит на модерацию, автору доступна сразу. */
    async addOwnUnit(ev) {
        const name = ev.target.value.trim();
        this.ui.ownUnit = false;
        if (!name) {
            return;
        }
        const unit = await this.orm.call("coop.resource.uom", "coop_propose", [name]);
        if (!unit) {
            return;
        }
        if (!this.units.some((item) => item.name === unit.name)) {
            this.units.push(unit);
        }
        await this.onInput("price_unit_label", { target: { value: unit.name } });
    }

    async onInput(name, ev) {
        const term = await this.ensureTerm();
        if (!term) {
            return;
        }
        let value = ev.target.value;
        const field = this.extraFields.find((f) => f.name === name);
        const kind = field ? field.kind : ["price", "deposit"].includes(name) ? "money" : "text";
        if (NUMERIC.includes(kind)) {
            value = parseFloat(String(value).replace(/\s/g, "").replace(",", ".")) || 0;
            if (kind === "int") {
                value = Math.round(value);
            }
        } else if (kind === "date") {
            value = value ? DateTime.fromISO(value) : false;
        } else if (!value) {
            value = false;
        }
        await term.update({ [name]: value });
    }
}

registry.category("fields").add("coop_method_tabs", {
    component: CoopMethodTabs,
    supportedTypes: ["one2many"],
    relatedFields: [
        { name: "method_id", type: "many2one", relation: "coop.resource.method" },
        { name: "price_kind", type: "selection" },
        { name: "price", type: "monetary" },
        { name: "price_unit_label", type: "char" },
        { name: "deposit", type: "monetary" },
        { name: "min_term", type: "char" },
        { name: "note", type: "char" },
        { name: "currency_id", type: "many2one", relation: "res.currency" },
        ...[["min_qty", "float"], ["bulk_qty", "float"], ["bulk_price", "monetary"],
            ["bulk2_qty", "float"], ["bulk2_price", "monetary"],
            ["bulk3_qty", "float"], ["bulk3_price", "monetary"],
            ["prepay_pct", "integer"], ["warranty", "char"], ["documents", "selection"],
            ["max_term", "char"], ["operator", "selection"], ["included", "char"],
            ["available_from", "date"], ["long_discount", "char"], ["down_pct", "float"],
            ["months", "integer"], ["pay_every", "selection"], ["markup_pct", "float"],
            ["ownership", "selection"], ["buyout", "monetary"], ["payment_manual", "monetary"],
            ["lessor", "selection"], ["lessor_name", "char"], ["insurance", "selection"],
            ["contribution", "selection"], ["expect", "selection"], ["project_scope", "char"],
            ["project_directions", "char"], ["project_area", "selection"],
            ["surcharge", "selection"], ["surcharge_amount", "monetary"],
            ["free_mode", "selection"], ["free_to", "selection"], ["vat", "selection"],
            ["seller_name", "char"], ["use_rate", "monetary"],
            ["repairs", "selection"], ["wear", "char"], ["loss", "selection"]].map(([name, type]) => ({ name, type })),
    ],
});
