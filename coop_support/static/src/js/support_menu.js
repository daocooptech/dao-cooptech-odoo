/** @odoo-module **/

import { markup, proxy } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";
import { CoopFooter } from "@coop_theme/js/shell";
import { CoopReportDialog, coopCapturePage } from "./report_dialog";

/**
 * «Сообщить об ошибке», «Мои обращения», «Обращения» — пунктами в меню
 * учётной записи (решение 713, набросок — доска Entry холста № 478).
 * Шапку не трогаем, плавающей кнопки нет (решение 656).
 *
 * Счётчики: у «Моих обращений» — обращения с непрочитанным ответом,
 * у «Обращений» (только поддержке) — открытые без исполнителя. Меню
 * рисует пункты при каждом открытии, поэтому счётчик берётся из
 * последнего замера, а новый замер запускается тут же.
 */
const supportCounts = {
    dependencies: ["orm"],
    start(env, { orm }) {
        const state = proxy({ is_support: false, mine: 0, queue: 0 });
        let pending = null;
        async function refresh() {
            if (pending) {
                return pending;
            }
            pending = orm
                .call("coop.support.ticket", "coop_support_counts", [])
                .then((counts) => Object.assign(state, counts))
                .catch(() => {})
                .finally(() => (pending = null));
            return pending;
        }
        refresh();
        return { state, refresh };
    },
};
registry.category("services").add("coop_support_counts", supportCounts);

function withCount(label, count) {
    if (!count) {
        return label;
    }
    return markup(
        `${label}<span class="badge rounded-pill text-bg-primary ms-2">${count}</span>`
    );
}

/**
 * Открыть окно «Сообщить об ошибке»: сперва снимок страницы (окно в кадр
 * не попадает), затем окно с тем, что знаем о странице.
 */
export async function coopOpenReport(env) {
    const action = env.services.action;
    const controller = action.currentController;
    const section = controller?.displayName || controller?.action?.name || "";
    const shot = (await coopCapturePage()) || "";
    env.services.dialog.add(CoopReportDialog, {
        shot,
        page: {
            url: window.location.pathname + window.location.search,
            windowSize: `${window.innerWidth} × ${window.innerHeight}`,
            browser: navigator.userAgent,
            section,
            errors: env.services.coop_console_errors?.list() || [],
        },
    });
}

const items = registry.category("user_menuitems");

items.add("coop_support_report", (env) => ({
    type: "item",
    id: "coop_support_report",
    description: "Сообщить об ошибке",
    callback: () => coopOpenReport(env),
    sequence: 55,
}));

items.add("coop_support_mine", (env) => {
    const counts = env.services.coop_support_counts;
    counts.refresh();
    return {
        type: "item",
        id: "coop_support_mine",
        description: withCount("Мои обращения", counts.state.mine),
        callback: () => env.services.action.doAction("coop_support.action_coop_my_tickets", {
            clearBreadcrumbs: true,
        }),
        sequence: 56,
    };
});

items.add("coop_support_queue", (env) => {
    const counts = env.services.coop_support_counts;
    return {
        type: "item",
        id: "coop_support_queue",
        hide: !counts.state.is_support,
        description: withCount("Обращения", counts.state.queue),
        callback: () => env.services.action.doAction("coop_support.action_coop_support_queue", {
            clearBreadcrumbs: true,
        }),
        sequence: 57,
    };
});

// Ссылка «сообщить об ошибке» в подвале кабинета открывает то же окно.
patch(CoopFooter.prototype, {
    coopReportBug() {
        return coopOpenReport(this.env);
    },
});
