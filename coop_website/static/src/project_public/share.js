/** Публичная страница проекта (№ 498): «Поделиться» и лента снимков.
 *
 * На телефоне — системное окно «Поделиться» (мессенджеры), на компьютере
 * его нет — ссылка копируется, и кнопка на две секунды говорит об этом.
 * Миниатюры меняют большой снимок без перезагрузки.
 */
document.addEventListener("click", async (ev) => {
    const share = ev.target.closest("[data-coop-share]");
    if (share) {
        const url = share.dataset.coopShare;
        const title = share.dataset.coopShareTitle || document.title;
        if (navigator.share && matchMedia("(pointer: coarse)").matches) {
            try {
                await navigator.share({ url, title });
            } catch {
                // Окно закрыли — ничего не делаем.
            }
            return;
        }
        const label = share.querySelector("span");
        try {
            await navigator.clipboard.writeText(url);
            if (label) {
                const text = label.textContent;
                label.textContent = "Ссылка скопирована";
                setTimeout(() => (label.textContent = text), 2000);
            }
        } catch {
            window.prompt("Ссылка на проект", url);
        }
        return;
    }
    const thumb = ev.target.closest(".coop-pp_thumb[data-src]");
    if (thumb) {
        const photo = document.querySelector("[data-coop-pp-photo]");
        if (photo) {
            photo.src = thumb.dataset.src;
        }
        for (const other of document.querySelectorAll(".coop-pp_thumb.is-active")) {
            other.classList.remove("is-active");
        }
        thumb.classList.add("is-active");
    }
});
