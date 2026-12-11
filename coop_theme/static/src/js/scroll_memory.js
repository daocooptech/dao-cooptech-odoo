/** @odoo-module **/

import { browser } from "@web/core/browser/browser";

/**
 * Где кончился лист — по адресу экрана.
 *
 * В Odoo положение прокрутки запоминает сам вид: он кладёт его в состояние
 * представления и возвращает, когда страница открывается снова. Здесь это
 * не работает, и причина не в мелочи: у платформы прокручивается общий слой
 * (`.o_coop_main`, на узком экране `.o_coop_layout`), а не контейнер вида,
 * который движок имеет в виду. Вид сохраняет прокрутку своего контейнера —
 * она всегда ноль, — и при возврате из карточки в каталог лист начинался
 * с начала (владелец 06.12.2026: «что бы не приходилось мотать каждый раз
 * с начала»).
 *
 * Поэтому запоминаем сами: адрес экрана → положение листа. Адрес, а не
 * запись в истории, — потому что «назад» возвращает ровно тот же адрес, а
 * вместе с ним и подгруженные записи: страница каталога и порядок остаются
 * прежними, не хватало только прокрутки.
 *
 * Запоминаем не «на каждом движении», а в двух точках: когда лист
 * прокрутился и когда экран уходит. Одного движения мало: при смене
 * экрана движок и сам двигает лист — обрезает его под новую, короткую
 * страницу, — и такая прокрутка, записанная на лету, затирает настоящее
 * место (измерено 11.12.2026: из 1500 оставалось 1162, а после возврата
 * ноль). Поэтому во время перехода запись молчит.
 *
 * Память живёт в самой вкладке и до перезагрузки: за её пределами
 * положение прокрутки не обещано никому, а после перезагрузки браузер и
 * сам ставит лист наверх.
 */
const PLACES = [".o_coop_layout", ".o_coop_main"];

// Сколько адресов помним. Каталог за день — это десятки адресов; сотня
// занимает считанные килобайты, но бесконечно расти памяти нечего.
const MAX_PAGES = 100;

const memory = new Map();

// Адрес экрана, который сейчас на экране. Не `location`: при переходе по
// кнопке «назад» адрес меняется раньше, чем уходит прежнее содержимое, и
// ещё не пришедшая страница успела бы записать чужое место под своим
// адресом.
let activeAddress = address();

// Идёт смена экрана: движок уже объявил новую страницу, а разметка ещё
// прежняя. Всё, что лист сделает в этот промежуток, — не место человека.
let switching = false;
let switchTimer = 0;

// Сколько возвратов идёт прямо сейчас. Пока идёт, прокрутку не записываем:
// возврат ставит лист на большое место, лист его пока обрезает до своего
// роста, и эта обрезанная середина не должна затереть запомненное.
let restoring = 0;

// Номер возврата. Пока лист догоняет нужное место, человек может уйти на
// другую страницу — и прежний возврат обязан замолчать, а не тянуть лист
// новой страницы к чужому месту.
let generation = 0;

function address() {
    return `${browser.location.pathname}${browser.location.search}`;
}

function findBox(selector) {
    return document.querySelector(selector);
}

function write(place, top) {
    const entry = memory.get(activeAddress) || {};
    if (entry[place] === top) {
        return;
    }
    entry[place] = top;
    memory.delete(activeAddress);
    memory.set(activeAddress, entry);
    while (memory.size > MAX_PAGES) {
        memory.delete(memory.keys().next().value);
    }
}

/** Запомнить, где стоит лист сейчас. */
function snapshot() {
    const tops = {};
    for (const selector of PLACES) {
        const box = findBox(selector);
        if (box) {
            tops[selector] = box.scrollTop;
        }
    }
    return tops;
}

/** Лист прокрутился — запоминаем место человека. */
export function coopRememberScroll(ev) {
    if (switching || restoring) {
        return;
    }
    const box = ev.target;
    if (!(box instanceof Element)) {
        return;
    }
    const place = PLACES.find((selector) => box.matches(selector));
    if (!place) {
        return;
    }
    write(place, box.scrollTop);
}

/** Экран уходит: последний шанс запомнить место — содержимое ещё на месте. */
export function coopPageLeaving() {
    for (const [place, top] of Object.entries(snapshot())) {
        write(place, top);
    }
    switching = true;
    browser.clearTimeout(switchTimer);
    // Переход не удался — не молчать же до перезагрузки.
    switchTimer = browser.setTimeout(() => {
        switching = false;
    }, 3000);
}

/** Новый экран встал: с этого мига запись снова про него. */
export function coopPageMounted() {
    switching = false;
    browser.clearTimeout(switchTimer);
    activeAddress = address();
    restore();
}

/**
 * Поставить лист туда, где его оставили.
 *
 * Записи каталога приезжают с сервера уже после того, как страница встала
 * на экран, — до них лист короткий, и большое положение прокрутки
 * обрезается до своего роста. Поэтому не одно присваивание, а несколько
 * кадров подряд: ждём, пока лист дорастёт.
 *
 * Если человек в это время сам крутит — уступаем ему сразу: возвращать
 * лист из-под руки хуже, чем не возвращать вовсе.
 */
function restore() {
    // Снимок, а не ссылка на запись: во время возврата в неё могут прийти
    // другие числа, и тогда лист поедет не туда, куда его просили.
    const saved = { ...(memory.get(activeAddress) || {}) };
    const started = performance.now();
    const mine = ++generation;
    let finished = false;
    restoring += 1;

    // Уборка — одна на все исходы: дошли, не дождались, уступили человеку,
    // ушли на другую страницу. Счётчик возвратов обязан вернуться в ноль
    // при любом из них, иначе запись прокрутки замолчит навсегда.
    const cleanup = () => {
        if (finished) {
            return;
        }
        finished = true;
        restoring = Math.max(0, restoring - 1);
        window.removeEventListener("wheel", cleanup, true);
        window.removeEventListener("touchstart", cleanup, true);
        window.removeEventListener("keydown", cleanup, true);
        window.removeEventListener("pointerdown", cleanup, true);
    };
    // Человек взялся за лист сам — уступаем сразу.
    window.addEventListener("wheel", cleanup, { capture: true, passive: true });
    window.addEventListener("touchstart", cleanup, { capture: true, passive: true });
    window.addEventListener("keydown", cleanup, true);
    window.addEventListener("pointerdown", cleanup, true);

    const step = () => {
        if (finished || mine !== generation) {
            cleanup();
            return;
        }
        let waiting = false;
        for (const selector of PLACES) {
            const box = findBox(selector);
            if (!box) {
                continue;
            }
            const top = saved[selector] || 0;
            if (!top) {
                if (box.scrollTop !== 0) {
                    box.scrollTop = 0;
                }
                continue;
            }
            if (Math.abs(box.scrollTop - top) > 2) {
                box.scrollTop = top;
                // Прокрутка ставится, но лист может быть ещё короче нужного:
                // записи каталога приезжают не сразу.
                waiting = waiting || Math.abs(box.scrollTop - top) > 2;
            }
        }
        if (!waiting || performance.now() - started > 4000) {
            cleanup();
            return;
        }
        browser.requestAnimationFrame(step);
    };
    browser.requestAnimationFrame(step);
}
