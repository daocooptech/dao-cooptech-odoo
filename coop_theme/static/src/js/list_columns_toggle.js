/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { useLayoutEffect } from "@web/owl2/utils";
import { ListRenderer } from "@web/views/list/list_renderer";

/**
 * Значок «Настроить столбцы» — наверх вправо, в панель над таблицей
 * (владелец 06.12.2026: «везде значок настройки таблицы размести сверху
 * справа, чтобы освободилось место»): в правый край строки пути
 * (`.o_coop_pagehead`, там справа пусто), а без неё — в правую часть
 * панели (`.o_control_panel_navigation`). Отдельной строкой не ставим:
 * она опускала таблицу на 36 px.
 *
 * Движок держит его в отдельном «липком» последнем столбце: столбец съедал
 * ширину у каждой таблицы, а при прокрутке вбок значок вставал поверх
 * последних заголовков («Сум≡»). Теперь блок значка переносится наверх,
 * а пустой столбец прячется классом.
 *
 * Только списки разделов: у таблицы внутри карточки (`isX2Many`) в этом
 * столбце кнопки удаления строк, и своей панели у неё нет. Нет панели —
 * значок остаётся, где был: готовый «портал» движка в этом случае падает.
 * Узел переносится, а не рисуется заново: меню и отметки столбцов
 * остаются у рендерера, движок дальше правит тот же узел на новом месте.
 */
patch(ListRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        useLayoutEffect(() => {
            const root = this.rootRef();
            if (!root || this.isX2Many) {
                return;
            }
            const action = root.closest(".o_action");
            const nav =
                action?.querySelector(".o_control_panel .o_coop_pagehead") ||
                action?.querySelector(".o_control_panel_navigation");
            const toggle = root.querySelector("th.o_list_actions_header > .o_optional_columns");
            if (nav && toggle) {
                toggle.classList.add("o_coop_columns_toggle");
                nav.append(toggle);
            }
            root.classList.toggle(
                "o_coop_columns_moved",
                Boolean(nav && nav.querySelector(":scope > .o_coop_columns_toggle"))
            );
        });
    },
});
