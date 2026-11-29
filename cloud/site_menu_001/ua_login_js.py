"""The one login window of the site, served as /video/order/ua-login.js (SITE-MENU-001, session 49).

The script text lives here so the release package carries only checked Python files; candidate_builder writes it
to video/order/ua-login.js byte for byte.
"""
JS = r'''/* «Особистий кабінет» — the one login window of the site (SITE-MENU-001, session 49; owner 2026-11-29).
   Served as /video/order/ua-login.js; the menu block (ua_site_menu) loads it on every page.
   - Tells the page who is logged in: window.uaAuctionClient and the 'ua-auction-client' event (the Korea bid step
     uses them), as the Korea login line did before.
   - A click on [data-ua-login]: logged in — the link opens the cabinet; not logged in — the login window opens.
   - The window: phone + password (the manager gives them after the contract), 👁 shows / hides the password; the
     browser is offered to save the password (the form is not emptied before it is closed; PasswordCredential where
     there is one). After the login: on a page with auction lots (#kl-card) the visitor stays (the bid form appears),
     elsewhere the cabinet opens. Talks only to /api/auction/me and /api/auction/login (ua_auction_web). */
(function () {
  "use strict";
  if (window.uaLogin) return;
  var CABINET = "/video/kabinet.html";
  var T = {
    title: ["Особистий кабінет", "Личный кабинет", "პირადი კაბინეტი"],
    hint: ["Логін і пароль видає менеджер після договору.", "Логин и пароль выдаёт менеджер после договора.",
           "ლოგინს და პაროლს მენეჯერი გასცემს ხელშეკრულების შემდეგ."],
    password: ["Пароль", "Пароль", "პაროლი"],
    enter: ["Увійти", "Войти", "შესვლა"],
    close: ["Закрити", "Закрыть", "დახურვა"],
    show: ["Показати пароль", "Показать пароль", "პაროლის ჩვენება"],
    hide: ["Сховати пароль", "Скрыть пароль", "პაროლის დამალვა"],
    login: ["Невірний логін або пароль", "Неверный логин или пароль", "არასწორი ლოგინი ან პაროლი"],
    too_many: ["Забагато спроб. Спробуйте за 15 хвилин", "Слишком много попыток. Попробуйте через 15 минут",
               "ძალიან ბევრი მცდელობა. სცადეთ 15 წუთში"],
    other: ["Не вдалося увійти. Спробуйте ще раз", "Не удалось войти. Попробуйте ещё раз",
            "შესვლა ვერ მოხერხდა. სცადეთ თავიდან"]
  };
  var CSS = ".ual{width:min(420px,94vw);border:0;border-radius:16px;padding:20px;background:#0B1524;color:#fff;" +
    "font:16px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif}" +
    ".ual::backdrop{background:rgba(0,0,0,.7)}.ual form{display:grid;gap:10px;margin:0}.ual h3{margin:0 0 4px;font-size:20px}" +
    ".ual p{margin:0;color:#cfd8e6}.ual input{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;" +
    "border:1px solid #2a3b55;background:#13233a;color:#fff;font-size:16px}" +
    ".ual-pass{position:relative}.ual-pass input{padding-right:52px}" +
    ".ual-eye{position:absolute;right:6px;top:50%;transform:translateY(-50%);width:42px;height:38px;border:0;" +
    "border-radius:8px;background:#1c2f4a;color:#fff;font-size:20px;cursor:pointer}" +
    ".ual-error{color:#ff6b6b;min-height:1.2em}" +
    ".ual-go,.ual-x{min-height:48px;border-radius:12px;font-size:17px;font-weight:700;cursor:pointer}" +
    ".ual-go{border:0;background:linear-gradient(90deg,#ffd000,#ff8a00);color:#0B1524}" +
    ".ual-x{border:1px solid #2a3b55;background:none;color:#fff}";
  var dialog = null, client = null;

  function lang() {
    var l = (document.documentElement.lang || "uk").slice(0, 2);
    return l === "ru" ? 1 : l === "ka" ? 2 : 0;
  }
  function t(key) { return T[key][lang()]; }
  function tell(c) {
    client = c || null;
    window.uaAuctionClient = client;
    document.dispatchEvent(new CustomEvent("ua-auction-client", { detail: client }));
  }
  function build() {
    var style = document.createElement("style");
    style.textContent = CSS;
    document.head.appendChild(style);
    dialog = document.createElement("dialog");
    dialog.className = "ual";
    dialog.innerHTML =
      '<form method="post" action="#"><h3></h3><p class="ual-hint"></p>' +
      '<input name="phone" type="tel" autocomplete="username" placeholder="+380…" required>' +
      '<div class="ual-pass"><input name="password" type="password" autocomplete="current-password" required>' +
      '<button type="button" class="ual-eye">👁</button></div>' +
      '<span class="ual-error" role="alert"></span>' +
      '<button type="submit" class="ual-go"></button><button type="button" class="ual-x"></button></form>';
    document.body.appendChild(dialog);
    var form = dialog.querySelector("form"), pass = form.password, eye = dialog.querySelector(".ual-eye");
    function hidden(yes) {
      pass.type = yes ? "password" : "text";
      eye.textContent = yes ? "👁" : "🙈";
      eye.setAttribute("aria-label", t(yes ? "show" : "hide"));
    }
    eye.addEventListener("click", function () { hidden(pass.type !== "password"); });
    dialog.querySelector(".ual-x").addEventListener("click", function () { dialog.close(); });
    dialog.addEventListener("close", function () { hidden(true); });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      hidden(true);  // the password manager knows the field as a password field
      var error = dialog.querySelector(".ual-error"), phone = form.phone.value, password = pass.value;
      error.textContent = "";
      fetch("/api/auction/login", {
        method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone: phone, password: password })
      }).then(function (r) {
        return r.json().then(function (d) {
          if (!r.ok) { error.textContent = (T[d.error] || T.other)[lang()]; return; }
          var saved = Promise.resolve();
          if (window.PasswordCredential && navigator.credentials) {
            try {
              saved = navigator.credentials.store(new PasswordCredential({ id: phone, password: password }))
                .catch(function () {});
            } catch (ignore) {}
          }
          saved.then(function () {
            dialog.close();
            form.reset();
            tell(d.client);
            if (!document.getElementById("kl-card")) location.href = CABINET;
          });
        });
      }).catch(function () { error.textContent = t("other"); });
    });
  }
  function open() {
    if (!dialog) build();
    dialog.querySelector("h3").textContent = t("title");
    dialog.querySelector(".ual-hint").textContent = t("hint");
    dialog.querySelector("form").password.placeholder = t("password");
    dialog.querySelector(".ual-go").textContent = t("enter");
    dialog.querySelector(".ual-x").textContent = t("close");
    dialog.querySelector(".ual-eye").setAttribute("aria-label", t("show"));
    dialog.querySelector(".ual-error").textContent = "";
    if (dialog.showModal) dialog.showModal(); else location.href = CABINET;
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("[data-ua-login]");
    if (!a || client) return;  // logged in: the link opens the cabinet
    e.preventDefault();
    open();
  }, true);  // capture: the menu keeps its clicks to itself (the card header opens the home page on a click)
  fetch("/api/auction/me", { credentials: "same-origin" })
    .then(function (r) { return r.ok ? r.json() : {}; })
    .then(function (d) { tell(d.client); })
    .catch(function () { tell(null); });
  window.uaLogin = { open: open };
})();
'''
