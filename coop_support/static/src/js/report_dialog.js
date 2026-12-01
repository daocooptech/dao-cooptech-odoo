/** @odoo-module **/

import { Component, onMounted, proxy, signal, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { useService } from "@web/core/utils/hooks";
import { toCanvas } from "@coop_support/lib/html_to_image";

/**
 * Окно «Сообщить об ошибке» (№ 478, кусок 2; разбор ux-ui-designer 01.12.2026).
 *
 * Страница снимается до открытия окна, так что окно в кадр не попадает.
 * Поверх снимка — «Карандаш / Рамка / Ластик» и «Отменить», цвет один —
 * `--coop-error`. Пометки хранятся штрихами и при отправке впечатываются
 * в снимок. Состояния: снимок не вышел, отправка, отправлено, ошибка.
 */

const MAX_WIDTH = 1600;

/** Снимок страницы без окон поверх; null — не вышло. */
export async function coopCapturePage() {
    const node = document.body;
    const ratio = Math.min(1, MAX_WIDTH / Math.max(1, window.innerWidth));
    try {
        const canvas = await toCanvas(node, {
            width: window.innerWidth,
            height: window.innerHeight,
            pixelRatio: ratio,
            cacheBust: false,
            skipFonts: true,
            filter: (el) =>
                !(el.classList && (el.classList.contains("o_dialog") ||
                    el.classList.contains("o-overlay-container") ||
                    el.classList.contains("o_notification_manager") ||
                    el.classList.contains("o_popover") ||
                    el.classList.contains("tooltip"))) &&
                el.tagName !== "IFRAME",
        });
        return canvas.toDataURL("image/png");
    } catch {
        return null;
    }
}

function loadImage(src) {
    return new Promise((resolve, reject) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.onerror = reject;
        img.src = src;
    });
}

export class CoopReportDialog extends Component {
    static components = { Dialog };
    static template = "coop_support.ReportDialog";
    props = useProps(["close", "shot", "page"]);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.canvasRef = signal.ref();
        this.fileRef = signal.ref();
        this.state = proxy({
            shot: this.props.shot || null,
            withShot: true,
            tool: "pen",
            strokes: [],
            text: "",
            withTech: true,
            techOpen: false,
            status: "edit", // edit | sending | sent | error
            error: "",
            ticket: null,
            retrying: false,
            ratio: 0,
        });
        this.drawing = null;
        this.size = { w: 0, h: 0 };
        onMounted(() => this.prepareCanvas());
    }

    get facts() {
        const p = this.props.page;
        return [
            ["Страница", p.url],
            ["Раздел", p.section || "—"],
            ["Окно", p.windowSize],
            ["Браузер", p.browser],
            ["Ошибки консоли", p.errors.length ? p.errors.join("\n") : "нет"],
        ];
    }

    /** Пропорция снимка — CSS сужает рамку, чтобы снимок не был выше доли окна. */
    get canvasStyle() {
        return this.state.ratio ? `--coop-shot-ratio: ${this.state.ratio.toFixed(4)}` : "";
    }

    get canSend() {
        return this.state.text.trim() && this.state.status !== "sending";
    }

    // ------------------------------------------------------------------
    // Холст

    async prepareCanvas() {
        if (!this.state.shot || !this.canvasRef()) {
            return;
        }
        const img = await loadImage(this.state.shot);
        this.image = img;
        this.size = { w: img.naturalWidth, h: img.naturalHeight };
        this.state.ratio = this.size.w / Math.max(1, this.size.h);
        const canvas = this.canvasRef();
        canvas.width = this.size.w;
        canvas.height = this.size.h;
        this.redraw();
    }

    point(ev) {
        const rect = this.canvasRef().getBoundingClientRect();
        return {
            x: ((ev.clientX - rect.left) / rect.width) * this.size.w,
            y: ((ev.clientY - rect.top) / rect.height) * this.size.h,
        };
    }

    get lineWidth() {
        return Math.max(3, Math.round(this.size.w / 400));
    }

    paint(ctx, strokes) {
        const color = getComputedStyle(document.documentElement)
            .getPropertyValue("--coop-error").trim() || "#d64545";
        ctx.strokeStyle = color;
        ctx.lineWidth = this.lineWidth;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        for (const s of strokes) {
            ctx.beginPath();
            if (s.tool === "rect") {
                const [a, b] = s.points;
                ctx.rect(a.x, a.y, b.x - a.x, b.y - a.y);
            } else {
                s.points.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
            }
            ctx.stroke();
        }
    }

    redraw() {
        const canvas = this.canvasRef();
        if (!canvas) {
            return;
        }
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        const strokes = this.drawing ? [...this.state.strokes, this.drawing] : this.state.strokes;
        this.paint(ctx, strokes);
    }

    /** Ластик убирает штрих, который ближе всего к точке касания. */
    erase(p) {
        const reach = this.lineWidth * 4;
        const near = (q) => Math.hypot(q.x - p.x, q.y - p.y) <= reach;
        const hit = [...this.state.strokes].reverse().find((s) => {
            if (s.tool === "rect") {
                const [a, b] = s.points;
                const [x1, x2] = [Math.min(a.x, b.x), Math.max(a.x, b.x)];
                const [y1, y2] = [Math.min(a.y, b.y), Math.max(a.y, b.y)];
                const inX = p.x >= x1 - reach && p.x <= x2 + reach;
                const inY = p.y >= y1 - reach && p.y <= y2 + reach;
                const onEdge = Math.min(Math.abs(p.x - x1), Math.abs(p.x - x2)) <= reach ||
                    Math.min(Math.abs(p.y - y1), Math.abs(p.y - y2)) <= reach;
                return inX && inY && onEdge;
            }
            return s.points.some(near);
        });
        if (hit) {
            this.state.strokes = this.state.strokes.filter((s) => s !== hit);
            this.redraw();
        }
    }

    onPointerDown(ev) {
        if (this.state.status !== "edit" && this.state.status !== "error") {
            return;
        }
        ev.preventDefault();
        ev.target.setPointerCapture?.(ev.pointerId);
        const p = this.point(ev);
        if (this.state.tool === "eraser") {
            this.erasing = true;
            this.erase(p);
            return;
        }
        this.drawing = { tool: this.state.tool, points: this.state.tool === "rect" ? [p, p] : [p] };
    }

    onPointerMove(ev) {
        if (this.erasing) {
            this.erase(this.point(ev));
            return;
        }
        if (!this.drawing) {
            return;
        }
        const p = this.point(ev);
        if (this.drawing.tool === "rect") {
            this.drawing.points[1] = p;
        } else {
            this.drawing.points.push(p);
        }
        this.redraw();
    }

    onPointerUp() {
        this.erasing = false;
        if (!this.drawing) {
            return;
        }
        const s = this.drawing;
        this.drawing = null;
        const [a, b] = s.points;
        const tiny = s.tool === "rect" && Math.abs(b.x - a.x) < 4 && Math.abs(b.y - a.y) < 4;
        if (!tiny) {
            this.state.strokes = [...this.state.strokes, s];
        }
        this.redraw();
    }

    setTool(tool) {
        this.state.tool = tool;
    }

    undo() {
        this.state.strokes = this.state.strokes.slice(0, -1);
        this.redraw();
    }

    toggleShot() {
        this.state.withShot = !this.state.withShot;
        if (this.state.withShot) {
            // холст снова в разметке — перерисовать после отрисовки
            requestAnimationFrame(() => this.prepareCanvas());
        }
    }

    // ------------------------------------------------------------------
    // Снимок не вышел

    async retry() {
        this.state.retrying = true;
        const shot = await coopCapturePage();
        this.state.retrying = false;
        if (shot) {
            this.state.shot = shot;
            this.state.strokes = [];
            requestAnimationFrame(() => this.prepareCanvas());
        }
    }

    pickFile() {
        this.fileRef()?.click();
    }

    onFile(ev) {
        const file = ev.target.files?.[0];
        if (!file || !file.type.startsWith("image/")) {
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            this.state.shot = reader.result;
            this.state.withShot = true;
            this.state.strokes = [];
            requestAnimationFrame(() => this.prepareCanvas());
        };
        reader.readAsDataURL(file);
    }

    // ------------------------------------------------------------------
    // Отправка

    /** Снимок с впечатанными пометками, base64 без префикса. */
    composeShot() {
        if (!this.state.shot || !this.state.withShot || !this.image) {
            return false;
        }
        const out = document.createElement("canvas");
        out.width = this.size.w;
        out.height = this.size.h;
        const ctx = out.getContext("2d");
        ctx.drawImage(this.image, 0, 0);
        this.paint(ctx, this.state.strokes);
        return out.toDataURL("image/png").split(",")[1];
    }

    async send() {
        if (!this.canSend) {
            return;
        }
        const text = this.state.text.trim();
        const firstLine = text.split("\n")[0];
        const summary = firstLine.length > 90 ? firstLine.slice(0, 87).trimEnd() + "…" : firstLine;
        const p = this.props.page;
        const vals = {
            summary,
            description: text,
            page_url: p.url,
            section: p.section,
        };
        if (this.state.withTech) {
            Object.assign(vals, {
                window_size: p.windowSize,
                browser: p.browser,
                console_errors: p.errors.join("\n") || false,
            });
        }
        const shot = this.composeShot();
        if (shot) {
            vals.screenshot = shot;
        }
        this.state.status = "sending";
        this.state.error = "";
        try {
            const [id] = await this.orm.create("coop.support.ticket", [vals]);
            const [ticket] = await this.orm.read("coop.support.ticket", [id], ["name"]);
            this.state.ticket = ticket;
            this.state.status = "sent";
            this.env.services.coop_support_counts?.refresh();
        } catch (e) {
            this.state.status = "error";
            this.state.error = e?.data?.message || e?.message ||
                "Связь прервалась. Текст и пометки сохранены — отправьте ещё раз.";
        }
    }

    openTicket() {
        const id = this.state.ticket.id;
        this.props.close();
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "coop.support.ticket",
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}
