/** @odoo-module **/
import * as envModule from "@web/env";
import {patch} from "@web/core/utils/patch";
import {session} from "@web/session";
import {user} from "@web/core/user";

// Режим переводчика — только в режиме администратора (группа «Настройки»).
// odoo.translate — включены ли значки перевода у полей и пунктов меню;
// флаг берём из session_info (шаблон слоя его на 20 не видит).
odoo.translate = user.isSystem ? session.bundle_params?.translate || "" : "";

const originalMakeEnv = envModule.makeEnv;

patch(envModule, {
    async makeEnv() {
        const env = await originalMakeEnv(...arguments);
        env.translate = odoo.translate;
        return env;
    },
});
