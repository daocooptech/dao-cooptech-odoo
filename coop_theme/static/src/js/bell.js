/** @odoo-module **/

import { Component, onWillStart, onWillUnmount, proxy, usePlugin, useProps } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { useDropdownState } from "@web/core/dropdown/dropdown_hooks";
import { deserializeDateTime } from "@web/core/l10n/dates";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { ActionPlugin } from "@web/webclient/actions/action_plugin";

/**
 * Колокол в шапке: сколько событий человек ещё не видел.
 *
 * Место и вид — из дизайн-макета: значок справа от поиска, число на
 * золотой плашке. Числа нет вовсе, когда считать нечего: нулевая плашка
 * сообщает ровно столько же, сколько её отсутствие, но тянет взгляд.
 *
 * Счётчик обновляется по шине: новое или прочитанное извещение шлёт
 * сигнал в личный канал получателя (`coop.notification._coop_ping`), и
 * число пересчитывается сразу. Своего канала заводить не нужно — личный
 * канал и живое соединение у каждого пользователя уже держит движок.
 * Опрос остаётся запасным, раз в пять минут: на случай обрыва
 * соединения, пока шина переподключается.
 */
export class CoopBell extends Component {
    static template = "coop_theme.Bell";
    static components = { Dropdown };
    props = useProps();

    setup() {
        this.orm = useService("orm");
        this.action = usePlugin(ActionPlugin);
        this.boot = useService("coopBoot");
        this.state = proxy({ count: 0, items: [], loading: false });
        // Выпадающий список последних извещений — как у сообщений
        // (задача владельца 08.10.2026); весь раздел — ссылкой внизу.
        this.dropdown = useDropdownState();

        // Первое число — из общего запуска: при открытии страницы
        // колокольчик спрашивал сервер отдельно, впереди раздела.
        // Дальше — по сигналу шины, опрос раз в пять минут — запасной.
        onWillStart(() => this.first());
        const stopListening = useService("bus_service").subscribe(
            "coop.notification/changed", () => this.refresh());
        this.timer = setInterval(() => this.refresh(), 5 * 60 * 1000);
        onWillUnmount(() => {
            clearInterval(this.timer);
            stopListening();
        });
    }

    async first() {
        try {
            this.state.count = (await this.boot.get()).unread || 0;
        } catch {
            this.state.count = 0;
        }
    }

    async refresh() {
        try {
            this.state.count = await this.orm.call(
                "coop.notification", "unread_count", []);
        } catch {
            // Колокол не имеет права уронить шапку: не сосчиталось —
            // значит, числа не будет, а платформа работает дальше.
            this.state.count = 0;
        }
    }

    async load() {
        this.state.loading = true;
        try {
            this.state.items = await this.orm.call("coop.notification", "coop_latest", []);
        } catch {
            this.state.items = [];
        } finally {
            this.state.loading = false;
        }
    }

    when(value) {
        return value ? deserializeDateTime(value).toRelative() : "";
    }

    async openItem(item) {
        this.dropdown.close();
        const action = await this.orm.call("coop.notification", "action_open", [[item.id]]);
        if (action) {
            await this.action.doAction(action);
        } else {
            this.open();
        }
        this.refresh();
    }

    async markAll() {
        await this.orm.call("coop.notification", "action_mark_all_read", []);
        for (const item of this.state.items) {
            item.is_read = true;
        }
        this.state.count = 0;
    }

    openAll() {
        this.dropdown.close();
        this.open();
    }

    // Имя латиницей намеренно: шаблонизатор OWL разбирает выражения
    // своим токенизатором, и кириллица в них не проходит вовсе —
    // «could not tokenize `() => this.открыть()`», после чего не
    // рисуется весь веб-клиент. В самом JavaScript русские имена
    // работают, и в остальном коде проекта они остаются; ограничение
    // касается только того, что вызывается из разметки.
    open() {
        // Со сбросом следа: извещения — самостоятельный раздел, и
        // приходят в него из любого места. Без сброса адрес копил
        // цепочку переходов и выглядел поломкой.
        this.action.doAction("coop_base.action_coop_notifications",
                             { clearBreadcrumbs: true });
        // Список прочитан не будет сам собой, но счётчик пересчитаем
        // после перехода: человек уже смотрит на события.
        setTimeout(() => this.refresh(), 1500);
    }
}

registry.category("systray").add(
    "coop_theme.bell", { Component: CoopBell }, { sequence: 20 });
