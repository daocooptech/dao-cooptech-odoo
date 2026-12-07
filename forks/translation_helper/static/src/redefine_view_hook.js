/** @odoo-module **/
// Odoo 20: useSetupView удалён, а заплатка экспорта не доходит до контроллеров
// (имя забирается при загрузке модуля). Категорию «view» меню переводчика
// включаем в setup компонента View — после useSubEnv в нём есть env.config.
import {View} from "@web/views/view";
import {patch} from "@web/core/utils/patch";
import {user} from "@web/core/user";
import {useTranslateCategory} from "@translation_helper/translate/translate_context";

patch(View.prototype, {
    setup() {
        super.setup(...arguments);
        if (user.isSystem) {
            useTranslateCategory("view", {component: this});
        }
    },
});
