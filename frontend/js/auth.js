/* PetCare · вход по почте и паролю через API-шлюз. */

(function () {
  "use strict";

  const session = window.PetCareSession;
  const form = document.getElementById("login-form");
  const emailInput = document.getElementById("login-email");
  const passwordInput = document.getElementById("login-password");
  const rememberInput = document.getElementById("login-remember");
  const submitButton = document.getElementById("login-submit");
  const errorBox = document.getElementById("login-error");
  const errorText = document.getElementById("login-error-text");
  const noticeBox = document.getElementById("auth-notice");
  const passwordToggle = document.getElementById("password-toggle");

  function showNotice(message) {
    noticeBox.textContent = message;
    noticeBox.hidden = !message;
  }

  function showError(message) {
    errorText.textContent = message;
    errorBox.hidden = false;
    emailInput.classList.remove("input--error");
    passwordInput.classList.remove("input--error");
  }

  function clearError() {
    errorBox.hidden = true;
    emailInput.classList.remove("input--error");
    passwordInput.classList.remove("input--error");
  }

  function detailMessage(payload, status) {
    const detail = payload && payload.detail;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length) {
      return detail.map((item) => item.msg || String(item)).join("; ");
    }
    if (status === 401) return "Неверный адрес почты или пароль.";
    if (status === 403) return "Вход для этой учётной записи запрещён.";
    return `Не удалось выполнить вход (ошибка ${status}).`;
  }

  async function request(path, options = {}) {
    const response = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const text = await response.text();
    let payload = null;
    try {
      payload = text ? JSON.parse(text) : null;
    } catch (error) {
      payload = text;
    }
    if (!response.ok) {
      const failure = new Error(detailMessage(payload, response.status));
      failure.status = response.status;
      throw failure;
    }
    return payload;
  }

  function readNotice() {
    const params = new URLSearchParams(window.location.search);
    const reason = params.get("reason");
    if (reason === "expired") {
      showNotice("Сессия истекла. Войдите снова, чтобы продолжить работу.");
    } else if (reason === "logout") {
      showNotice("Вы вышли из системы. До встречи!");
    } else if (reason === "auth") {
      showNotice("Для доступа к личному кабинету требуется вход.");
    }
  }

  async function redirectIfAuthenticated() {
    if (!session.readToken()) return;
    try {
      await request("/api/auth/me", { headers: session.authHeaders() });
      window.location.replace("live.html");
    } catch (error) {
      if (error.status === 401 || error.status === 403) {
        session.clear();
      }
    }
  }

  function togglePassword() {
    const visible = passwordInput.type === "text";
    passwordInput.type = visible ? "password" : "text";
    passwordToggle.textContent = visible ? "Показать" : "Скрыть";
    passwordToggle.setAttribute("aria-label", visible ? "Показать пароль" : "Скрыть пароль");
    passwordInput.focus();
  }

  async function submitLogin(event) {
    event.preventDefault();
    clearError();

    if (!form.reportValidity()) return;

    const email = emailInput.value.trim().toLowerCase();
    const password = passwordInput.value;
    submitButton.disabled = true;
    const initialLabel = submitButton.innerHTML;
    submitButton.textContent = "Проверяем…";

    try {
      const payload = await request("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      session.save(payload.access_token, payload.user, rememberInput.checked);
      window.location.replace("live.html");
    } catch (error) {
      showError(error.message);
      passwordInput.classList.add("input--error");
      passwordInput.focus();
      passwordInput.select();
    } finally {
      submitButton.disabled = false;
      submitButton.innerHTML = initialLabel;
    }
  }

  function bind() {
    readNotice();
    redirectIfAuthenticated();

    form.addEventListener("submit", submitLogin);
    passwordToggle.addEventListener("click", togglePassword);
    emailInput.addEventListener("input", clearError);
    passwordInput.addEventListener("input", clearError);

    const enteredEmail = new URLSearchParams(window.location.search).get("email");
    if (enteredEmail) {
      emailInput.value = enteredEmail;
      passwordInput.focus();
    }
  }

  bind();
})();
