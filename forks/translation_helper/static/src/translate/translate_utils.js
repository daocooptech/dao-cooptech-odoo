/** @odoo-module **/

import {signal} from "@odoo/owl";
import {TranslationDialog} from "@web/views/fields/translation/translation";
import {TranslateModel} from "@web/views/fields/translation/translation_model";

/**
 * Открыть штатный диалог перевода Odoo 20 для поля записи.
 * @param {Function} addDialog - dialog.add или useOwnedDialogs()
 * @param {Object} p - {resModel, resId, fieldName, fieldType, title, onSaved}
 */
export function openFieldTranslation(addDialog, {resModel, resId, fieldName, fieldType = "char", title, onSaved}) {
    const props = {
        Plugins: [TranslateModel],
        config: {
            field: signal({name: fieldName, type: fieldType}),
            resId: signal(resId),
            resModel: signal(resModel),
        },
    };
    if (title) {
        props.title = signal(title);
    }
    if (onSaved) {
        props.onSaved = signal(onSaved);
    }
    return addDialog(TranslationDialog, props);
}

export function editModelTranslate(env, title, model, id, reloadType) {
    openFieldTranslation((C, p) => env.services.dialog.add(C, p), {
        resModel: model,
        resId: id,
        fieldName: "arch_db",
        fieldType: "text",
        title,
        onSaved: async () => {
            env.bus.trigger("CLEAR-CACHES");
            await env.services.action.doAction({type: "ir.actions.client", tag: reloadType});
        },
    });
}
