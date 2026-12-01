/** @odoo-module **/

import { registry } from "@web/core/registry";

/**
 * Последние ошибки страницы — для «Технических сведений» обращения (№ 478).
 * Ловим необработанные ошибки, отклонённые обещания и console.error; держим
 * десять последних, по строке на ошибку, без стека.
 */
const LIMIT = 10;

const consoleErrors = {
    start() {
        const errors = [];
        const push = (text) => {
            const line = String(text || "").split("\n")[0].slice(0, 300);
            if (!line) {
                return;
            }
            const time = new Date().toTimeString().slice(0, 8);
            errors.push(`${time} ${line}`);
            if (errors.length > LIMIT) {
                errors.shift();
            }
        };
        window.addEventListener("error", (ev) => push(ev.message || ev.error));
        window.addEventListener("unhandledrejection", (ev) =>
            push(ev.reason?.message || ev.reason)
        );
        const original = console.error;
        console.error = function (...args) {
            push(args.map((a) => (a instanceof Error ? a.message : String(a))).join(" "));
            return original.apply(this, args);
        };
        return { list: () => [...errors] };
    },
};
registry.category("services").add("coop_console_errors", consoleErrors);
