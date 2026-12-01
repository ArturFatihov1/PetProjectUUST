/* PetCare · хранение токена доступа и профиля активной сессии. */

(function () {
  "use strict";

  const TOKEN_KEY = "petcare_access_token";
  const USER_KEY = "petcare_user";

  function get(store, key) {
    try {
      return store.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function put(store, key, value) {
    try {
      store.setItem(key, value);
    } catch (error) {
      /* приватный режим браузера может запрещать storage */
    }
  }

  function remove(store, key) {
    try {
      store.removeItem(key);
    } catch (error) {
      /* no-op */
    }
  }

  function readToken() {
    return get(window.localStorage, TOKEN_KEY) || get(window.sessionStorage, TOKEN_KEY);
  }

  function readUser() {
    const raw =
      get(window.localStorage, USER_KEY) || get(window.sessionStorage, USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch (error) {
      return null;
    }
  }

  function save(token, user, remember) {
    clear();
    const store = remember ? window.localStorage : window.sessionStorage;
    put(store, TOKEN_KEY, token);
    put(store, USER_KEY, JSON.stringify(user));
  }

  function clear() {
    remove(window.localStorage, TOKEN_KEY);
    remove(window.localStorage, USER_KEY);
    remove(window.sessionStorage, TOKEN_KEY);
    remove(window.sessionStorage, USER_KEY);
  }

  function authHeaders() {
    const token = readToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  }

  window.PetCareSession = {
    readToken,
    readUser,
    save,
    clear,
    authHeaders,
  };
})();
