/** @odoo-module **/

import {Component, types, useProps} from "@odoo/owl";
import {useOwnedDialogs, useService} from "@web/core/utils/hooks";
import {openFieldTranslation} from "@translation_helper/translate/translate_utils";

/**
 * @param {Object} env - OWL environment from the component (this.env)
 * @returns {Function} openTranslationDialog
 */
export function useTranslationDialog(env) {
    const addDialog = useOwnedDialogs();

    async function openTranslationDialog({name, id}) {
        openFieldTranslation(addDialog, {
            resModel: "ir.ui.menu",
            resId: id,
            fieldName: "name",
            title: name,
            onSaved: async () => {
                env.bus.trigger("CLEAR-CACHES");
                await env.services.action.doAction({type: "ir.actions.client", tag: "reload"});
            },
        });
    }

    return openTranslationDialog;
}

export class MenuTranslationButton extends Component {
    props = useProps({menuXmlId: types.string()});

    setup() {
        this.orm = useService("orm");
        this.translationDialog = useTranslationDialog(this.env);
    }

    async onClick() {
        const xmlId = this.props.menuXmlId;
        const [module, name] = xmlId.split(".");
        if (!module || !name) {
            console.error("Неверный формат menuXmlId");
            return;
        }

        try {
            const [menuIdRecord] = await this.orm.searchRead(
                "ir.model.data",
                [
                    ["model", "=", "ir.ui.menu"],
                    ["name", "=", name],
                    ["module", "=", module],
                ],
                ["res_id"]
            );

            if (!menuIdRecord) {
                console.error("Меню не найдено по XML ID");
                return;
            }

            const menuId = menuIdRecord.res_id;
            const [menuRecord] = await this.orm.searchRead("ir.ui.menu", [["id", "=", menuId]], ["id", "name", "action"]);

            if (!menuRecord) {
                console.error("Запись меню не найдена");
                return;
            }

            this.translationDialog({
                name: menuRecord.name,
                id: menuRecord.id,
            });
        } catch (error) {
            console.error("Ошибка при получении меню:", error);
        }
    }
}

MenuTranslationButton.template = "translation_helper.MenuTranslationButton";
