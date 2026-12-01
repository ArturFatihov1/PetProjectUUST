/* PetCare — практика 7. Ядро: модальные окна, навигация, статусная строка */
(function () {
  "use strict";

  const $ = (sel, scope = document) => scope.querySelector(sel);
  const $$ = (sel, scope = document) => Array.from(scope.querySelectorAll(sel));
  const money = (n) => `${Number(n).toLocaleString("ru-RU")} \u20BD`;

  /* ---------- Статусная строка (Б6.5) ---------- */
  function setStatus(message, state = "success") {
    const bar = $("#statusbar");
    if (!bar) return;
    const text = $("#status-message", bar);
    if (text) text.textContent = message;
    bar.hidden = false;
    bar.dataset.state = state;
    bar.dataset.lastMessage = message;
  }
  window.petcareStatus = setStatus;

  const retry = $("[data-status-retry]");
  if (retry) {
    retry.addEventListener("click", () => setStatus("Повторная попытка выполнена. Все сервисы доступны.", "success"));
  }
  const statusClose = $("[data-status-close]");
  if (statusClose) {
    statusClose.addEventListener("click", () => {
      const bar = $("#statusbar");
      if (bar) bar.hidden = true;
    });
  }

  /* ---------- Модальные окна ---------- */
  function visibleModals() {
    return $$(".modal").filter((modal) => !modal.hidden);
  }

  function openModal(target) {
    const modal = typeof target === "string" ? $(target) : target;
    if (!modal) return;
    visibleModals().forEach((item) => { item.hidden = true; });
    modal.hidden = false;
    document.body.classList.add("modal-open");
    const focusable = modal.querySelector("[autofocus]") || modal.querySelector("input:not([type=hidden]), select, textarea, button");
    if (focusable) window.setTimeout(() => focusable.focus(), 0);
  }

  function closeModal(modal) {
    if (!modal) return;
    modal.hidden = true;
    if (!visibleModals().length) document.body.classList.remove("modal-open");
  }
  window.petcareOpenModal = openModal;
  window.petcareCloseModal = closeModal;

  document.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-open]");
    if (opener) {
      event.preventDefault();
      openModal(opener.getAttribute("data-open"));
      return;
    }
    const closer = event.target.closest("[data-close]");
    if (closer) {
      event.preventDefault();
      closeModal(closer.closest(".modal"));
      return;
    }
    if (event.target.classList.contains("modal__backdrop")) {
      closeModal(event.target.closest(".modal"));
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      const modals = visibleModals();
      if (modals.length) closeModal(modals[modals.length - 1]);
      $$(".dropdown__panel").forEach((panel) => { panel.hidden = true; });
    }
  });

  /* ---------- Выпадающие панели ---------- */
  $$("[data-dropdown-trigger]").forEach((trigger) => {
    trigger.addEventListener("click", (event) => {
      event.stopPropagation();
      const panel = trigger.parentElement.querySelector(".dropdown__panel");
      if (!panel) return;
      const willOpen = panel.hidden;
      $$(".dropdown__panel").forEach((item) => { item.hidden = true; });
      panel.hidden = !willOpen;
    });
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("[data-dropdown]")) {
      $$(".dropdown__panel").forEach((panel) => { panel.hidden = true; });
    }
  });

  /* ---------- Переключение экранов по hash ---------- */
  const views = $$("[data-view]");
  function showView(name) {
    if (!views.length) return;
    const selected = views.find((view) => view.dataset.view === name) || views[0];
    views.forEach((view) => view.classList.toggle("is-active", view === selected));
    $$("[data-view-link]").forEach((link) => {
      const active = link.dataset.viewLink === selected.dataset.view;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }
  function viewFromHash() {
    showView(window.location.hash.replace("#", ""));
  }
  if (views.length) {
    window.addEventListener("hashchange", viewFromHash);
    viewFromHash();
  }

  /* ---------- Вкладки ---------- */
  $$("[data-tabs]").forEach((tabs) => {
    tabs.addEventListener("click", (event) => {
      const button = event.target.closest("[data-tab]");
      if (!button) return;
      const scope = tabs.closest("[data-tab-scope]") || document;
      $$("[data-tab]", tabs).forEach((item) => item.classList.toggle("is-active", item === button));
      $$("[data-tab-panel]", scope).forEach((panel) => {
        panel.hidden = panel.dataset.tabPanel !== button.dataset.tab;
      });
    });
  });

  /* ---------- Демо-действия ---------- */
  document.addEventListener("click", (event) => {
    const action = event.target.closest("[data-demo-action]");
    if (!action) return;
    event.preventDefault();
    setStatus(action.dataset.demoAction, action.dataset.demoState || "success");
    const modal = action.closest(".modal");
    if (modal && action.dataset.keepOpen !== "true") closeModal(modal);
  });

  /* ---------- Выход ---------- */
  $$("[data-logout]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      try {
        [window.localStorage, window.sessionStorage].forEach((store) => {
          store.removeItem("petcare_user");
          store.removeItem("petcare_access_token");
        });
      } catch (error) { /* no-op */ }
      window.location.href = "index.html";
    });
  });

  /* ---------- Имена выбранных файлов ---------- */
  $$("[data-file-input]").forEach((input) => {
    input.addEventListener("change", () => {
      const label = input.closest("label") || input.parentElement;
      const target = label ? label.querySelector("[data-file-name]") : null;
      if (!target) return;
      target.textContent = input.files && input.files[0] ? input.files[0].name : target.dataset.emptyText || "Файл не выбран";
    });
  });

  /* ---------- Формы профиля ---------- */
  $$("[data-profile-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const modal = form.closest(".modal");
      if (modal) closeModal(modal);
      setStatus("Изменения профиля сохранены (демо).", "success");
    });
  });
})();
