/** @odoo-module **/

import { NotificationPlugin } from "@web/core/notifications/notification_plugin";
import { useService } from "@web/core/utils/hooks";
import { coopSort, coopSortOptionsFor, setCoopSort } from "@coop_theme/js/catalog_sort";
import { Component, onMounted, onWillStart, proxy, t, usePlugin, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { router } from "@web/core/browser/router";
import { CoopIcon } from "@coop_theme/js/icons";
import { COOP_WIDE_SUBTABS } from "@coop_theme/js/shell";

/**
 * Панель фильтров каталога — та же, что в макете.
 *
 * Штатная панель Odoo сюда не годится: она берёт фиксированный список
 * полей из разметки и умеет только ссылки и списки значений. Здесь нужны
 * диапазон цены, свободный ввод города и набор полей, зависящий от
 * раздела, — а дальше и от выбранной рубрики.
 *
 * Условия складываются в отдельную часть общего запроса, а не подменяют
 * его целиком: поиск по строке и фильтры должны работать вместе, а не
 * отменять друг друга.
 */
/**
 * Раскрыта ли панель отбора на узком экране.
 *
 * Состояние общее, потому что кнопка и панель стоят в разных местах
 * разметки: кнопка — в строке каталога рядом с переключателем вида
 * (`coop_theme.ControlPanel`), сама панель — ниже, в области содержимого.
 * Так же, как в макете: `.filter-sheet-btn` в строке поиска открывает
 * нижнюю шторку.
 */
export const coopFiltersUi = proxy({ open: false });

// Раскрытые панели — по разделам, как раскрытые полосы «Моей страницы»
// (`bands.js`). Хранится именно раскрытое, а не свёрнутое: панель свёрнута
// по умолчанию (владелец 06.12.2026: «сделай фильтр во всех каталогах
// свернутый по умолчанию»), и запоминать надо исключение из этого правила.
// Хранилище недоступно — все панели свёрнуты, как и положено.
const OPEN_KEY = "coop-filters-open";
function readOpened() {
    try {
        return new Set(JSON.parse(browser.localStorage.getItem(OPEN_KEY) || "[]"));
    } catch {
        return new Set();
    }
}

export class CoopFilters extends Component {
    static template = "coop_theme.CatalogFilters";
    static components = { CoopIcon };
    props = useProps({
        resModel: t.string(),
        // Домен самого раздела: «Организую», «Мои закупки», «Опубликованные».
        // Без него число на кнопке считалось по всей модели — во вкладке
        // «Организую» с одной записью стояло «Показать результаты · 120».
        baseDomain: t.array().optional(),
    });

    setup() {
        this.orm = useService("orm");
        this.menus = useService("menu");
        this.notification = usePlugin(NotificationPlugin);
        this.groupId = null;
        // Раскрытие общее с кнопкой в строке каталога — см. `coopFiltersUi`.
        this.ui = proxy(coopFiltersUi);
        this.state = proxy({
            blocks: [],
            values: {},
            quick: [],
            saved: [],
            savedOpen: false,
            // Сколько найдётся, если применить набранное. Показывается
            // на кнопке: иначе «Показать результаты» — прыжок в темноту.
            preview: null,
            dirty: false,
            // Выбранный, но ещё не применённый порядок. Хранится здесь, а
            // не сразу в общем состоянии вида: порядок — такое же поле
            // панели, как остальные, и применяется той же кнопкой.
            order: null,
            // Свёрнута ли панель — запоминается по разделу (модели).
            // По умолчанию свёрнута: раскрывают её, когда отбирают.
            folded: !readOpened().has(this.props.resModel),
        });
        onWillStart(async () => {
            await this.load();
            await this.loadSaved();
            // Число на кнопке считается сразу, а не после первого
            // щелчка по полю: пустая «Показать результаты» над полным
            // каталогом читается как кнопка, которой нечего показать.
            await this.countNow();
        });
        // Отбор из адресной строки — после того как панель на экране:
        // применение трогает общий запрос вида (задача 401).
        onMounted(() => this.restoreFromAddress());
    }

    /** Состояние панели — строкой в адресе (`coop_f`), чтобы ссылкой можно
     *  было поделиться, а «назад» возвращало прежний отбор. Строка начинается
     *  с буквы: роутер Odoo превращает всё числоподобное в число. */
    encodeState() {
        const values = Object.fromEntries(Object.entries(this.state.values).filter(
            ([, v]) => v !== "" && v !== undefined && v !== null && !(Array.isArray(v) && !v.length)));
        const order = this.state.order || coopSort.orders[this.props.resModel];
        const packed = {};
        if (Object.keys(values).length) {
            packed.v = values;
        }
        if (this.state.quick.length) {
            packed.q = this.state.quick;
        }
        if (order && order !== this.sortOptions[0][0]) {
            packed.o = order;
        }
        if (!Object.keys(packed).length) {
            return undefined;
        }
        const bytes = new TextEncoder().encode(JSON.stringify(packed));
        let binary = "";
        bytes.forEach((b) => { binary += String.fromCharCode(b); });
        return "j" + btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    }

    decodeState(text) {
        try {
            const base = String(text).slice(1).replace(/-/g, "+").replace(/_/g, "/");
            const binary = atob(base + "=".repeat((4 - (base.length % 4)) % 4));
            const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
            const packed = JSON.parse(new TextDecoder().decode(bytes));
            return packed && typeof packed === "object" ? packed : null;
        } catch {
            // Испорченная ссылка — открываем каталог без отбора, а не падаем.
            return null;
        }
    }

    async restoreFromAddress() {
        const packed = router.current?.coop_f ? this.decodeState(router.current.coop_f) : null;
        if (!packed) {
            return;
        }
        this.state.values = packed.v || {};
        // Быстрый отбор скрыт (05.12.2026): старая ссылка с ним не должна
        // молча сужать выдачу условием, которого на экране не видно.
        this.state.quick = [];
        this.state.order = packed.o || null;
        await this.load();
        await this.apply(false);
        // Роутер при старте убирает чужие параметры из адреса; возвращаем
        // на то же место записи истории, без лишнего шага «назад».
        router.replaceState({ coop_f: this.encodeState() });
    }

    /**
     * Вкладки подраздела («Мои проекты»: «Я инициатор», «Я участвую») —
     * первым блоком панели, переключателем `Segmented` во всю ширину.
     * Владелец 23.11.2026: «в идеале эти две кнопки убрать в фильтр в самый
     * верх»; под поиском их больше нет (`catalog_view.scss`). Вкладки — это
     * вложенные пункты меню, как у строки вкладок (`shell.js`, `setSubtabs`).
     */
    get roleTabs() {
        try {
            const actionId = this.env.config?.actionId;
            if (!actionId) {
                return [];
            }
            const all = this.menus.getAll();
            // У подраздела с вкладками («Нематериальные активы» в «Ресурсах»,
            // 24.11.2026) то же действие, что у первой вкладки, — берём
            // нижний пункт, без вложенных, иначе вкладок не найти.
            const same = all.filter((menu) => menu.actionID === actionId && menu.id !== menu.appID);
            const own = same.find((menu) => !(menu.children || []).length) || same[0];
            const parent = own && all.find((menu) => (menu.children || []).includes(own.id));
            if (!parent || parent.id === parent.appID
                || COOP_WIDE_SUBTABS.includes(parent.xmlid)) {
                return [];
            }
            const tabs = (parent.children || []).map((id) => this.menus.getMenu(id)).filter(Boolean);
            return tabs.length > 1
                ? tabs.map((tab) => ({ ...tab, on: tab.actionID === actionId }))
                : [];
        } catch {
            return [];
        }
    }

    openRoleTab(tab) {
        if (!tab.on) {
            this.menus.selectMenu(tab);
        }
    }

    /** Порядок — такое же условие отбора, как остальные, и стоит там же.
     *  В панели управления он спорил за место с поиском и кнопкой
     *  добавления, а по смыслу принадлежит фильтру. */
    get sortOptions() {
        return coopSortOptionsFor(this.props.resModel);
    }

    get currentSort() {
        return this.state.order
            || coopSort.orders[this.props.resModel]
            || this.sortOptions[0][0];
    }

    /** Порядок запоминается, но не применяется сам.
     *
     *  Применялся сразу — и панель вела себя по-разному в соседних
     *  строках: список мгновенно перестраивался от «Сортировки» и не
     *  двигался от «Города», пока не нажмёшь кнопку. Со стороны это
     *  читается как поломка второго поля, а не как разница в цене
     *  запроса. */
    onSortChange(event) {
        this.state.order = event.target.value;
        this.state.dirty = true;
    }

    async load() {
        // Основной отбор раздела уходит в контексте: по нему модель может
        // решить, из чего предлагать выбор. Лента людей и лента
        // организаций — одна модель сообщений, а предлагать им надо
        // разное: подписки на людей и подписки на организации.
        this.state.blocks = await this.orm.call(
            "coop.catalog", "catalog_filters", [this.props.resModel, this.domain],
            { context: { coop_base_domain: this.props.baseDomain || [] } }
        );
    }

    async loadSaved() {
        this.state.saved = await this.orm.call(
            "coop.catalog", "coop_saved_searches", [this.props.resModel]
        );
    }

    /** Домен из всего, что человек выбрал. */
    get domain() {
        const domain = [];
        for (const block of this.state.blocks) {
            const value = this.state.values[block.code];
            if (block.widget === "select" && value) {
                // Условие сравнения задаёт сам блок: у метки значений у
                // записи несколько, и равенство списку не сработает.
                domain.push([block.field, block.operator || "=",
                             this.cast(block, value)]);
            } else if (block.widget === "text" && value) {
                domain.push([block.field, block.operator || "ilike", value]);
            } else if (block.widget === "suggest" && value) {
                domain.push([`${block.field}.name`, "ilike", value]);
            } else if (block.widget === "multi" || block.widget === "tags") {
                // Несколько значений разом — «любое из выбранных». Нужен
                // ленте подписок: проекты в ней выбирают по нескольку
                // (решение 43 журнала владельца).
                const picked = this.state.values[block.code] || [];
                if (picked.length) {
                    domain.push([block.field, "in",
                                 picked.map((v) => this.cast(block, v))]);
                }
            } else if (block.widget === "daterange") {
                // Даты приходят из поля ввода строкой «ГГГГ-ММ-ДД». У поля
                // со временем (`block.datetime`) конец диапазона включается
                // целиком, до последней секунды дня; поле-дату время
                // сломало бы — сравнивать его надо с датой.
                const from = this.state.values[`${block.code}_from`];
                const to = this.state.values[`${block.code}_to`];
                if (from) {
                    domain.push([block.field, ">=",
                                 block.datetime ? `${from} 00:00:00` : from]);
                }
                if (to) {
                    domain.push([block.field, "<=",
                                 block.datetime ? `${to} 23:59:59` : to]);
                }
            } else if (block.widget === "range") {
                const from = this.state.values[`${block.code}_from`];
                const to = this.state.values[`${block.code}_to`];
                if (from) {
                    domain.push([block.field, ">=", Number(from)]);
                }
                if (to) {
                    domain.push([block.field, "<=", Number(to)]);
                }
            }
        }
        for (const block of this.state.blocks) {
            if (block.widget !== "quick") {
                continue;
            }
            for (const option of block.options) {
                if (this.state.quick.includes(option.value)) {
                    domain.push(...option.domain);
                }
            }
        }
        return domain;
    }

    cast(block, value) {
        // Ссылка приходит из поля выбора строкой; сравнивать её со
        // строкой нельзя — домен по ссылке ждёт число. То же у списка
        // ссылок (`_ids`): «способ получения» ресурса выбирается из
        // выпадающего списка номером способа.
        // Число — и у поля-числа с порогом («доверие от 75 %»): значение
        // из списка выбора приходит строкой.
        return block.number || /_ids?$/.test(block.field) ? Number(value) : value;
    }

    async apply(toAddress = true) {
        // Порядок ставится первым: он меняет запрос представления, а не
        // условия отбора, и обе перезагрузки должны сойтись на одном
        // наборе, а не спорить за последнюю.
        if (this.state.order) {
            setCoopSort(this.props.resModel, this.state.order);
            this.state.order = null;
        }
        // Условия панели живут отдельной группой в штатной модели
        // поиска: так они складываются с поиском по строке, а не
        // заменяют его. Прежнюю группу перед этим снимаем — иначе с
        // каждым щелчком условия копятся.
        const search = this.env.searchModel;
        if (this.groupId) {
            search.deactivateGroup(this.groupId);
            this.groupId = null;
        }
        const domain = this.domain;
        if (domain.length) {
            this.groupId = search.nextGroupId;
            search.createNewFilters([{
                description: "Фильтр каталога",
                domain,
                // Условие уже показано самой панелью; вторая его копия
                // в строке поиска сбивала бы с толку и снималась бы
                // мимо панели, оставляя её в рассогласованном виде.
                invisible: "True",
            }]);
        }
        this.state.dirty = false;
        if (toAddress) {
            router.pushState({ coop_f: this.encodeState() });
        }
        // Счётчики считаются по остальным условиям, значит после
        // применения они другие.
        await this.load();
    }

    // Один календарь на пару «с — по»: пустое «с» — открываем его,
    // иначе «по». showPicker — средство самого браузера; где его нет,
    // просто ставим курсор в поле.
    openDatePicker(ev) {
        const inputs = ev.currentTarget.parentElement.querySelectorAll('input[type="date"]');
        const target = inputs[0].value ? inputs[1] : inputs[0];
        try {
            target.showPicker();
        } catch {
            target.focus();
        }
    }

    async onChange(code, value) {
        this.state.values[code] = value;
        // Рубрика цепочкой: сменили раздел — выбор подраздела и глубже
        // сбрасывается, иначе в запросе остался бы подраздел прежнего
        // раздела и каталог показал бы пустоту.
        const level = /^category_l(\d+)$/.exec(code);
        if (level) {
            for (const key of Object.keys(this.state.values)) {
                const deeper = /^category_l(\d+)$/.exec(key);
                if (deeper && Number(deeper[1]) > Number(level[1])) {
                    delete this.state.values[key];
                }
            }
        }
        this.previewCount();
        // От этого поля зависят другие — подкатегория от сферы, как в
        // макете: их набор перечитывается сразу, не дожидаясь «Показать».
        const block = this.state.blocks.find((b) => b.code === code);
        if (block && block.reload) {
            await this.load();
            this.dropStale();
        }
    }

    /** Забыть значения полей, которых после перечитывания нет, и
     *  вариантов, которых в них больше нет: подкатегория прежней сферы
     *  иначе молча оставалась бы в запросе, а в поле стояло бы «Любая». */
    dropStale() {
        for (const code of Object.keys(this.state.values)) {
            const block = this.state.blocks.find((b) => b.code === code);
            if (!block) {
                const base = code.replace(/_(from|to)$/, "");
                if (!this.state.blocks.some((b) => b.code === base)) {
                    delete this.state.values[code];
                }
            } else if (block.widget === "select" && this.state.values[code]
                       && !block.options.some((o) => this.isSelected(block, o))) {
                delete this.state.values[code];
            }
        }
        this.previewCount();
    }

    /** Поле с подсказкой и чипами («Навыки»): выбранное из подсказки
     *  значение становится чипом, поле ввода очищается. */
    onTagInput(block, ev) {
        const text = ev.target.value.trim().toLowerCase();
        const option = block.options.find((o) => o.label.toLowerCase() === text);
        if (!option) {
            return;
        }
        if (!this.isPicked(block, option)) {
            this.toggleMulti(block.code, option.value);
        }
        ev.target.value = "";
    }

    /** Выбранные значения поля с чипами — с подписями, для показа. */
    pickedOptions(block) {
        return block.options.filter((o) => this.isPicked(block, o));
    }

    toggleMulti(code, value) {
        const picked = [...(this.state.values[code] || [])];
        const index = picked.findIndex((v) => `${v}` === `${value}`);
        if (index === -1) {
            picked.push(value);
        } else {
            picked.splice(index, 1);
        }
        this.state.values[code] = picked;
        this.previewCount();
    }

    /** Отмечено ли значение в поле множественного выбора. */
    isPicked(block, option) {
        return (this.state.values[block.code] || []).some(
            (v) => `${v}` === `${option.value}`);
    }

    toggleQuick(value) {
        const index = this.state.quick.indexOf(value);
        if (index === -1) {
            this.state.quick.push(value);
        } else {
            this.state.quick.splice(index, 1);
        }
        this.previewCount();
    }

    /**
     * Сколько найдётся с набранными условиями.
     *
     * Раньше каждое изменение поля применяло фильтр целиком: список
     * перезагружался, а счётчики у всех полей выбора пересчитывались
     * отдельным запросом на каждое поле. На рубрике с десятком
     * характеристик это десяток запросов на один щелчок, и каталог
     * заметно вставал.
     *
     * Теперь щелчок стоит один дешёвый подсчёт, да и тот не сразу:
     * пока человек щёлкает подряд, считать промежуточные наборы
     * незачем.
     */
    previewCount() {
        this.state.dirty = true;
        clearTimeout(this.previewTimer);
        this.previewTimer = setTimeout(() => this.countNow(), 400);
    }

    /** Пересчитать число на кнопке немедленно. */
    async countNow() {
        try {
            this.state.preview = await this.orm.searchCount(
                this.props.resModel,
                (this.props.baseDomain || []).concat(this.domain));
        } catch {
            this.state.preview = null;
        }
    }

    /** Подпись быстрого фильтра без эмодзи (эталон `FilterPanel`):
     *  подписи задают модели разделов, и у многих впереди картинка —
     *  «🔥 Срочно». Рядом с чипами без неё ряд читался пёстрым. */
    plainLabel(label) {
        return String(label || "")
            .replace(/[\p{Extended_Pictographic}\u{FE0F}\u{200D}]/gu, "")
            .trim();
    }

    isQuick(value) {
        return this.state.quick.includes(value);
    }

    /** Выбрано ли значение. Сравнение строками: ссылка приходит из поля
     *  выбора текстом, а в состоянии лежит числом.
     *
     *  Отдельным методом, а не выражением в шаблоне: глобального
     *  `String` в шаблонах OWL нет, и вызов из разметки падал. */
    isSelected(block, option) {
        const value = this.state.values[block.code];
        return value !== undefined && `${value}` === `${option.value}`;
    }

    async reset() {
        // Рубрика сбрасывается вместе с остальным: в отличие от макета,
        // где она навигация, здесь это такое же поле панели.
        clearTimeout(this.previewTimer);
        this.state.values = {};
        this.state.quick = [];
        // Порядок сбрасывается вместе с полями: он такое же поле панели,
        // и «Сбросить», оставляющее половину набранного, — обман.
        this.state.order = this.sortOptions[0][0];
        await this.apply();
        // Число на кнопке после сброса — это весь каталог, а не прочерк:
        // сброс тем и делают, чтобы увидеть всё.
        await this.countNow();
    }

    /** Применить набранное и, на узком экране, свернуть панель. */
    async showResults() {
        clearTimeout(this.previewTimer);
        await this.apply();
        if (this.ui.open) {
            this.ui.open = false;
        }
    }

    async saveSearch() {
        const name = window.prompt("Название поиска");
        if (!name) {
            return;
        }
        await this.orm.call("coop.catalog", "coop_save_search",
                            [this.props.resModel, name, this.domain]);
        await this.loadSaved();
        this.notification.add(`Поиск «${name}» сохранён`, { type: "success" });
    }

    async applySaved(saved) {
        this.state.savedOpen = false;
        // Условие приходит с сервера уже разобранным списком. Раньше оно
        // приходило записью Python и чинилось здесь заменой апострофов на
        // кавычки: на первом же значении с апострофом внутри, на `True`
        // или на `None` такой разбор ломался, и поиск молча не применялся.
        const domain = saved.domain;
        if (!Array.isArray(domain)) {
            this.notification.add("Не удалось прочитать сохранённый поиск",
                                  { type: "warning" });
            return;
        }
        const search = this.env.searchModel;
        if (this.groupId) {
            search.deactivateGroup(this.groupId);
        }
        this.groupId = search.nextGroupId;
        // Условие сохранённого поиска показывается в строке поиска, в
        // отличие от условий панели: полей панели оно не заполняет, и без
        // видимой отметки выдача менялась молча — снять её было нечем.
        search.createNewFilters([{ description: saved.name, domain }]);
        await this.load();
        await this.countNow();
    }

    async dropSaved(saved) {
        await this.orm.call("coop.catalog", "coop_drop_search", [saved.id]);
        await this.loadSaved();
    }

    toggleSaved() {
        this.state.savedOpen = !this.state.savedOpen;
    }

    toggleOpen() {
        this.ui.open = !this.ui.open;
    }

    /** Свернуть или раскрыть панель; крестик шторки сюда не относится. */
    toggleFold(ev) {
        if (ev?.target?.closest(".o_coop_filters_close")) {
            return;
        }
        this.state.folded = !this.state.folded;
        const opened = readOpened();
        if (this.state.folded) {
            opened.delete(this.props.resModel);
        } else {
            opened.add(this.props.resModel);
        }
        try {
            browser.localStorage.setItem(OPEN_KEY, JSON.stringify([...opened]));
        } catch {
            // Не сохранилось — панель всё равно свернулась, просто забудется.
        }
    }
}
