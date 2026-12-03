/**
 * Печатная форма (договор, акт) — во всю высоту документа.
 *
 * Где нет PDF-движка, отчёт показывается страницей в рамке (iframe) с
 * классом `h-100`: в движке рамка растягивается на высоту окна. Наша
 * оболочка прокручивает страницу целиком, у действия высота по
 * содержимому, и `h-100` от неё даёт рамке 150 px по умолчанию — от
 * договора видна только шапка (владелец 03.12.2026: «нет самого
 * договора»). Ставим рамке высоту её документа и следим за ней: картинки
 * и шрифты догружаются позже и меняют высоту.
 */
import { patch } from "@web/core/utils/patch";
import { ReportAction } from "@web/webclient/actions/reports/report_action";

patch(ReportAction.prototype, {
    onIframeLoaded(ev) {
        super.onIframeLoaded(...arguments);
        const iframe = ev.currentTarget;
        const doc = iframe.contentDocument;
        if (!doc || !doc.body) {
            return;
        }
        const fit = () => {
            // У `h-100` высота с !important — перебиваем так же.
            iframe.style.setProperty("height", `${doc.documentElement.scrollHeight}px`, "important");
        };
        fit();
        if (window.ResizeObserver) {
            new ResizeObserver(fit).observe(doc.body);
        }
    },
});
