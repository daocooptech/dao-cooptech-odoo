/**
 * После выкатки — свежие формы без ручного обновления страницы.
 *
 * Описания форм, меню и действий браузер держит в своём кэше (IndexedDB
 * `rpc`, `webclient_menu`) с меткой версии модулей `session.registry_hash`.
 * При загрузке страницы движок сам стирает кэш со старой меткой, но
 * вкладка, открытая до выкатки, живёт со старой меткой и показывает
 * старые формы, пока её не обновят (владелец 02.12.2026: «сбрасывать»).
 *
 * Служба сверяет метку с сервером, когда человек возвращается на
 * вкладку, и раз в пять минут. Разошлась — страница перезагружается
 * (кэш с новой меткой движок соберёт заново). Перезагрузка ждёт, пока
 * человек ничего не вводит: несохранённая форма, открытое окно или поле
 * в фокусе — тогда до следующей проверки.
 */
import { registry } from "@web/core/registry";
import { session } from "@web/session";

const PERIOD = 5 * 60 * 1000;

function busy() {
    const active = document.activeElement;
    const typing = active && (active.isContentEditable
        || ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName));
    return Boolean(typing || document.querySelector(".o_form_dirty, .modal"));
}

export const coopVersionWatchService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        const known = session.registry_hash;
        if (!known) {
            return;
        }
        let stale = false;
        let checking = false;

        function reload() {
            // Заголовок прежнего действия движок восстанавливает из
            // sessionStorage даже после стирания кэша — убираем и его.
            try {
                sessionStorage.removeItem("current_action");
                sessionStorage.removeItem("current_state");
            } catch {
                // Хранилище закрыто — перезагрузки хватит.
            }
            window.location.reload();
        }

        async function check() {
            if (document.hidden || checking) {
                return;
            }
            if (!stale) {
                checking = true;
                try {
                    stale = (await orm.silent.call("coop.shell", "registry_hash", [])) !== known;
                } catch {
                    // Сервер обновляется или нет сети — спросим в следующий раз.
                } finally {
                    checking = false;
                }
            }
            if (stale && !busy()) {
                reload();
            }
        }

        document.addEventListener("visibilitychange", check);
        setInterval(check, PERIOD);
    },
};

registry.category("services").add("coopVersionWatch", coopVersionWatchService);
