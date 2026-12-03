/**
 * «Упс!» при уходе со вкладки, пока форма ещё грузится.
 *
 * Перед скрытием вкладки форма движка сохраняет изменения и для этого
 * смотрит поля записи (`form_controller.js`, `beforeVisibilityChange`).
 * Если вкладку скрыли раньше, чем запись загрузилась, записи ещё нет —
 * «Cannot read properties of undefined (reading 'activeFields')» и окно
 * «Упс!». Сохранять в этот момент нечего, поэтому просто выходим.
 */
import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";

patch(FormController.prototype, {
    async beforeVisibilityChange() {
        if (!this.model.root) {
            return;
        }
        return super.beforeVisibilityChange(...arguments);
    },
});
