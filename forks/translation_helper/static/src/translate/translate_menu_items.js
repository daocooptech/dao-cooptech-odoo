/** @odoo-module **/

import {browser} from "@web/core/browser/browser";
import {registry} from "@web/core/registry";

function toggleFieldIcons() {
    const on = Boolean(odoo.translate);
    return {
        type: "item",
        description: on ? "Скрыть значки перевода у полей" : "Показать значки перевода у полей",
        callback: () => {
            const url = new URL(browser.location.href);
            url.searchParams.set("translate", on ? "0" : "1");
            browser.location.href = url.href;
        },
        sequence: 450,
    };
}

registry.category("translate").category("default").add("toggleFieldIcons", toggleFieldIcons);
