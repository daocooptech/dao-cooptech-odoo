/** Вход с публичной страницы проекта (№ 498).
 *
 * Гость нажал «Вложиться ресурсами», вошёл — и должен оказаться в
 * проекте с открытым окном участия. Одним действием движка это не
 * сделать: окно, открытое прямо по адресу, ложится на пустую страницу, и
 * после «Отмены» человек остаётся ни с чем (замер 01.12.2026). Поэтому
 * два шага: сперва страница проекта, поверх неё — то же окно, что у
 * кнопки «Участвовать».
 */
import { registry } from "@web/core/registry";

async function coopProjectPublicJoin(env, action) {
    const projectId = action.params && action.params.project_id;
    if (!projectId) {
        return;
    }
    await env.services.action.doAction("coop_projects.action_coop_projects", {
        clearBreadcrumbs: true,
        props: { resId: projectId },
        viewType: "form",
    });
    const join = await env.services.orm.call("coop.project", "action_contribute", [[projectId]]);
    if (join) {
        // Метод отдаёт действие как кнопке — без `views`; кнопке их
        // дописывает движок, здесь — сами.
        await env.services.action.doAction({ views: [[false, "form"]], ...join });
    }
}

registry.category("actions").add("coop_project_public_join", coopProjectPublicJoin);
