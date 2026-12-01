/* PetCare — практика 7. Логика экранов ролей */
(function () {
  "use strict";

  const $ = (sel, scope = document) => scope.querySelector(sel);
  const $$ = (sel, scope = document) => Array.from(scope.querySelectorAll(sel));
  const money = (n) => `${Number(n).toLocaleString("ru-RU")} \u20BD`;
  const status = window.petcareStatus || function () {};
  const openModal = window.petcareOpenModal || function () {};
  const closeModal = window.petcareCloseModal || function () {};
  const today = new Date();

  function formatDate(value) {
    if (!value) return "—";
    const parts = value.split("-");
    if (parts.length !== 3) return value;
    return `${parts[2]}.${parts[1]}.${parts[0]}`;
  }

  function formatToday() {
    const d = String(today.getDate()).padStart(2, "0");
    const m = String(today.getMonth() + 1).padStart(2, "0");
    return `${d}.${m}.${today.getFullYear()}`;
  }

  function setText(selector, value) {
    const node = $(selector);
    if (node) node.textContent = value;
  }

  /* ======================================================================
     ВЛАДЕЛЕЦ ПИТОМЦА
     ====================================================================== */
  if ($('[data-page="owner"]')) {
    let currentOrder = { service: "Выгул собаки", provider: "Иван П.", price: 1000, unit: "2 часа", icon: "i-paw" };
    let reviewButton = null;
    let nextOrderId = 132;

    function fillOrder() {
      setText("#order-service-name", currentOrder.service);
      setText("#order-provider", currentOrder.provider + " · рейтинг " + (currentOrder.rating || "4.9"));
      setText("#order-unit", currentOrder.unit);
      setText("#order-price", money(currentOrder.price));
      setText("#order-service-price", money(currentOrder.price));
      setText("#order-total", money(currentOrder.price + 50));
      setText("#pay-total", money(currentOrder.price + 50));
      const icon = $("#order-service-icon");
      if (icon) icon.className = "icon " + (currentOrder.icon || "i-paw");
      const payLabel = $("#pay-submit");
      if (payLabel) payLabel.textContent = "Оплатить " + money(currentOrder.price + 50);
    }

    $$("[data-order-service]").forEach((button) => {
      button.addEventListener("click", () => {
        currentOrder = {
          service: button.dataset.orderService,
          provider: button.dataset.orderProvider,
          price: Number(button.dataset.orderPrice),
          unit: button.dataset.orderUnit,
          icon: button.dataset.orderIcon || "i-paw",
          rating: button.dataset.orderRating || "4.9"
        };
        fillOrder();
        const error = $("#pay-error");
        if (error) error.hidden = true;
        const simulate = $("#simulate-payment-error");
        if (simulate) simulate.checked = false;
        openModal("#order-modal");
      });
    });

    const toPayment = $("#to-payment");
    if (toPayment) {
      toPayment.addEventListener("click", () => {
        closeModal($("#order-modal"));
        fillOrder();
        openModal("#payment-modal");
      });
    }

    const paymentForm = $("#payment-form");
    if (paymentForm) {
      paymentForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const simulate = $("#simulate-payment-error");
        const error = $("#pay-error");
        if (simulate && simulate.checked) {
          if (error) error.hidden = false;
          status("Ошибка платёжного шлюза: недостаточно средств. Заказ сохранён, попробуйте другую карту.", "error");
          return;
        }
        closeModal($("#payment-modal"));
        addPaidOrder();
        status("Оплата прошла успешно. Заказ №" + nextOrderId + " оплачен и ожидает исполнителя.", "success");
        window.location.hash = "orders";
      });
    }

    function addPaidOrder() {
      const list = $("#orders-list");
      const template = $("#new-order-template");
      if (!list || !template) return;
      const node = template.content.cloneNode(true);
      const id = "№" + nextOrderId;
      node.querySelectorAll("[data-field]").forEach((field) => {
        const key = field.dataset.field;
        if (key === "id") field.textContent = id;
        if (key === "service") field.textContent = currentOrder.service;
        if (key === "provider") field.textContent = currentOrder.provider;
        if (key === "price") field.textContent = money(currentOrder.price + 50);
        if (key === "address") field.textContent = ($("#order-address") && $("#order-address").value) || "ул. Ленина, 15";
        if (key === "date") field.textContent = formatDate(($("#order-date") && $("#order-date").value) || "") + ", " + (($("#order-time") && $("#order-time").value) || "14:00–16:00");
      });
      list.prepend(node);
      nextOrderId += 1;
      updateOrdersCount();
    }

    function updateOrdersCount() {
      const cards = $$("#orders-list .order-card");
      $$("[data-order-count]").forEach((node) => { node.textContent = cards.length; });
    }

    const serviceSearch = $("#service-search");
    const serviceCategory = $("#service-category");
    function filterServices() {
      const query = serviceSearch ? serviceSearch.value.trim().toLowerCase() : "";
      const category = serviceCategory ? serviceCategory.value : "all";
      let visible = 0;
      $$("#service-grid .service-card").forEach((card) => {
        const matchesQuery = !query || (card.dataset.serviceName || "").toLowerCase().includes(query);
        const matchesCategory = category === "all" || card.dataset.serviceCategory === category;
        card.hidden = !(matchesQuery && matchesCategory);
        if (!card.hidden) visible += 1;
      });
      const counter = $("#service-count");
      if (counter) counter.textContent = "Показано " + visible + " из 24 услуг";
    }
    if (serviceSearch) serviceSearch.addEventListener("input", filterServices);
    if (serviceCategory) serviceCategory.addEventListener("change", filterServices);

    $$("[data-order-filter]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const value = chip.dataset.orderFilter;
        $$("[data-order-filter]").forEach((item) => item.classList.toggle("is-active", item === chip));
        $$("#orders-list .order-card").forEach((card) => {
          card.hidden = value !== "all" && card.dataset.orderState !== value;
        });
      });
    });

    document.addEventListener("click", (event) => {
      const review = event.target.closest("[data-open-review]");
      if (!review) return;
      reviewButton = review;
      setText("#review-order-label", "Заказ " + review.dataset.orderId + " · " + review.dataset.orderService);
      const stars = $$("#review-form .stars-input input");
      if (stars[0]) stars[0].checked = true;
      const textarea = $("#review-form textarea");
      if (textarea) textarea.value = "";
      openModal("#review-modal");
    });

    const reviewForm = $("#review-form");
    if (reviewForm) {
      reviewForm.addEventListener("submit", (event) => {
        event.preventDefault();
        closeModal($("#review-modal"));
        if (reviewButton) {
          const done = document.createElement("span");
          done.className = "review-done";
          done.innerHTML = '<i class="icon i-check" aria-hidden="true"></i> Отзыв отправлен';
          reviewButton.replaceWith(done);
          reviewButton = null;
        }
        status("Спасибо! Отзыв сохранён и появится в карточке исполнителя.", "success");
      });
    }

    const ownerSupport = $("#owner-support-form");
    if (ownerSupport) {
      ownerSupport.addEventListener("submit", (event) => {
        event.preventDefault();
        const subject = $("#support-subject");
        const list = $("#my-requests");
        if (!subject || !subject.value.trim() || !list) {
          status("Укажите тему обращения.", "warning");
          return;
        }
        const item = document.createElement("li");
        item.className = "request-item";
        const time = String(today.getHours()).padStart(2, "0") + ":" + String(today.getMinutes()).padStart(2, "0");
        item.innerHTML =
          '<span class="request-item__dot"></span>' +
          '<div class="request-item__body">' +
          '<div class="request-item__title"></div>' +
          '<div class="request-item__meta">T-343 · создано сегодня в ' + time + " · категория: обращение</div>" +
          "</div>" +
          '<span class="badge badge--wait">Новое</span>';
        $(".request-item__title", item).textContent = subject.value.trim();
        list.prepend(item);
        ownerSupport.reset();
        status("Обращение T-343 зарегистрировано. Ответ придёт на email и в уведомления.", "success");
      });
    }

    updateOrdersCount();
  }

  /* ======================================================================
     ИСПОЛНИТЕЛЬ
     ====================================================================== */
  if ($('[data-page="executor"]')) {
    const verifyForm = $("#verify-form");
    if (verifyForm) {
      verifyForm.addEventListener("submit", (event) => {
        event.preventDefault();
        closeModal($("#verify-modal"));
        status("Документы отправлены в службу проверки. Статус: «На проверке», ответ 1–3 дня.", "success");
      });
    }

    $$("[data-accept-order]").forEach((button) => {
      button.addEventListener("click", () => {
        const id = button.dataset.acceptOrder;
        $$('[data-accept-order="' + id + '"]').forEach((item) => {
          item.disabled = true;
          item.textContent = "Принят";
        });
        const modal = button.closest(".modal");
        if (modal) closeModal(modal);
        status("Заказ " + id + " принят. Проверьте время и адрес — заказ появился в блоке «Активный заказ».", "success");
        const activeId = $("[data-active-order-id]");
        if (activeId) activeId.textContent = id;
      });
    });

    $$("[data-feed-detail]").forEach((button) => {
      button.addEventListener("click", () => {
        setText("#feed-detail-title", "Детали заказа " + button.dataset.detailId);
        setText("#detail-title", button.dataset.detailTitle);
        setText("#detail-meta", button.dataset.detailMeta);
        setText("#detail-price", button.dataset.detailPrice);
        setText("#detail-owner", button.dataset.detailOwner);
        const detailAccept = $("#detail-accept");
        if (detailAccept) {
          detailAccept.dataset.acceptOrder = button.dataset.detailId;
          const source = button.closest(".feed-card");
          const rowAccept = source ? source.querySelector(".feed-card__actions [data-accept-order]") : null;
          const accepted = rowAccept ? rowAccept.disabled : false;
          detailAccept.disabled = accepted;
          detailAccept.textContent = accepted ? "Принят" : "Принять заказ";
        }
        openModal("#feed-detail-modal");
      });
    });

    const complete = $("#complete-order");
    if (complete) {
      complete.addEventListener("click", () => {
        $$("#active-order .step").forEach((step) => {
          step.classList.remove("is-current");
          step.classList.add("is-done");
        });
        complete.disabled = true;
        complete.textContent = "Заказ выполнен";
        const badge = $("#active-order-status");
        if (badge) { badge.textContent = "Выполнен"; badge.className = "badge badge--done"; }
        status("Заказ №128 отмечен как выполненный. Оплата будет зачислена на баланс исполнителя.", "success");
      });
    }

    const servicesList = $("#services-list");
    const serviceForm = $("#service-form");
    let editingRow = null;

    const addService = $("#add-service");
    if (addService) {
      addService.addEventListener("click", () => {
        editingRow = null;
        if (serviceForm) serviceForm.reset();
        setText("#service-modal-title", "Новая услуга");
        const active = $("#service-active");
        if (active) active.checked = true;
      });
    }

    if (servicesList) {
      servicesList.addEventListener("click", (event) => {
        const edit = event.target.closest("[data-edit-service]");
        if (edit) {
          editingRow = edit.closest(".service-row");
          setText("#service-modal-title", "Изменить услугу");
          $("#service-name").value = editingRow.dataset.name || "";
          $("#service-category").value = editingRow.dataset.category || "walk";
          $("#service-price").value = editingRow.dataset.price || "";
          $("#service-desc").value = editingRow.dataset.desc || "";
          const active = $("#service-active");
          if (active) active.checked = !editingRow.classList.contains("is-archived");
          openModal("#service-modal");
          return;
        }
        const archive = event.target.closest("[data-archive-service]");
        if (archive) {
          const row = archive.closest(".service-row");
          const archived = row.classList.toggle("is-archived");
          archive.textContent = archived ? "Вернуть" : "В архив";
          const badge = $("[data-field='status']", row);
          if (badge) {
            badge.textContent = archived ? "Архив" : "Активна";
            badge.className = "badge " + (archived ? "badge--neutral" : "badge--done");
          }
          status(archived ? "Услуга скрыта из каталога и переведена в архив." : "Услуга снова активна и видна в каталоге.", "info");
        }
      });
    }

    if (serviceForm) {
      serviceForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const name = $("#service-name").value.trim();
        const price = Number($("#service-price").value);
        const desc = $("#service-desc").value.trim();
        if (!name || !price) {
          status("Заполните название и цену услуги.", "warning");
          return;
        }
        if (editingRow) {
          editingRow.dataset.name = name;
          editingRow.dataset.price = String(price);
          editingRow.dataset.desc = desc;
          $("[data-field='name']", editingRow).textContent = name;
          $("[data-field='desc']", editingRow).textContent = desc || "Без описания";
          $("[data-field='price']", editingRow).textContent = money(price);
          status("Услуга обновлена. Изменения цены проходят модерацию.", "success");
        } else {
          const template = $("#service-row-template");
          if (template && servicesList) {
            const node = template.content.cloneNode(true);
            const row = node.querySelector(".service-row");
            row.dataset.name = name;
            row.dataset.price = String(price);
            row.dataset.desc = desc;
            row.dataset.category = $("#service-category").value;
            row.querySelector("[data-field='name']").textContent = name;
            row.querySelector("[data-field='desc']").textContent = desc || "Без описания";
            row.querySelector("[data-field='price']").textContent = money(price);
            servicesList.appendChild(node);
          }
          status("Услуга добавлена. Она появится в каталоге после проверки модерацией.", "success");
        }
        closeModal($("#service-modal"));
      });
    }

    const payoutForm = $("#payout-form");
    if (payoutForm) {
      payoutForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const amountInput = $("#payout-amount");
        const error = $("#payout-error");
        const amount = Number(amountInput.value);
        const balanceNode = $("#balance-available");
        const balance = Number((balanceNode ? balanceNode.dataset.balance : "12400"));
        if (!amount || amount < 500) {
          if (error) { error.textContent = "Минимальная сумма вывода — 500 ₽."; error.hidden = false; }
          status("Сумма вывода меньше минимальной (500 ₽).", "warning");
          return;
        }
        if (amount > balance) {
          if (error) { error.textContent = "Сумма превышает доступный баланс."; error.hidden = false; }
          status("Недостаточно средств на балансе.", "error");
          return;
        }
        const nextBalance = balance - amount;
        if (balanceNode) {
          balanceNode.dataset.balance = String(nextBalance);
          balanceNode.textContent = money(nextBalance);
        }
        const history = $("#payout-history");
        if (history) {
          const row = document.createElement("tr");
          row.innerHTML = "<td>" + formatToday() + "</td><td class=\"num\"></td><td><span class=\"badge badge--wait\">В обработке</span></td>";
          row.querySelector(".num").textContent = money(amount);
          history.prepend(row);
        }
        closeModal($("#payout-modal"));
        status("Заявка на вывод " + money(amount) + " создана. Платёжный шлюз обработает её за 1–3 дня.", "success");
      });
    }

    const executorSupport = $("#executor-support-form");
    if (executorSupport) {
      executorSupport.addEventListener("submit", (event) => {
        event.preventDefault();
        executorSupport.reset();
        status("Обращение в поддержку зарегистрировано. Номер T-345, ответ придёт в уведомления.", "success");
      });
    }
  }

  /* ======================================================================
     ТЕХПОДДЕРЖКА
     ====================================================================== */
  if ($('[data-page="support"]')) {
    const cases = {
      "T-341": {
        type: "dispute", typeLabel: "Спор", subject: "Исполнитель не пришёл", order: "№128", priority: "Высокий", priorityClass: "high",
        status: "Открыт", owner: "Анна Ф.", executor: "Марат С.", amount: 1050,
        messages: [
          { author: "Анна Ф.", staff: false, text: "Исполнитель не вышел на связь, прогулка не состоялась.", time: "10:12" },
          { author: "Техподдержка", staff: true, text: "Уточняем обстоятельства у исполнителя, ответ в течение часа.", time: "10:20" }
        ]
      },
      "T-340": {
        type: "refund", typeLabel: "Возврат", subject: "Отмена по болезни питомца", order: "№121", priority: "Средний", priorityClass: "medium",
        status: "В работе", owner: "Анна Ф.", executor: "Мария К.", amount: 1500,
        messages: [
          { author: "Анна Ф.", staff: false, text: "Питомец заболел, прошу отменить заказ и вернуть оплату.", time: "09:40" },
          { author: "Техподдержка", staff: true, text: "Запрос получен, проверяем условия отмены.", time: "09:52" }
        ]
      },
      "T-339": {
        type: "dispute", typeLabel: "Спор", subject: "Повреждена клетка-переноска", order: "№118", priority: "Высокий", priorityClass: "high",
        status: "Открыт", owner: "Анна Ф.", executor: "Марат С.", amount: 1050,
        messages: [
          { author: "Анна Ф.", staff: false, text: "Прогулка не состоялась: исполнитель не вышел на связь.", time: "14:31" },
          { author: "Техподдержка", staff: true, text: "Уточняем обстоятельства у сторон, ответ в течение часа.", time: "14:35" },
          { author: "Анна Ф.", staff: false, text: "Прошу полный возврат суммы заказа.", time: "14:36" }
        ]
      },
      "T-338": {
        type: "question", typeLabel: "Вопрос", subject: "Как добавить второго питомца?", order: "—", priority: "Средний", priorityClass: "medium",
        status: "Новое", owner: "Мария К.", executor: "—", amount: 0,
        messages: [
          { author: "Мария К.", staff: false, text: "Не нахожу, где добавить второго питомца в профиль.", time: "13:58" }
        ]
      },
      "T-337": {
        type: "refund", typeLabel: "Возврат", subject: "Двойное списание оплаты", order: "№115", priority: "Высокий", priorityClass: "high",
        status: "Новое", owner: "Игорь И.", executor: "Иван П.", amount: 1000,
        messages: [
          { author: "Игорь И.", staff: false, text: "С карты списались две одинаковые суммы. Приложил выписку.", time: "12:20" }
        ]
      },
      "T-336": {
        type: "question", typeLabel: "Вопрос", subject: "Изменить адрес выгула", order: "№112", priority: "Низкий", priorityClass: "low",
        status: "В работе", owner: "Ольга Т.", executor: "Иван П.", amount: 0,
        messages: [
          { author: "Ольга Т.", staff: false, text: "Можно ли поменять адрес на завтрашний выгул?", time: "11:05" },
          { author: "Техподдержка", staff: true, text: "Да, адрес можно изменить до начала заказа. Уточните новый адрес.", time: "11:18" }
        ]
      }
    };

    let selectedCase = "T-339";
    let closedCases = {};

    function currentCase() {
      return cases[selectedCase];
    }

    function renderCase() {
      const item = currentCase();
      if (!item) return;
      setText("#case-title", item.typeLabel + " " + selectedCase + " · заказ " + item.order);
      setText("#case-sub", "Владелец: " + item.owner + " · Исполнитель: " + item.executor + " · " + item.subject);
      const statusNode = $("#case-status");
      if (statusNode) {
        const isClosed = !!closedCases[selectedCase];
        statusNode.textContent = isClosed ? "Закрыт" : item.status;
        statusNode.className = "badge " + (isClosed ? "badge--neutral" : "badge--problem");
      }
      const priority = $("#case-priority");
      if (priority) {
        priority.textContent = item.priority;
        priority.className = "badge badge--" + (item.priorityClass === "high" ? "high" : item.priorityClass === "medium" ? "medium" : "low");
      }
      const parties = $("#case-parties");
      if (parties) {
        parties.innerHTML = "";
        const owner = document.createElement("span");
        owner.innerHTML = '<span class="avatar avatar--sm avatar--amber">' + escapeHtml(initials(item.owner)) + "</span> <strong>" + escapeHtml(item.owner) + "</strong> <span class=\"muted\">владелец</span>";
        const sep = document.createElement("span");
        sep.className = "sep";
        sep.textContent = "·";
        const executor = document.createElement("span");
        executor.innerHTML = '<span class="avatar avatar--sm avatar--green">' + escapeHtml(initials(item.executor)) + "</span> <strong>" + escapeHtml(item.executor) + "</strong> <span class=\"muted\">исполнитель</span>";
        parties.append(owner, sep, executor);
      }
      const thread = $("#case-thread");
      if (thread) {
        thread.innerHTML = "";
        item.messages.forEach((message) => {
          const node = document.createElement("div");
          node.className = "msg" + (message.staff ? " msg--staff" : "");
          const text = document.createElement("div");
          text.textContent = message.text;
          const meta = document.createElement("div");
          meta.className = "msg__meta";
          meta.textContent = message.author + " · " + message.time;
          node.append(text, meta);
          thread.appendChild(node);
        });
        thread.scrollTop = thread.scrollHeight;
      }
      const amount = $("#case-amount");
      if (amount) amount.value = item.amount ? String(item.amount) : "";
      const apply = $("#case-apply");
      const escalate = $("#case-escalate");
      if (apply) apply.disabled = !!closedCases[selectedCase];
      if (escalate) escalate.disabled = !!closedCases[selectedCase];
    }

    function initials(name) {
      if (!name || name === "—") return "—";
      return name.split(/\s+/).map((part) => part.charAt(0)).slice(0, 2).join("").toUpperCase();
    }

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
    }

    function selectCase(id) {
      if (!cases[id]) return;
      selectedCase = id;
      $$("[data-case-id]").forEach((row) => row.classList.toggle("is-selected", row.dataset.caseId === id));
      renderCase();
    }

    $$("[data-case-id]").forEach((row) => {
      row.addEventListener("click", () => selectCase(row.dataset.caseId));
    });

    const replyButton = $("#case-reply-btn");
    if (replyButton) {
      replyButton.addEventListener("click", () => {
        const input = $("#case-reply");
        const text = input.value.trim();
        if (!text) {
          status("Введите текст ответа.", "warning");
          input.focus();
          return;
        }
        const item = currentCase();
        const time = String(today.getHours()).padStart(2, "0") + ":" + String(today.getMinutes()).padStart(2, "0");
        item.messages.push({ author: "Техподдержка", staff: true, text: text, time: time });
        input.value = "";
        renderCase();
        status("Ответ добавлен в переписку. Стороны получили уведомление (Б6.4).", "success");
      });
    }

    $$('input[name="decision"]').forEach((radio) => {
      radio.addEventListener("change", () => {
        $$(".decision-option").forEach((option) => option.classList.toggle("is-checked", !!option.querySelector("input:checked")));
        const amount = $("#case-amount");
        if (amount) amount.disabled = radio.value !== "partial";
      });
    });

    const apply = $("#case-apply");
    if (apply) {
      apply.addEventListener("click", () => {
        const decision = $('input[name="decision"]:checked');
        if (!decision) {
          status("Выберите решение по обращению.", "warning");
          return;
        }
        closedCases[selectedCase] = decision.value;
        const item = currentCase();
        const labels = { full: "полный возврат", partial: "частичный возврат", refuse: "отказ по обращению" };
        item.messages.push({ author: "Система", staff: true, text: "Решение зафиксировано: " + labels[decision.value] + ". Обращение закрыто.", time: "сейчас" });
        renderCase();
        status("Решение применено: " + labels[decision.value] + ". Возврат проведён через платёжный шлюз (Б6.1).", "success");
      });
    }

    const escalate = $("#case-escalate");
    if (escalate) {
      escalate.addEventListener("click", () => {
        status("Спор " + selectedCase + " эскалирован администратору. Приоритет повышен.", "info");
        const row = $('[data-case-id="' + selectedCase + '"]');
        if (row) {
          const badge = $(".priority-badge", row);
          if (badge) { badge.textContent = "Высокий"; badge.className = "badge badge--high priority-badge"; }
        }
      });
    }

    function applyFilter(filter) {
      $$("[data-support-filter]").forEach((button) => button.classList.toggle("is-active", button.dataset.supportFilter === filter));
      $$("[data-case-id]").forEach((row) => {
        let show = true;
        if (filter === "dispute" || filter === "refund" || filter === "question") show = row.dataset.type === filter;
        else if (filter === "new") show = row.dataset.state === "new";
        else if (filter === "overdue") show = row.dataset.state === "overdue";
        row.hidden = !show;
      });
      const visible = $$("[data-case-id]").find((row) => !row.hidden);
      if (visible && $("[data-case-id].is-selected").hidden) selectCase(visible.dataset.caseId);
    }

    $$("[data-support-filter]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.preventDefault();
        applyFilter(button.dataset.supportFilter);
      });
    });

    const queueSearch = $("#queue-search");
    if (queueSearch) {
      queueSearch.addEventListener("input", () => {
        const value = queueSearch.value.trim().toLowerCase();
        $$("[data-case-id]").forEach((row) => {
          row.hidden = value && !row.textContent.toLowerCase().includes(value);
        });
      });
    }

    renderCase();
    selectCase("T-339");
  }

  /* ======================================================================
     АДМИНИСТРАТОР
     ====================================================================== */
  if ($('[data-page="admin"]')) {
    const users = {
      "u-1": { name: "Иванов Игорь", initials: "ИИ", role: "Исполнитель", rating: "4.7", orders: 42, complaints: 3, disputes: 1, since: "с 03.2025", status: "Активен", color: "violet",
        recent: [["№128", "Выгул", "завершён", "done"], ["№121", "Груминг", "спор T-339", "problem"], ["№115", "Выгул", "завершён", "done"]] },
      "u-2": { name: "Анна Ф.", initials: "АФ", role: "Владелец питомца", rating: "—", orders: 18, complaints: 0, disputes: 1, since: "с 01.2026", status: "Активен", color: "blue",
        recent: [["№128", "Выгул", "в работе", "work"], ["№121", "Груминг", "завершён", "done"], ["№115", "Выгул", "завершён", "done"]] },
      "u-3": { name: "Марат С.", initials: "МС", role: "Исполнитель", rating: "4.9", orders: 67, complaints: 1, disputes: 0, since: "с 11.2024", status: "Активен", color: "green",
        recent: [["№128", "Выгул", "в работе", "work"], ["№118", "Груминг", "завершён", "done"], ["№101", "Выгул", "завершён", "done"]] },
      "u-4": { name: "Петрова Анна", initials: "ПА", role: "Исполнитель", rating: "4.6", orders: 21, complaints: 0, disputes: 0, since: "с 09.2025", status: "На верификации", color: "amber",
        recent: [["—", "Заявка", "документы на проверке", "wait"]] },
      "u-5": { name: "Сидоров Кирилл", initials: "СК", role: "Исполнитель", rating: "4.4", orders: 9, complaints: 2, disputes: 1, since: "с 06.2026", status: "Активен", color: "rose",
        recent: [["№97", "Дрессировка", "завершён", "done"], ["№91", "Дрессировка", "жалоба", "problem"]] }
    };
    let selectedUser = "u-1";
    let blockTarget = "u-1";
    let rejectTarget = null;

    function renderUser() {
      const user = users[selectedUser];
      if (!user) return;
      setText("#user-name", user.name);
      setText("#user-role", user.role + " · рейтинг " + user.rating + " · " + user.since);
      const avatar = $("#user-avatar");
      if (avatar) {
        avatar.textContent = user.initials;
        avatar.className = "avatar avatar--lg avatar--" + user.color;
      }
      setText("#user-orders-count", user.orders);
      setText("#user-complaints", user.complaints);
      setText("#user-disputes", user.disputes);
      const badge = $("#user-status");
      if (badge) {
        badge.textContent = user.status;
        badge.className = "badge " + (user.status === "Заблокирован" ? "badge--problem" : user.status === "На верификации" ? "badge--wait" : "badge--done");
      }
      const list = $("#user-recent");
      if (list) {
        list.innerHTML = "";
        user.recent.forEach((entry) => {
          const item = document.createElement("li");
          const label = document.createElement("span");
          const badge = document.createElement("span");
          badge.className = "badge " + (entry[3] === "done" ? "badge--done" : entry[3] === "problem" ? "badge--problem" : entry[3] === "work" ? "badge--work" : "badge--wait");
          badge.textContent = entry[2];
          label.textContent = entry[0] + " · " + entry[1];
          item.append(label, badge);
          list.appendChild(item);
        });
      }
      $$("[data-user-id]").forEach((row) => row.classList.toggle("is-selected", row.dataset.userId === selectedUser));
    }

    $$("[data-user-id]").forEach((row) => {
      row.addEventListener("click", () => {
        selectedUser = row.dataset.userId;
        renderUser();
      });
    });

    const blockButton = $("#block-user-btn");
    if (blockButton) {
      blockButton.addEventListener("click", () => {
        blockTarget = selectedUser;
        setText("#block-user-name", users[blockTarget].name);
        openModal("#block-modal");
      });
    }

    const blockForm = $("#block-form");
    if (blockForm) {
      blockForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const user = users[blockTarget];
        if (!user) return;
        user.status = "Заблокирован";
        const row = $('[data-user-id="' + blockTarget + '"]');
        if (row) {
          const badge = $("[data-user-status]", row);
          if (badge) { badge.textContent = "Заблокирован"; badge.className = "badge badge--problem"; }
        }
        closeModal($("#block-modal"));
        renderUser();
        const notify = $("#block-notify");
        status("Пользователь " + user.name + " заблокирован. Причина зафиксирована в журнале действий" + (notify && notify.checked ? ", уведомление отправлено." : "."), "success");
      });
    }

    const warnButton = $("#warn-user-btn");
    if (warnButton) {
      warnButton.addEventListener("click", () => {
        status("Предупреждение отправлено пользователю " + users[selectedUser].name + ". Запись добавлена в журнал (Б5.5).", "success");
      });
    }

    $$("[data-user-search]").forEach((input) => {
      input.addEventListener("input", () => {
        const value = input.value.trim().toLowerCase();
        $$("[data-user-id]").forEach((row) => {
          row.hidden = value && !row.textContent.toLowerCase().includes(value);
        });
      });
    });

    const globalSearch = $("#global-search");
    if (globalSearch) {
      globalSearch.addEventListener("input", () => {
        if (globalSearch.value.trim() && window.location.hash !== "#users") {
          window.location.hash = "users";
        }
        const local = $("#users-search");
        if (local) {
          local.value = globalSearch.value;
          local.dispatchEvent(new Event("input"));
        }
      });
    }

    const recordForm = $("#record-form");
    if (recordForm) {
      recordForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const category = $("#record-category").value;
        const name = $("#record-name").value.trim();
        const price = Number($("#record-price").value);
        if (!name || !price) {
          status("Заполните название и цену записи справочника.", "warning");
          return;
        }
        const tbody = $("#services-tbody");
        if (tbody) {
          const row = document.createElement("tr");
          const catCell = document.createElement("td");
          catCell.textContent = category;
          const nameCell = document.createElement("td");
          nameCell.innerHTML = '<span class="cell-main"></span>';
          nameCell.querySelector(".cell-main").textContent = name;
          const priceCell = document.createElement("td");
          priceCell.className = "num";
          priceCell.textContent = money(price);
          const statusCell = document.createElement("td");
          statusCell.innerHTML = '<span class="badge badge--done">Активна</span>';
          const actionsCell = document.createElement("td");
          actionsCell.className = "cell-actions";
          actionsCell.innerHTML = '<button class="btn btn--ghost btn--sm" data-demo-action="Запись справочника обновлена (демо).">изм.</button>';
          row.append(catCell, nameCell, priceCell, statusCell, actionsCell);
          tbody.prepend(row);
        }
        closeModal($("#record-modal"));
        recordForm.reset();
        status("Запись «" + name + "» добавлена в справочник. Дубликаты проверены (Б5.1).", "success");
      });
    }

    $$("[data-verify-approve]").forEach((button) => {
      button.addEventListener("click", () => {
        const item = button.closest(".verification-item");
        if (!item) return;
        item.classList.add("is-done");
        const name = $("[data-verify-name]", item);
        const statusNode = $("[data-verify-status]", item);
        if (statusNode) { statusNode.textContent = "Верифицирован"; statusNode.className = "badge badge--done"; }
        status("Заявка " + (name ? name.textContent : "") + " подтверждена. Исполнитель получил статус «Верифицирован».", "success");
      });
    });

    $$("[data-verify-reject]").forEach((button) => {
      button.addEventListener("click", () => {
        rejectTarget = button.closest(".verification-item");
        const name = rejectTarget ? $("[data-verify-name]", rejectTarget) : null;
        setText("#reject-name", name ? name.textContent : "заявка");
        openModal("#reject-modal");
      });
    });

    const rejectForm = $("#reject-form");
    if (rejectForm) {
      rejectForm.addEventListener("submit", (event) => {
        event.preventDefault();
        if (rejectTarget) {
          rejectTarget.classList.add("is-done");
          const statusNode = $("[data-verify-status]", rejectTarget);
          if (statusNode) { statusNode.textContent = "Отклонён"; statusNode.className = "badge badge--problem"; }
          const name = $("[data-verify-name]", rejectTarget);
          status("Заявка " + (name ? name.textContent : "") + " отклонена. Причина отправлена заявителю (Б6.4).", "info");
        }
        closeModal($("#reject-modal"));
        rejectForm.reset();
      });
    }

    renderUser();
  }
})();
