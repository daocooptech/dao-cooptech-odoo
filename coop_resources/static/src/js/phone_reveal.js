/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { Component, proxy, useProps } from "@odoo/owl";
import { CoopIcon } from "@coop_theme/js/icons";

/**
 * «Контакты» в карточке владельца объявления (владелец 06.12.2026).
 *
 * Две кнопки — «Написать» и «Позвонить», по нажатию выбор:
 *   Написать  → сообщение на платформе и мессенджеры владельца;
 *   Позвонить → «Показать номер» и те же мессенджеры (звонок через них).
 * Мессенджеров нет — выбирать не из чего: «Написать» сразу открывает
 * сообщение, «Позвонить» сразу показывает номер. «Только сообщения» —
 * просьба не звонить: «Позвонить» нет.
 *
 * Номер не лежит в данных страницы — приходит с сервера по нажатию и
 * встаёт на место кнопки ссылкой `tel:`. Мессенджеры и номер видны тем
 * же, кому разрешил владелец (`_coop_contact_allowed`).
 *
 * Ставится на `contact_messenger_list` — [{label, url}].
 */
export class CoopOwnerContacts extends Component {
    static template = "coop_resources.OwnerContacts";
    static components = { CoopIcon, Dropdown, DropdownItem };
    props = useProps(standardFieldProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ phone: false, loading: false });
    }

    get data() {
        return this.props.record.data;
    }

    get messengers() {
        return this.data.contact_messenger_list || [];
    }

    get canCall() {
        return this.data.contact_method !== "messages"
            && (this.data.owner_has_phone || this.messengers.length > 0);
    }

    get tel() {
        return "tel:" + (this.state.phone || "").replace(/[^\d+]/g, "");
    }

    message() {
        return this.action.doActionButton({
            type: "object",
            name: "action_message_owner",
            resModel: this.props.record.resModel,
            resId: this.props.record.resId,
        });
    }

    async reveal() {
        this.state.loading = true;
        try {
            this.state.phone = await this.orm.call(
                this.props.record.resModel, "coop_owner_phone", [[this.props.record.resId]]);
        } finally {
            this.state.loading = false;
        }
    }
}

registry.category("fields").add("coop_owner_contacts", {
    component: CoopOwnerContacts,
    supportedTypes: ["json"],
    fieldDependencies: [
        { name: "owner_has_phone", type: "boolean" },
        { name: "contact_method", type: "selection" },
    ],
});
