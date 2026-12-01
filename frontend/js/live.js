/* PetCare · live-кабинет: обмен данными с API-шлюзом. */

const API = '';

const state = {
  user: null,
  role: 'owner',
  userId: 0,
  offers: [],
  pets: [],
  orders: [],
  services: [],
  executors: [],
};

const ROLE = {
  owner: {
    label: 'Владелец питомца',
    ordersTitle: 'Мои заказы',
    ordersNav: 'Мои заказы',
  },
  executor: {
    label: 'Исполнитель',
    ordersTitle: 'Заказы исполнителя',
    ordersNav: 'Заказы исполнителя',
  },
  admin: {
    label: 'Администратор',
    ordersTitle: 'Все заказы',
    ordersNav: 'Все заказы',
  },
  support: {
    label: 'Техподдержка',
    ordersTitle: 'Все заказы',
    ordersNav: 'Все заказы',
  },
};

const STATUS = {
  created: { label: 'Создан', badge: 'badge--wait', steps: 0 },
  paid: { label: 'Оплачен', badge: 'badge--blue', steps: 1 },
  in_work: { label: 'В работе', badge: 'badge--work', steps: 2 },
  completed: { label: 'Завершён', badge: 'badge--done', steps: 4 },
  cancelled: { label: 'Отменён', badge: 'badge--neutral', steps: -1 },
};

const STEP_LABELS = ['Создан', 'Оплачен', 'В работе', 'Завершён'];

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function money(value) {
  return new Intl.NumberFormat('ru-RU').format(Number(value || 0)) + ' ₽';
}

function dateTime(order) {
  const raw = `${order.scheduled_date}T${order.scheduled_time || '00:00:00'}`;
  const value = new Date(raw);
  if (Number.isNaN(value.getTime())) {
    return `${order.scheduled_date} ${order.scheduled_time || ''}`;
  }
  return value.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function redirectToLogin(reason) {
  window.location.replace(`index.html?reason=${encodeURIComponent(reason)}`);
}

async function api(path, options = {}) {
  const response = await fetch(API + path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...window.PetCareSession.authHeaders(),
      ...(options.headers || {}),
    },
  });
  const text = await response.text();
  let payload = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch (error) {
    payload = text;
  }
  if (response.status === 401) {
    window.PetCareSession.clear();
    redirectToLogin('expired');
    throw new Error('Сессия истекла');
  }
  if (!response.ok) {
    const detail = payload && payload.detail ? payload.detail : `Ошибка ${response.status}`;
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return payload;
}

function toast(message, kind = 'success') {
  const element = document.getElementById('live-toast');
  element.textContent = message;
  element.className = `toast toast--${kind}`;
  element.hidden = false;
  window.clearTimeout(toast.timer);
  toast.timer = window.setTimeout(() => {
    element.hidden = true;
  }, 5200);
}

function openModal(id) {
  document.getElementById(id).hidden = false;
  document.body.classList.add('modal-open');
}

function closeModals() {
  document.querySelectorAll('.modal').forEach((modal) => {
    modal.hidden = true;
  });
  document.body.classList.remove('modal-open');
}

function petName(petId) {
  const pet = state.pets.find((item) => item.id === Number(petId));
  return pet ? `${pet.name} · ${pet.species}` : `Питомец №${petId}`;
}

function serviceName(serviceId) {
  const service = state.services.find((item) => item.id === Number(serviceId));
  return service ? service.name : `Услуга №${serviceId}`;
}

function executorName(executorId) {
  const user = state.executors.find((item) => item.id === Number(executorId));
  return user ? user.full_name : `Исполнитель №${executorId}`;
}

function iconFor(category) {
  if (category === 'Груминг') return 'i-scissors';
  if (category === 'Дрессировка') return 'i-star';
  if (category === 'Ветпомощь') return 'i-check';
  return 'i-paw';
}

function initials(fullName) {
  return String(fullName || '')
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0))
    .join('')
    .toUpperCase();
}

function renderUser() {
  const user = state.user;
  const meta = ROLE[state.role] || ROLE.owner;
  const short = initials(user.full_name);

  document.getElementById('live-avatar').textContent = short;
  document.getElementById('live-side-avatar').textContent = short;
  document.getElementById('live-user-name').textContent = user.full_name;
  document.getElementById('live-side-name').textContent = user.full_name;
  document.getElementById('live-user-role').textContent = meta.label;
  document.getElementById('live-side-role').textContent = `${meta.label} · API-режим`;
  document.getElementById('live-session-email').textContent = user.email;
  document.getElementById('live-orders-title').textContent = meta.ordersTitle;
  document.getElementById('live-orders-link').innerHTML =
    `<i class="icon i-file" aria-hidden="true"></i> ${meta.ordersNav}`;
}

function renderCatalog() {
  const search = document.getElementById('live-search').value.trim().toLowerCase();
  const category = document.getElementById('live-category').value;
  const list = state.offers.filter((offer) => {
    const haystack = `${offer.service_name} ${offer.category_name} ${offer.executor_name}`.toLowerCase();
    const matchSearch = !search || haystack.includes(search);
    const matchCategory = category === 'all' || offer.category_name === category;
    return matchSearch && matchCategory;
  });

  const container = document.getElementById('live-catalog');
  document.getElementById('live-catalog-count').textContent =
    `Найдено предложений: ${list.length}`;
  if (!list.length) {
    container.innerHTML = '<div class="live-empty">Предложения не найдены.</div>';
    return;
  }

  container.innerHTML = list
    .map((offer) => {
      const rating = Number(offer.rating || 0);
      const stars = rating ? `★ ${rating.toFixed(2)} · ${offer.review_count} отз.` : 'Нет отзывов';
      const orderButton =
        state.role === 'owner'
          ? `<button class="btn btn--primary btn--sm" type="button" data-order-offer="${offer.id}">Заказать</button>`
          : `<span class="chip chip--stone">${state.role === 'executor' ? 'Режим исполнителя' : 'Режим просмотра'}</span>`;
      return `
        <article class="service-card">
          <div class="service-card__art" style="--art:#dcebf8;--art-ink:#225f8f">
            <span class="chip service-card__tag">${escapeHtml(offer.category_name)}</span>
            <span class="service-card__icon"><i class="icon ${iconFor(offer.category_name)}" aria-hidden="true"></i></span>
          </div>
          <div class="service-card__body">
            <h3>${escapeHtml(offer.service_name)}</h3>
            <div class="service-card__provider">
              <span class="avatar avatar--green">${escapeHtml(offer.executor_name.slice(0, 2).toUpperCase())}</span>
              <span class="name">${escapeHtml(offer.executor_name)}</span>
              <span class="rating-line"><span class="num">${escapeHtml(stars)}</span></span>
            </div>
            <p class="small muted" style="margin:6px 0 0">${escapeHtml(offer.description || '')}</p>
            <div class="service-card__foot">
              <span class="price live-price">${money(offer.price)}</span>
              ${orderButton}
            </div>
          </div>
        </article>`;
    })
    .join('');
}

function renderOrders() {
  const container = document.getElementById('live-orders');
  const meta = ROLE[state.role] || ROLE.owner;
  const isOwner = state.role === 'owner';
  const isExecutor = state.role === 'executor';
  document.getElementById('live-orders-title').textContent = meta.ordersTitle;

  if (!state.orders.length) {
    const emptyText = isOwner
      ? 'Заказов пока нет. Оформите первый заказ в каталоге.'
      : 'Заказов пока нет.';
    container.innerHTML = `<div class="live-empty">${emptyText}</div>`;
    return;
  }

  container.innerHTML = state.orders
    .map((order) => {
      const info = STATUS[order.status] || STATUS.created;
      const steps = STEP_LABELS.map((label, index) => {
        const className = index < info.steps ? 'step is-done' : index === info.steps ? 'step is-current' : 'step';
        return `<div class="${className}">${label}</div>`;
      }).join('');
      let actions = '';
      if (isOwner && order.status === 'created') {
        actions = `<button class="btn btn--primary btn--sm" type="button" data-pay-order="${order.id}">Оплатить</button>`;
      }
      if (isOwner && order.status === 'completed') {
        actions = `<button class="btn btn--secondary btn--sm" type="button" data-review-order="${order.id}">Оставить отзыв</button>`;
      }
      if (isExecutor && order.status === 'paid') {
        actions = `<button class="btn btn--primary btn--sm" type="button" data-accept-order="${order.id}">Принять заказ</button>`;
      }
      if (isExecutor && order.status === 'in_work') {
        actions = `<button class="btn btn--green btn--sm" type="button" data-complete-order="${order.id}">Отметить выполнение</button>`;
      }
      return `
        <article class="order-card" data-order-state="${escapeHtml(order.status)}">
          <span class="order-card__icon"><i class="icon i-paw" aria-hidden="true"></i></span>
          <div class="order-card__main">
            <div class="order-card__top">
              <h3>${escapeHtml(serviceName(order.service_id))}</h3>
              <span class="order-id">№${order.number} · ${escapeHtml(executorName(order.executor_id))}</span>
              <span class="badge ${info.badge}">${info.label}</span>
            </div>
            <div class="order-meta">
              <span><i class="icon i-calendar" aria-hidden="true"></i> ${escapeHtml(dateTime(order))}</span>
              <span><i class="icon i-pin" aria-hidden="true"></i> ${escapeHtml(order.address)}</span>
              <span><i class="icon i-paw" aria-hidden="true"></i> ${escapeHtml(petName(order.pet_id))}</span>
            </div>
            <div class="order-card__actions">${actions}</div>
          </div>
          <div class="order-card__side">
            <span class="order-card__amount">${money(order.total)}</span>
            <span class="chip chip--green">${order.status === 'completed' ? 'Завершён' : info.label}</span>
          </div>
          <div class="steps" aria-label="Статус заказа">${steps}</div>
        </article>`;
    })
    .join('');
}

async function loadPets() {
  if (state.role !== 'owner') {
    state.pets = [];
    return;
  }
  try {
    state.pets = await api(`/api/users/${state.userId}/pets`);
  } catch (error) {
    state.pets = [];
  }
  const select = document.getElementById('live-pet');
  select.innerHTML = state.pets.length
    ? state.pets
        .map((pet) => `<option value="${pet.id}">${escapeHtml(pet.name)} · ${escapeHtml(pet.species)}</option>`)
        .join('')
    : '<option value="">Нет питомцев</option>';
}

async function loadCatalog() {
  try {
    state.offers = await api('/api/catalog');
    const categories = [...new Set(state.offers.map((offer) => offer.category_name))];
    const select = document.getElementById('live-category');
    const current = select.value;
    select.innerHTML =
      '<option value="all">Категория</option>' +
      categories.map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`).join('');
    select.value = categories.includes(current) ? current : 'all';
    renderCatalog();
  } catch (error) {
    document.getElementById('live-catalog').innerHTML =
      `<div class="live-empty">Каталог недоступен: ${escapeHtml(error.message)}</div>`;
  }
}

async function loadOrders() {
  try {
    let query = '';
    if (state.role === 'owner') query = `?owner_id=${state.userId}`;
    if (state.role === 'executor') query = `?executor_id=${state.userId}`;
    const [orders, services, executors] = await Promise.all([
      api(`/api/orders${query}`),
      api('/api/services'),
      api('/api/users?role=executor'),
    ]);
    state.orders = orders;
    state.services = services;
    state.executors = executors;
    if (state.role !== 'owner' && orders.length) {
      const ownerIds = [...new Set(orders.map((order) => order.owner_id))];
      const petLists = await Promise.all(
        ownerIds.map((ownerId) => api(`/api/users/${ownerId}/pets`).catch(() => []))
      );
      state.pets = petLists.flat();
    }
    renderOrders();
  } catch (error) {
    document.getElementById('live-orders').innerHTML =
      `<div class="live-empty">Заказы недоступны: ${escapeHtml(error.message)}</div>`;
  }
}

function renderRoleNote() {
  const note = document.getElementById('live-side-note');
  if (state.role === 'owner') {
    const pets = state.pets.map((pet) => pet.name).join(' и ');
    note.innerHTML =
      `<strong>Профиль владельца</strong>${escapeHtml(state.user.full_name)}` +
      (pets ? `<br><span class="small muted">Питомцы: ${escapeHtml(pets)}</span>` : '');
    return;
  }
  if (state.role === 'executor') return;
  note.innerHTML =
    `<strong>${escapeHtml((ROLE[state.role] || ROLE.owner).label)}</strong>` +
    'Доступ к каталогу и всем заказам в режиме просмотра.';
}

async function loadBalance() {
  const note = document.getElementById('live-side-note');
  if (state.role !== 'executor') {
    renderRoleNote();
    return;
  }
  try {
    const balance = await api(`/api/balance/${state.userId}`);
    note.innerHTML = `<strong>Баланс исполнителя</strong>${money(balance.available)} доступно к выводу<br><span class="small muted">Начислено ${money(balance.accrued)}, выведено ${money(balance.withdrawn)}</span>`;
  } catch (error) {
    note.innerHTML = `<strong>Баланс</strong>Недоступен: ${escapeHtml(error.message)}`;
  }
}

async function refreshAll() {
  if (state.role === 'owner') await loadPets();
  await Promise.all([loadCatalog(), loadOrders(), loadBalance()]);
}

function openOrderModal(offerId) {
  if (state.role !== 'owner') {
    toast('Оформлять заказы может только владелец питомца.', 'error');
    return;
  }
  if (!state.pets.length) {
    toast('В профиле нет питомца. Добавьте питомца через API или службу поддержки.', 'error');
    return;
  }
  const offer = state.offers.find((item) => item.id === Number(offerId));
  if (!offer) return;
  document.getElementById('live-offer-id').value = offer.id;
  document.getElementById('live-offer-summary').innerHTML =
    `<strong>${escapeHtml(offer.service_name)}</strong> · ${escapeHtml(offer.executor_name)} · ${money(offer.price)} + сбор 50 ₽`;
  const tomorrow = new Date(Date.now() + 86400000);
  document.getElementById('live-date').value = tomorrow.toISOString().slice(0, 10);
  document.getElementById('live-time').value = '10:00';
  openModal('live-order-modal');
}

async function submitOrder(event) {
  event.preventDefault();
  if (state.role !== 'owner') {
    toast('Оформлять заказы может только владелец питомца.', 'error');
    return;
  }
  const offerId = Number(document.getElementById('live-offer-id').value);
  const offer = state.offers.find((item) => item.id === offerId);
  const petId = Number(document.getElementById('live-pet').value);
  if (!offer) return;
  if (!petId) {
    toast('Выберите питомца или добавьте его в профиль.', 'error');
    return;
  }
  const button = event.submitter;
  button.disabled = true;
  try {
    const result = await api('/api/orders', {
      method: 'POST',
      body: JSON.stringify({
        owner_id: state.userId,
        executor_service_id: offerId,
        pet_id: petId,
        scheduled_date: document.getElementById('live-date').value,
        scheduled_time: document.getElementById('live-time').value,
        address: document.getElementById('live-address').value,
        comment: document.getElementById('live-comment').value,
        pay: true,
        card_number: '4242 4242 4242 4242',
        expiry: '12/29',
        cvv: '123',
      }),
    });
    closeModals();
    const payment = result.payment;
    if (payment && payment.status === 'succeeded') {
      toast(`Заказ №${result.order.number} создан и оплачен на ${money(result.order.total)}.`);
    } else {
      toast(`Заказ №${result.order.number} создан, оплата не прошла.`, 'error');
    }
    await Promise.all([loadOrders(), loadBalance()]);
    document.querySelector('[data-view-link="orders"]').click();
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    button.disabled = false;
  }
}

async function payOrder(orderId) {
  if (state.role !== 'owner') return;
  try {
    const result = await api(`/api/orders/${orderId}/pay`, {
      method: 'POST',
      body: JSON.stringify({
        payer_id: state.userId,
        card_number: '4242 4242 4242 4242',
        expiry: '12/29',
        cvv: '123',
      }),
    });
    toast(`Заказ №${result.order.number} оплачен.`);
    await Promise.all([loadOrders(), loadBalance()]);
  } catch (error) {
    toast(error.message, 'error');
  }
}

async function acceptOrder(orderId) {
  if (state.role !== 'executor') return;
  try {
    const order = await api(`/api/orders/${orderId}/accept`, {
      method: 'POST',
      body: JSON.stringify({ executor_id: state.userId }),
    });
    toast(`Заказ №${order.number} принят в работу.`);
    await Promise.all([loadOrders(), loadBalance()]);
  } catch (error) {
    toast(error.message, 'error');
  }
}

async function completeOrder(orderId) {
  if (state.role !== 'executor') return;
  try {
    const order = await api(`/api/orders/${orderId}/complete`, {
      method: 'POST',
      body: JSON.stringify({ executor_id: state.userId }),
    });
    toast(`Заказ №${order.number} завершён, оплата начислена на баланс.`);
    await Promise.all([loadOrders(), loadBalance()]);
  } catch (error) {
    toast(error.message, 'error');
  }
}

function openReviewModal(orderId) {
  document.getElementById('live-review-order').value = orderId;
  document.getElementById('live-review-text').value = '';
  openModal('live-review-modal');
}

async function submitReview(event) {
  event.preventDefault();
  if (state.role !== 'owner') return;
  const orderId = Number(document.getElementById('live-review-order').value);
  try {
    const review = await api('/api/reviews', {
      method: 'POST',
      body: JSON.stringify({
        order_id: orderId,
        author_id: state.userId,
        rating: Number(document.getElementById('live-review-rating').value),
        text: document.getElementById('live-review-text').value,
      }),
    });
    closeModals();
    toast(`Отзыв сохранён, оценка ${review.rating}.`);
    await Promise.all([loadOrders(), loadCatalog()]);
  } catch (error) {
    toast(error.message, 'error');
  }
}

async function logout() {
  try {
    await api('/api/auth/logout', { method: 'POST' });
  } catch (error) {
    /* сессия могла истечь — всё равно очищаем локальные данные */
  }
  window.PetCareSession.clear();
  window.location.replace('index.html?reason=logout');
}

function bindEvents() {
  document.querySelectorAll('[data-view-link]').forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      const target = link.dataset.viewLink;
      document.querySelectorAll('[data-view-link]').forEach((item) => {
        item.classList.toggle('is-active', item.dataset.viewLink === target);
      });
      document.querySelectorAll('[data-view]').forEach((view) => {
        view.classList.toggle('is-active', view.dataset.view === target);
      });
    });
  });

  document.querySelectorAll('[data-close]').forEach((element) => {
    element.addEventListener('click', closeModals);
  });

  document.getElementById('live-search').addEventListener('input', renderCatalog);
  document.getElementById('live-category').addEventListener('change', renderCatalog);
  document.getElementById('live-refresh').addEventListener('click', refreshAll);
  document.getElementById('live-order-form').addEventListener('submit', submitOrder);
  document.getElementById('live-review-form').addEventListener('submit', submitReview);
  document.getElementById('live-logout').addEventListener('click', (event) => {
    event.preventDefault();
    logout();
  });

  document.addEventListener('click', (event) => {
    const target = event.target.closest('button');
    if (!target) return;
    if (target.dataset.orderOffer) openOrderModal(target.dataset.orderOffer);
    if (target.dataset.payOrder) payOrder(target.dataset.payOrder);
    if (target.dataset.acceptOrder) acceptOrder(target.dataset.acceptOrder);
    if (target.dataset.completeOrder) completeOrder(target.dataset.completeOrder);
    if (target.dataset.reviewOrder) openReviewModal(target.dataset.reviewOrder);
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeModals();
  });
}

async function boot() {
  bindEvents();

  const token = window.PetCareSession.readToken();
  if (!token) {
    redirectToLogin('auth');
    return;
  }

  try {
    const user = await api('/api/auth/me');
    state.user = user;
    state.role = user.role;
    state.userId = user.id;
    renderUser();
  } catch (error) {
    if (error.message === 'Сессия истекла') return;
    window.PetCareSession.clear();
    redirectToLogin('expired');
    return;
  }

  await refreshAll();
}

boot();
