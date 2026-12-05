(function () {
  const messagesEl = document.getElementById("tgMessages");
  const textInput = document.getElementById("tgTextInput");
  const inputForm = document.getElementById("tgInputForm");
  const attachBtn = document.getElementById("tgAttachBtn");
  const photoInput = document.getElementById("tgPhotoInput");
  const modeClientBtn = document.getElementById("modeClientBtn");
  const modeAdminBtn = document.getElementById("modeAdminBtn");
  const phoneClientTab = document.getElementById("phoneClientTab");
  const phoneAdminTab = document.getElementById("phoneAdminTab");
  const langToggleBtn = document.getElementById("langToggleBtn");
  const openWebLink = document.getElementById("openWebLink");
  const webFrame = document.getElementById("webPreviewFrame");
  const refreshWebBtn = document.getElementById("refreshWebBtn");
  const channelFeed = document.getElementById("channelFeed");
  const tgBotTitle = document.getElementById("tgBotTitle");

  const I18N = {
    en: {
      studioHeading: "Angelina • PrimeRealtors — Interactive Preview Studio",
      studioSubheading: "Test the Client Bot, Angelina's Phone Admin (/admin), Telegram Channel Auto-Post, and Live Noir Website",
      modeClient: "Client Bot (/start)",
      modeAdmin: "Angelina Admin (/admin)",
      langBtn: "Language: EN (Switch to UA)",
      openWeb: "Open Website Only ↗",
      botSub: "bot • English preview (real bot is Ukrainian)",
      inputPlaceholder: "Type a message or admin input…",
      sendBtn: "Send",
      channelHeading: "Telegram Channel Auto-Post Preview (@PrimeRealtorsVIP)",
      channelHint: "Auto-updates when Angelina publishes in /admin",
      webHeading: "Live Noir / VIP Website (Auto-Synced)",
      refreshBtn: "Refresh",
      deals: { sale: "For Sale", rent: "For Rent" },
      ptypes: { apartment: "Apartment", house: "House", office: "Office", parking: "Parking", storage: "Storage" },
      ptypesPlural: { apartment: "Apartments", house: "Houses", office: "Offices", parking: "Parking", storage: "Storages" },
      statuses: { active: "Active", sold: "Sold", rented: "Rented" },
      welcome: (brand) =>
        `<b>${brand}</b>\n<i>Private Luxury Real Estate Collection</i>\n\nWelcome! Choose an option below to explore properties or test Angelina's phone admin:`,
      btnBrowse: "Browse Properties",
      btnBuy: "Buy",
      btnRent: "Rent",
      btnAlertsOn: "New Listing Alerts (Free)",
      btnAlertsOff: "Turn Off Listing Alerts",
      btnBio: "About Angelina",
      btnSupport: "Support",
      btnContact: "Contact Angelina",
      btnOpenAdmin: "Open Angelina Admin (/admin)",
      btnMenu: "Menu",
      btnBack: "← Back",
      btnCancel: "Cancel",
      btnNewSearch: "New Search",
      btnBookViewing: "Book Private Viewing",
      btnSupportProp: (id) => `Support for #${id}`,
      stepDeal: "<b>Property Search</b>\n\nStep 1 of 5 — Choose deal type:",
      allDeals: "All Deals",
      stepType: (d) => `<b>${d}</b>\n\nStep 2 of 5 — Choose property category:`,
      allTypes: "All Categories",
      stepState: (t) => `<b>${t}</b>\n\nStep 3 of 5 — Choose State / Oblast:`,
      allStates: "All of Ukraine",
      stepCity: "Step 4 of 5 — Choose City:",
      allCities: "All Cities in State",
      stepArea: "Step 5 of 5 — Choose Area / District:",
      allAreas: "All Areas in City",
      noResults: "No active listings matched those filters. Try widening your search or check Admin mode to add one!",
      inquiryPrompt: "Type your phone number or Telegram @username below to simulate sending a viewing request to Angelina:",
      inquirySaved: "Thank you! Your viewing request was saved and forwarded to Angelina.",
      adminWelcome:
        "<b>Angelina's Phone Admin (/admin)</b>\n\nAdd listings, upload photos, set USD & UAH prices, mark properties Sold/Rented, or edit her Bio — everything syncs live to the Channel and Website on the right:",
      adminAdd: "+ Add New Listing",
      adminList: "Manage Listings (Price / Sold / Delete)",
      adminBio: "Edit Bio & Contact Address",
      adminStats: "Stats (Views & Channel Members)",
      adminBackClient: "Switch to Client View",
      admStep1: "<b>New Listing — Step 1</b>\n\nChoose deal type:",
      admStep2: (d) => `<b>New Listing — Step 2</b>\nDeal: <b>${d}</b>\n\nChoose property type:`,
      admStep3: "<b>Step 3</b> — Pick State (or add a new one):",
      admStep4: "<b>Step 4</b> — Pick City (or add a new one):",
      admStep5: "<b>Step 5</b> — Pick Area (or add a new one):",
      admAddState: "+ Add New State",
      admAddCity: "+ Add New City",
      admAddArea: "+ Add New Area",
      admAddress: "<b>Step 5.1 — Street Name &amp; Address</b>\n\nType street name and building/house address (e.g. <code>Instytutska St, 18 / PecherSKY</code>) or tap Skip:",
      admSkipAddress: "Skip Address →",
      admAreaSqm: "<b>Step 6 — Size</b>\n\nType total area in <b>m²</b> below (e.g. <code>185</code>):",
      admUsd: "<b>Step 7 — Price in USD ($)</b>\n\nType USD price below (e.g. <code>550000</code>):",
      admUah: (usd) => `Price in USD: <b>$${usd.toLocaleString("en-US")}</b>\nTap auto-calculate below or type the exact price in <b>UAH (₴)</b>:`,
      admTitle: "<b>Step 9 — Headline</b>\n\nType a luxury headline (e.g. <code>Skyline Penthouse in Pechersk</code>):",
      admDesc: "<b>Step 10 — Write-up</b>\n\nType the property description (layout, finishes, view, amenities):",
      admPhotos: "<b>Step 11 — Photos</b>\n\nClick <b>📎</b> below to upload a photo from your Mac, or tap the demo photo button:",
      admDemoPhoto: "Attach Demo Luxury Photo",
      admSkipPhoto: "Skip Photo →",
      admPublishNow: "Publish Listing Now",
      admPublished: (id) => `<b>Listing #${id} Published!</b>\nCheck the Telegram Channel preview and Live Noir Website on the right — it appeared automatically!`,
      bioTitle: "<b>Edit Angelina's Bio</b>",
      bioPickField: "Choose a field to edit:",
    },
    uk: {
      studioHeading: "Angelina • PrimeRealtors — Інтерактивний тест-стенд",
      studioSubheading: "Перевірте клієнтський бот, кабінет Ангеліни (/admin), автопост у канал та живу Noir / VIP сторінку",
      modeClient: "Режим Клієнта (/start)",
      modeAdmin: "Кабінет Ангеліни (/admin)",
      langBtn: "Мова: UA (Перемкнути на EN)",
      openWeb: "Відкрити веб-сторінку ↗",
      botSub: "бот • українська версія",
      inputPlaceholder: "Напишіть повідомлення або введіть дані…",
      sendBtn: "Надіслати",
      channelHeading: "Попередній перегляд автопосту в Telegram-канал (@PrimeRealtorsVIP)",
      channelHint: "Оновлюється автоматично після публікації в /admin",
      webHeading: "Noir / VIP Веб-сторінка (жива синхронізація)",
      refreshBtn: "Оновити",
      deals: { sale: "Продаж", rent: "Оренда" },
      ptypes: { apartment: "Квартира", house: "Будинок", office: "Офіс", parking: "Паркінг", storage: "Комора" },
      ptypesPlural: { apartment: "Квартири", house: "Будинки", office: "Офіси", parking: "Паркінг", storage: "Комори" },
      statuses: { active: "Активний", sold: "Продано", rented: "Орендовано" },
      welcome: (brand) =>
        `<b>${brand}</b>\n<i>Приватна колекція елітної нерухомості</i>\n\nВітаю! Оберіть потрібний розділ нижче:`,
      btnBrowse: "Обрати нерухомість",
      btnBuy: "Купити",
      btnRent: "Орендувати",
      btnAlertsOn: "Сповіщення про нові об'єкти",
      btnAlertsOff: "Вимкнути сповіщення",
      btnBio: "Про Ангеліну",
      btnSupport: "Підтримка",
      btnContact: "Зв'язатися",
      btnOpenAdmin: "Кабінет Ангеліни (/admin)",
      btnMenu: "Меню",
      btnBack: "← Назад",
      btnCancel: "Скасувати",
      btnNewSearch: "Новий пошук",
      btnBookViewing: "Замовити приватний перегляд",
      btnSupportProp: (id) => `Підтримка по #${id}`,
      stepDeal: "<b>Підбір нерухомості</b>\n\nКрок 1 з 5 — Оберіть формат угоди:",
      allDeals: "Усі угоди",
      stepType: (d) => `<b>${d}</b>\n\nКрок 2 з 5 — Оберіть категорію нерухомості:`,
      allTypes: "Усі категорії",
      stepState: (t) => `<b>${t}</b>\n\nКрок 3 з 5 — Оберіть область:`,
      allStates: "Вся Україна (усі області)",
      stepCity: "Крок 4 з 5 — Оберіть місто:",
      allCities: "Усі міста області",
      stepArea: "Крок 5 з 5 — Оберіть район:",
      allAreas: "Усі райони міста",
      noResults: "На жаль, за обраними параметрами немає активних об'єктів.",
      inquiryPrompt: "Введіть ваш телефон або Telegram @username у полі внизу:",
      inquirySaved: "Дякуємо! Запит збережено та надіслано Ангеліні.",
      adminWelcome:
        "<b>Кабінет Ангеліни • PrimeRealtors</b>\n\nДодавайте об'єкти, ціни в USD/UAH, змінюйте статуси та редагуйте Біо:",
      adminAdd: "+ Додати об'єкт",
      adminList: "Мої об'єкти",
      adminBio: "Редагувати Біо та контакти",
      adminStats: "Статистика (перегляди та канал)",
      adminBackClient: "До меню клієнта",
      admStep1: "<b>Новий об'єкт — Крок 1</b>\n\nОберіть тип угоди:",
      admStep2: (d) => `<b>Новий об'єкт — Крок 2</b>\nУгода: <b>${d}</b>\n\nОберіть категорію:`,
      admStep3: "<b>Крок 3</b> — Оберіть область:",
      admStep4: "<b>Крок 4</b> — Оберіть місто:",
      admStep5: "<b>Крок 5</b> — Оберіть район:",
      admAddState: "+ Додати нову область",
      admAddCity: "+ Додати нове місто",
      admAddArea: "+ Додати новий район",
      admAddress: "<b>Крок 5.1 — Контактна адреса / ЖК</b>\n\nВведіть вулицю або назву ЖК, або натисніть «Пропустити»:",
      admSkipAddress: "Пропустити →",
      admAreaSqm: "<b>Крок 6 — Площа</b>\n\nВведіть площу в <b>м²</b> (наприклад <code>165</code>):",
      admUsd: "<b>Ціна в USD ($)</b>\n\nВведіть суму в доларах внизу:",
      admUah: (usd) => `Ціна в USD: <b>$${usd.toLocaleString("uk-UA")}</b>\nНатисніть авторозрахунок або введіть суму в <b>UAH (₴)</b>:`,
      admTitle: "<b>Заголовок</b>\n\nВведіть заголовок об'єкта:",
      admDesc: "<b>Опис</b>\n\nНапишіть опис об'єкта:",
      admPhotos: "<b>Фотографії</b>\n\nНатисніть <b>📎</b> або додайте демо-фото нижче:",
      admDemoPhoto: "Додати демо-фото інтер'єру",
      admSkipPhoto: "Пропустити без фото →",
      admPublishNow: "Опублікувати зараз",
      admPublished: (id) => `<b>Об'єкт #${id} опубліковано!</b>\nПеревірте канал та веб-сторінку справа.`,
      bioTitle: "<b>Редактор Біо</b>",
      bioPickField: "Оберіть поле для редагування:",
    },
  };

  let state = {
    lang: "en",
    mode: "client",
    subscribed: false,
    rate: Number(window.__INITIAL_RATE__ || 41.5),
    rateSource: String(window.__INITIAL_RATE_SOURCE__ || "live"),
    locations: [],
    bio: {},
    search: { deal_type: "", property_type: "", state_id: "", city_id: "", area_id: "", results: [], idx: 0 },
    inputStep: null,
    inquiryPropId: null,
    draft: {},
    editingBioField: null,
  };

  function t() {
    return I18N[state.lang];
  }

  function applyStudioChrome() {
    const tr = t();
    document.getElementById("studioHeading").textContent = tr.studioHeading;
    document.getElementById("studioSubheading").textContent = tr.studioSubheading;
    modeClientBtn.textContent = tr.modeClient;
    modeAdminBtn.textContent = tr.modeAdmin;
    langToggleBtn.textContent = tr.langBtn;
    openWebLink.textContent = tr.openWeb;
    openWebLink.href = `/?lang=${state.lang}`;
    document.getElementById("tgBotSubtitle").textContent = tr.botSub;
    textInput.placeholder = tr.inputPlaceholder;
    document.getElementById("tgSendBtn").textContent = tr.sendBtn;
    document.getElementById("channelHeading").textContent = tr.channelHeading;
    document.getElementById("channelHint").textContent = tr.channelHint;
    document.getElementById("webHeading").textContent = tr.webHeading;
    refreshWebBtn.textContent = tr.refreshBtn;
    reloadWebPreview();
  }

  function reloadWebPreview() {
    if (webFrame) {
      webFrame.src = `/?lang=${state.lang}&t=${Date.now()}`;
    }
  }

  refreshWebBtn?.addEventListener("click", reloadWebPreview);

  async function refreshLocations() {
    const r = await fetch("/api/locations");
    if (r.ok) state.locations = await r.json();
  }

  async function refreshBio() {
    const r = await fetch("/api/bio");
    if (r.ok) {
      state.bio = await r.json();
      if (tgBotTitle && state.bio.brand_name) {
        tgBotTitle.textContent = state.bio.brand_name;
      }
    }
  }

  function formatBotHtml(raw) {
    return String(raw || "").replace(/\n/g, "<br>");
  }

  function formatPropCard(p) {
    if (state.lang === "uk") return p.telegram_caption;
    const tr = t();
    const deal = tr.deals[p.deal_type] || p.deal_type;
    const ptype = tr.ptypes[p.property_type] || p.property_type;
    const suffix = p.deal_type === "rent" ? " / month" : "";
    const statusLine = p.status !== "active" ? `\n<b>Status:</b> ${tr.statuses[p.status] || p.status}` : "";
    const addressLine = p.address ? `\n<b>Address:</b> ${p.address}` : "";
    const contactParts = [
      p.contact_telegram || state.bio.telegram_handle,
      p.contact_phone || state.bio.phone,
      state.bio.office_address,
    ].filter(Boolean);
    const contactLine = contactParts.length
      ? `\n\n<b>Contact / Support:</b> ${contactParts.join(" • ")}`
      : "";
    const amenities = [];
    if (p.has_generator) amenities.push("<b>Generator:</b> ✅");
    if (p.has_inverter) amenities.push("<b>Inverter:</b> ✅");
    if (p.has_pool) amenities.push("<b>Pool:</b> ✅");
    if (p.pet_friendly) amenities.push("<b>Animal Friendly:</b> ✅");
    if (p.has_security) amenities.push("<b>Security:</b> ✅");
    const amenitiesBlock = amenities.length ? `\n\n${amenities.join("\n")}` : "";
    return (
      `<b>${p.title}</b>\n` +
      `<code>#${p.id}</code>  •  <i>${deal} • ${ptype}</i>\n\n` +
      `<b>Location:</b> ${p.city_name}, ${p.area_name} (${p.state_name})` +
      addressLine +
      `\n<b>Area:</b> ${p.area_formatted} m²` +
      (p.rooms ? `\n<b>Rooms:</b> ${p.rooms}` : "") +
      (p.floor ? `\n<b>Floor:</b> ${p.floor}` : "") +
      amenitiesBlock +
      `\n\n<b>Price:</b> <b>${p.price_usd_formatted}${suffix}</b>  |  ${p.price_uah_formatted}${suffix}` +
      `\n<b>Views:</b> ${Number(p.views_count || 0)}` +
      statusLine +
      `\n\n${p.description}` +
      contactLine +
      `\n\n<i>Angelina • PrimeRealtors</i>`
    );
  }

  function addMessage({ sender = "bot", html = "", photoUrl = null, buttons = [] }) {
    const wrap = document.createElement("div");
    wrap.className = `msg-wrap ${sender}`;
    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    if (photoUrl) {
      const img = document.createElement("img");
      img.className = "msg-photo";
      img.src = photoUrl;
      bubble.appendChild(img);
    }
    const content = document.createElement("div");
    content.innerHTML = formatBotHtml(html);
    bubble.appendChild(content);
    wrap.appendChild(bubble);

    if (buttons.length) {
      const kb = document.createElement("div");
      kb.className = "inline-kb";
      buttons.forEach((row) => {
        const rowEl = document.createElement("div");
        rowEl.className = "inline-row";
        row.forEach((btn) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "tg-btn";
          b.textContent = btn.text;
          b.addEventListener("click", () => {
            addMessage({ sender: "user", html: btn.text });
            btn.onClick();
          });
          rowEl.appendChild(b);
        });
        kb.appendChild(rowEl);
      });
      wrap.appendChild(kb);
    }
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  // ---------- CLIENT FLOW ----------

  async function showClientMenu() {
    state.inputStep = null;
    await refreshBio();
    const tr = t();
    addMessage({
      html: tr.welcome(state.bio.brand_name || "Angelina • PrimeRealtors"),
      buttons: [
        [{ text: tr.btnBrowse, onClick: startSearch }],
        [
          { text: tr.btnBuy, onClick: () => { state.search = { deal_type: "sale" }; pickPropertyType(); } },
          { text: tr.btnRent, onClick: () => { state.search = { deal_type: "rent" }; pickPropertyType(); } },
        ],
        [{
          text: state.subscribed ? tr.btnAlertsOff : tr.btnAlertsOn,
          onClick: () => {
            state.subscribed = !state.subscribed;
            const msg = state.subscribed
              ? (state.lang === "uk"
                  ? "<b>Сповіщення увімкнено.</b>\nЩойно Ангеліна додасть новий об'єкт, ви отримаєте повідомлення з фото та деталями прямо тут у боті. Вимкнути можна будь-коли."
                  : "<b>Listing alerts enabled.</b>\nWhenever Angelina publishes a new property, you will receive a direct message right here with photos, pricing, and details. You can turn this off anytime.")
              : (state.lang === "uk"
                  ? "<b>Сповіщення вимкнено.</b>\nВи більше не отримуватимете автоматичні повідомлення про нові об'єкти."
                  : "<b>Listing alerts turned off.</b>\nYou will no longer receive automatic new-listing messages.");
            addMessage({ html: msg });
            showClientMenu();
          },
        }],
        [
          { text: tr.btnBio, onClick: showBio },
          { text: tr.btnSupport, onClick: () => showSupport(null) },
        ],
        [{ text: tr.btnContact, onClick: () => startInquiry(null) }],
        [{ text: tr.btnOpenAdmin, onClick: () => switchMode("admin") }],
      ],
    });
  }

  async function showBio() {
    await refreshBio();
    const tr = t();
    const portrait = state.bio.portrait_path ? `/uploads/${state.bio.portrait_path}` : null;
    addMessage({
      photoUrl: portrait,
      html: state.bio.telegram_html || "",
      buttons: [
        [{ text: tr.btnContact, onClick: () => startInquiry(null) }],
        [{ text: tr.btnBrowse, onClick: startSearch }, { text: tr.btnMenu, onClick: showClientMenu }],
      ],
    });
  }

  function startSearch() {
    const tr = t();
    state.search = { deal_type: "", property_type: "", state_id: "", city_id: "", area_id: "", results: [], idx: 0 };
    addMessage({
      html: tr.stepDeal,
      buttons: [
        [
          { text: tr.deals.sale, onClick: () => { state.search.deal_type = "sale"; pickPropertyType(); } },
          { text: tr.deals.rent, onClick: () => { state.search.deal_type = "rent"; pickPropertyType(); } },
        ],
        [{ text: tr.allDeals, onClick: () => { state.search.deal_type = ""; pickPropertyType(); } }],
        [{ text: tr.btnBack, onClick: showClientMenu }],
      ],
    });
  }

  function pickPropertyType() {
    const tr = t();
    const dealName = tr.deals[state.search.deal_type] || tr.allDeals;
    addMessage({
      html: tr.stepType(dealName),
      buttons: [
        [
          { text: tr.ptypesPlural.apartment, onClick: () => { state.search.property_type = "apartment"; pickState(); } },
          { text: tr.ptypesPlural.house, onClick: () => { state.search.property_type = "house"; pickState(); } },
        ],
        [
          { text: tr.ptypesPlural.office, onClick: () => { state.search.property_type = "office"; pickState(); } },
          { text: tr.ptypesPlural.parking, onClick: () => { state.search.property_type = "parking"; pickState(); } },
        ],
        [
          { text: tr.ptypesPlural.storage, onClick: () => { state.search.property_type = "storage"; pickState(); } },
        ],
        [{ text: tr.allTypes, onClick: () => { state.search.property_type = ""; pickState(); } }],
        [{ text: tr.btnBack, onClick: startSearch }],
      ],
    });
  }

  async function pickState() {
    await refreshLocations();
    const tr = t();
    const rows = state.locations.map((s) => [{
      text: s.name,
      onClick: () => { state.search.state_id = String(s.id); pickCity(s); },
    }]);
    rows.push([{ text: tr.allStates, onClick: () => { state.search.state_id = ""; runSearch(); } }]);
    rows.push([{ text: tr.btnBack, onClick: pickPropertyType }]);
    addMessage({
      html: tr.stepState(tr.ptypesPlural[state.search.property_type] || tr.allTypes),
      buttons: rows,
    });
  }

  function pickCity(stateObj) {
    const tr = t();
    const cities = stateObj.cities || [];
    if (!cities.length) return runSearch();
    const rows = cities.map((c) => [{
      text: c.name,
      onClick: () => { state.search.city_id = String(c.id); pickArea(c, stateObj); },
    }]);
    rows.push([{ text: tr.allCities, onClick: () => { state.search.city_id = ""; runSearch(); } }]);
    rows.push([{ text: tr.btnBack, onClick: pickState }]);
    addMessage({ html: tr.stepCity, buttons: rows });
  }

  function pickArea(cityObj, stateObj) {
    const tr = t();
    const areas = cityObj.areas || [];
    if (!areas.length) return runSearch();
    const rows = areas.map((a) => [{
      text: a.name,
      onClick: () => { state.search.area_id = String(a.id); runSearch(); },
    }]);
    rows.push([{ text: tr.allAreas, onClick: () => { state.search.area_id = ""; runSearch(); } }]);
    rows.push([{ text: tr.btnBack, onClick: () => pickCity(stateObj) }]);
    addMessage({ html: tr.stepArea, buttons: rows });
  }

  async function runSearch() {
    const tr = t();
    const params = new URLSearchParams();
    if (state.search.deal_type) params.set("deal_type", state.search.deal_type);
    if (state.search.property_type) params.set("property_type", state.search.property_type);
    if (state.search.state_id) params.set("state_id", state.search.state_id);
    if (state.search.city_id) params.set("city_id", state.search.city_id);
    if (state.search.area_id) params.set("area_id", state.search.area_id);
    const resp = await fetch(`/api/properties?${params.toString()}`);
    const items = await resp.json();
    state.search.results = items;
    state.search.idx = 0;
    if (!items.length) {
      addMessage({
        html: tr.noResults,
        buttons: [
          [{ text: tr.btnNewSearch, onClick: startSearch }],
          [{ text: tr.btnMenu, onClick: showClientMenu }],
        ],
      });
      return;
    }
    showResultCard(0);
  }

  async function showResultCard(idx) {
    const tr = t();
    const items = state.search.results;
    state.search.idx = ((idx % items.length) + items.length) % items.length;
    const p = items[state.search.idx];
    try {
      const vr = await fetch(`/api/preview/property/${p.id}/view`, { method: "POST" });
      if (vr.ok) {
        const vdata = await vr.json();
        p.views_count = vdata.views_count;
      }
    } catch {}
    const buttons = [];
    if (items.length > 1) {
      buttons.push([
        { text: "← Prev", onClick: () => showResultCard(state.search.idx - 1) },
        { text: `${state.search.idx + 1} / ${items.length}`, onClick: () => {} },
        { text: "Next →", onClick: () => showResultCard(state.search.idx + 1) },
      ]);
    }
    buttons.push([{ text: tr.btnBookViewing, onClick: () => startInquiry(p.id) }]);
    buttons.push([{
      text: state.lang === "uk" ? "Переслати / Поділитися" : "Forward / Share to Another Account",
      onClick: () => simulateForward(p),
    }]);
    buttons.push([{ text: tr.btnSupportProp(p.id), onClick: () => showSupport(p) }]);
    buttons.push([
      { text: tr.btnNewSearch, onClick: startSearch },
      { text: tr.btnMenu, onClick: showClientMenu },
    ]);
    addMessage({
      photoUrl: p.media_urls?.[0] || null,
      html: formatPropCard(p),
      buttons,
    });
  }

  function simulateForward(p) {
    const tr = t();
    const shareUrl = `${window.location.origin}/property/${p.id}`;
    addMessage({
      html:
        (state.lang === "uk"
          ? `<b>Пересилання об'єкта #${p.id}</b>\n\nУ Telegram відкривається вибір контакту або чату. Повідомлення для пересилання:\n\n`
          : `<b>Forwarding Listing #${p.id}</b>\n\nIn real Telegram, this opens your contact/chat picker. Shared message preview:\n\n`) +
        `<blockquote><b>${p.title}</b> (#${p.id}) — ${p.price_usd_formatted} | ${p.price_uah_formatted}\n${p.city_name}, ${p.area_name}\n${shareUrl}</blockquote>`,
      buttons: [[{ text: tr.btnMenu, onClick: showClientMenu }]],
    });
  }

  async function showSupport(prop) {
    await refreshBio();
    const tr = t();
    const statsResp = await fetch("/api/stats");
    const stats = statsResp.ok ? await statsResp.json() : { channel_members_count: 0 };
    state.inputStep = "inquiry";
    state.inquiryPropId = prop ? prop.id : null;

    const lines = [
      state.lang === "uk" ? "<b>Підтримка клієнтів • PrimeRealtors</b>" : "<b>Client Support • PrimeRealtors</b>",
      "",
    ];
    if (prop) {
      lines.push(
        state.lang === "uk"
          ? `<b>Об'єкт:</b> <code>#${prop.id}</code> — ${prop.title}`
          : `<b>Listing ID:</b> <code>#${prop.id}</code> — ${prop.title}`
      );
      lines.push(
        state.lang === "uk"
          ? `<b>Переглядів:</b> ${Number(prop.views_count || 0)}`
          : `<b>Views:</b> ${Number(prop.views_count || 0)}`
      );
      lines.push("");
    }
    if (state.bio.office_address) {
      lines.push(`<b>${state.lang === "uk" ? "Контактна адреса" : "Contact Address"}:</b> ${state.bio.office_address}`);
    }
    if (state.bio.telegram_handle) lines.push(`<b>Telegram:</b> ${state.bio.telegram_handle}`);
    if (state.bio.phone) lines.push(`<b>Phone:</b> ${state.bio.phone}`);
    if (state.bio.support_contact) lines.push(`<b>Support:</b> ${state.bio.support_contact}`);
    lines.push(`<b>${state.lang === "uk" ? "Підписників каналу" : "Channel Members"}:</b> ${stats.channel_members_count || 0}`);
    lines.push("");
    lines.push(
      state.lang === "uk"
        ? "Напишіть ваше запитання або номер телефону нижче — Ангеліна відповість особисто:"
        : "Type your question or phone number below — it goes directly to Angelina:"
    );

    addMessage({
      html: lines.join("\n"),
      buttons: [[{ text: tr.btnCancel, onClick: showClientMenu }]],
    });
    textInput.focus();
  }

  function startInquiry(propId) {
    const tr = t();
    state.inputStep = "inquiry";
    state.inquiryPropId = propId;
    addMessage({
      html: tr.inquiryPrompt,
      buttons: [[{ text: tr.btnCancel, onClick: showClientMenu }]],
    });
    textInput.focus();
  }

  // ---------- ADMIN FLOW (/admin) ----------

  function showAdminMenu() {
    state.inputStep = null;
    const tr = t();
    addMessage({
      html: tr.adminWelcome,
      buttons: [
        [{ text: tr.adminAdd, onClick: adminAddStart }],
        [
          { text: tr.adminList, onClick: adminListProperties },
          { text: tr.adminBio, onClick: adminBioMenu },
        ],
        [{ text: tr.adminStats, onClick: adminShowStats }],
        [{ text: tr.adminBackClient, onClick: () => switchMode("client") }],
      ],
    });
  }

  async function adminShowStats() {
    const tr = t();
    const resp = await fetch("/api/stats");
    const st = await resp.json();
    addMessage({
      html:
        (state.lang === "uk" ? "<b>Статистика портфоліо</b>\n\n" : "<b>Portfolio & Channel Stats</b>\n\n") +
        `${state.lang === "uk" ? "Активних об'єктів" : "Active Listings"}: <b>${st.active_count}</b>\n` +
        `${state.lang === "uk" ? "Усього в базі" : "Total Listings"}: <b>${st.total_count}</b>\n` +
        `${state.lang === "uk" ? "Переглядів об'єктів" : "Total Listing Views"}: <b>${st.total_views}</b>\n` +
        `${state.lang === "uk" ? "Підписників каналу" : "Channel Members"}: <b>${st.channel_members_count}</b>\n` +
        `${state.lang === "uk" ? "Підписників сповіщень" : "Alert Subscribers"}: <b>${st.vip_subscribers}</b>`,
      buttons: [[{ text: tr.btnBack, onClick: showAdminMenu }]],
    });
  }

  function adminAddStart() {
    const tr = t();
    state.draft = { media_paths: [], media_urls: [] };
    addMessage({
      html: tr.admStep1,
      buttons: [
        [
          { text: tr.deals.sale, onClick: () => { state.draft.deal_type = "sale"; adminPickPtype(); } },
          { text: tr.deals.rent, onClick: () => { state.draft.deal_type = "rent"; adminPickPtype(); } },
        ],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  function adminPickPtype() {
    const tr = t();
    addMessage({
      html: tr.admStep2(tr.deals[state.draft.deal_type]),
      buttons: [
        [
          { text: tr.ptypes.apartment, onClick: () => { state.draft.property_type = "apartment"; adminPickState(); } },
          { text: tr.ptypes.house, onClick: () => { state.draft.property_type = "house"; adminPickState(); } },
        ],
        [
          { text: tr.ptypes.office, onClick: () => { state.draft.property_type = "office"; adminPickState(); } },
          { text: tr.ptypes.parking, onClick: () => { state.draft.property_type = "parking"; adminPickState(); } },
        ],
        [
          { text: tr.ptypes.storage, onClick: () => { state.draft.property_type = "storage"; adminPickState(); } },
        ],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  async function adminPickState() {
    await refreshLocations();
    const tr = t();
    const rows = state.locations.map((s) => [{
      text: s.name,
      onClick: () => { state.draft.state_id = s.id; state.draft.state_name = s.name; adminPickCity(s); },
    }]);
    rows.push([{ text: tr.admAddState, onClick: () => {
      state.inputStep = "adm_new_state";
      addMessage({ html: "Type the new State / Oblast name below:" });
      textInput.focus();
    }}]);
    rows.push([{ text: tr.btnCancel, onClick: showAdminMenu }]);
    addMessage({ html: tr.admStep3, buttons: rows });
  }

  function adminPickCity(stateObj) {
    const tr = t();
    const rows = (stateObj.cities || []).map((c) => [{
      text: c.name,
      onClick: () => { state.draft.city_id = c.id; state.draft.city_name = c.name; adminPickArea(c); },
    }]);
    rows.push([{ text: tr.admAddCity, onClick: () => {
      state.inputStep = "adm_new_city";
      addMessage({ html: "Type the new City name below:" });
      textInput.focus();
    }}]);
    rows.push([{ text: tr.btnCancel, onClick: showAdminMenu }]);
    addMessage({ html: tr.admStep4, buttons: rows });
  }

  function adminPickArea(cityObj) {
    const tr = t();
    const rows = (cityObj.areas || []).map((a) => [{
      text: a.name,
      onClick: () => { state.draft.area_id = a.id; state.draft.area_name = a.name; adminPromptAddress(); },
    }]);
    rows.push([{ text: tr.admAddArea, onClick: () => {
      state.inputStep = "adm_new_area";
      addMessage({ html: "Type the new Area / District name below:" });
      textInput.focus();
    }}]);
    rows.push([{ text: tr.btnCancel, onClick: showAdminMenu }]);
    addMessage({ html: tr.admStep5, buttons: rows });
  }

  function adminPromptAddress() {
    const tr = t();
    state.inputStep = "adm_address";
    addMessage({
      html: tr.admAddress,
      buttons: [
        [{ text: tr.admSkipAddress, onClick: () => { state.draft.address = null; adminPromptAreaSqm(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
    textInput.focus();
  }

  function adminPromptAreaSqm() {
    const tr = t();
    state.inputStep = "adm_area_sqm";
    addMessage({ html: tr.admAreaSqm, buttons: [[{ text: tr.btnCancel, onClick: showAdminMenu }]] });
    textInput.focus();
  }

  function adminPromptFloor() {
    const tr = t();
    if (state.draft.property_type === "parking" || state.draft.property_type === "storage") {
      state.draft.floor = null;
      return adminPromptPowerBackup();
    }
    state.inputStep = "adm_floor";
    addMessage({
      html: state.lang === "uk"
        ? "<b>Поверх / Поверховість</b>\n\nВведіть поверх (наприклад <code>14 / 25</code> або <code>2 поверхи</code>) або пропустіть:"
        : "<b>Floor Number</b>\n\nType floor number (e.g. <code>14 / 25</code> or <code>2 floors</code>) or tap Skip:",
      buttons: [
        [{ text: state.lang === "uk" ? "Пропустити →" : "Skip →", onClick: () => { state.draft.floor = null; adminPromptPowerBackup(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
    textInput.focus();
  }

  function adminPromptPowerBackup() {
    const tr = t();
    state.inputStep = null;
    if (state.draft.property_type === "house" || state.draft.property_type === "office") {
      addMessage({
        html: state.lang === "uk" ? "<b>Чи є генератор?</b>" : "<b>Does this property have a Generator?</b>",
        buttons: [
          [
            { text: "Yes", onClick: () => { state.draft.has_generator = true; adminPromptPetFriendly(); } },
            { text: "No", onClick: () => { state.draft.has_generator = false; adminPromptPetFriendly(); } },
          ],
          [{ text: "Skip →", onClick: () => { state.draft.has_generator = null; adminPromptPetFriendly(); } }],
          [{ text: tr.btnCancel, onClick: showAdminMenu }],
        ],
      });
      return;
    }
    if (state.draft.property_type === "apartment") {
      addMessage({
        html: state.lang === "uk" ? "<b>Чи є інвертор у квартирі?</b>" : "<b>Does this flat have an Inverter?</b>",
        buttons: [
          [
            { text: "Yes", onClick: () => { state.draft.has_inverter = true; adminPromptPetFriendly(); } },
            { text: "No", onClick: () => { state.draft.has_inverter = false; adminPromptPetFriendly(); } },
          ],
          [{ text: "Skip →", onClick: () => { state.draft.has_inverter = null; adminPromptPetFriendly(); } }],
          [{ text: tr.btnCancel, onClick: showAdminMenu }],
        ],
      });
      return;
    }
    adminPromptPetFriendly();
  }

  function adminPromptPetFriendly() {
    const tr = t();
    addMessage({
      html: state.lang === "uk" ? "<b>Чи можна з тваринами (Pet-friendly)?</b>" : "<b>Animal / Pet Friendly?</b>",
      buttons: [
        [
          { text: "Yes", onClick: () => { state.draft.pet_friendly = true; adminPromptSecurity(); } },
          { text: "No", onClick: () => { state.draft.pet_friendly = false; adminPromptSecurity(); } },
        ],
        [{ text: "Skip →", onClick: () => { state.draft.pet_friendly = null; adminPromptSecurity(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  function adminPromptSecurity() {
    const tr = t();
    addMessage({
      html: state.lang === "uk" ? "<b>Чи є охорона / закрита територія?</b>" : "<b>Security / Gated Territory?</b>",
      buttons: [
        [
          { text: "Yes", onClick: () => { state.draft.has_security = true; adminPromptPool(); } },
          { text: "No", onClick: () => { state.draft.has_security = false; adminPromptPool(); } },
        ],
        [{ text: "Skip →", onClick: () => { state.draft.has_security = null; adminPromptPool(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  function adminPromptPool() {
    const tr = t();
    addMessage({
      html: state.lang === "uk" ? "<b>Чи є басейн на території / у комплексі?</b>" : "<b>Does this property have a Pool?</b>",
      buttons: [
        [
          { text: "Yes", onClick: () => { state.draft.has_pool = true; adminPromptUsd(); } },
          { text: "No", onClick: () => { state.draft.has_pool = false; adminPromptUsd(); } },
        ],
        [{ text: "Skip →", onClick: () => { state.draft.has_pool = null; adminPromptUsd(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  function adminPromptUsd() {
    const tr = t();
    state.inputStep = "adm_usd";
    const isRent = state.draft.deal_type === "rent";
    const prompt = isRent
      ? (state.lang === "uk"
          ? "<b>Орендна плата в USD ($ / місяць)</b>\n\nВведіть суму оренди за місяць у доларах внизу (наприклад <code>3500</code>):"
          : "<b>Step 7 — Monthly Rent in USD ($ / month)</b>\n\nType monthly rent in USD below (e.g. <code>3500</code>):")
      : tr.admUsd;
    addMessage({ html: prompt, buttons: [[{ text: tr.btnCancel, onClick: showAdminMenu }]] });
    textInput.focus();
  }

  async function adminPromptUah(usd) {
    const tr = t();
    state.inputStep = "adm_uah";
    try {
      const rr = await fetch("/api/exchange-rate");
      if (rr.ok) {
        const rd = await rr.json();
        if (rd.rate > 0) {
          state.rate = Number(rd.rate);
          state.rateSource = rd.source || "live";
        }
      }
    } catch {}
    const isRent = state.draft.deal_type === "rent";
    const suffix = isRent ? (state.lang === "uk" ? " / міс." : " / month") : "";
    const suggested = Math.round((usd * state.rate) / 100) * 100;
    const rateNote = `${state.rate.toFixed(2)} ₴ • ${state.rateSource}`;
    const msg = state.lang === "uk"
      ? `Ціна в USD: <b>$${usd.toLocaleString("en-US")}${suffix}</b>\nКурс зараз: <b>${rateNote}</b>\nНатисніть авторозрахунок або введіть суму в <b>UAH (₴${suffix})</b>:`
      : `Price in USD: <b>$${usd.toLocaleString("en-US")}${suffix}</b>\nLive rate: <b>${rateNote}</b>\nTap auto-calculate below or type the exact price in <b>UAH (₴${suffix})</b>:`;
    addMessage({
      html: msg,
      buttons: [
        [{ text: `Auto (${state.rate.toFixed(2)}): ${suggested.toLocaleString("en-US")} ₴${suffix}`, onClick: () => {
          state.draft.price_uah = suggested;
          adminPromptTitle();
        }}],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  function adminPromptTitle() {
    const tr = t();
    state.inputStep = "adm_title";
    addMessage({ html: tr.admTitle, buttons: [[{ text: tr.btnCancel, onClick: showAdminMenu }]] });
    textInput.focus();
  }

  function adminPromptDescription() {
    const tr = t();
    state.inputStep = "adm_desc";
    addMessage({ html: tr.admDesc, buttons: [[{ text: tr.btnCancel, onClick: showAdminMenu }]] });
    textInput.focus();
  }

  function adminPromptContactTg() {
    const tr = t();
    state.inputStep = "adm_contact_tg";
    addMessage({
      html:
        state.lang === "uk"
          ? "➕ <b>Контактний Telegram для об'єкта (необов'язково)</b>\n\nВведіть <code>@username</code> (ваш або іншого агента) або натисніть «Пропустити»:"
          : "➕ <b>Listing Contact Telegram (Optional)</b>\n\nType a <code>@username</code> for this listing (yours or a partner's), or tap Skip to use your profile default:",
      buttons: [
        [{ text: state.lang === "uk" ? "Пропустити (за замовчуванням) →" : "Skip (use default) →", onClick: () => { state.draft.contact_telegram = null; adminPromptContactPhone(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
    textInput.focus();
  }

  function adminPromptContactPhone() {
    const tr = t();
    state.inputStep = "adm_contact_phone";
    addMessage({
      html:
        state.lang === "uk"
          ? "➕ <b>Контактний телефон для об'єкта (необов'язково)</b>\n\nВведіть номер телефону для цього об'єкта або натисніть «Пропустити»:"
          : "➕ <b>Listing Contact Phone (Optional)</b>\n\nType a phone number for this listing (yours or a partner's), or tap Skip to use your profile default:",
      buttons: [
        [{ text: state.lang === "uk" ? "Пропустити (за замовчуванням) →" : "Skip (use default) →", onClick: () => { state.draft.contact_phone = null; adminPromptPhotos(); } }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
    textInput.focus();
  }

  function adminPromptPhotos() {
    const tr = t();
    state.inputStep = "adm_photos";
    addMessage({
      html: tr.admPhotos,
      buttons: [
        [{ text: tr.admDemoPhoto, onClick: () => {
          state.draft.media_paths.push("seed_penthouse.jpg");
          state.draft.media_urls.push("/uploads/seed_penthouse.jpg");
          addMessage({ photoUrl: "/uploads/seed_penthouse.jpg", html: `📸 Added photo (${state.draft.media_paths.length})` });
          adminPromptPhotosReady();
        }}],
        [{ text: tr.admSkipPhoto, onClick: adminConfirmPublish }],
      ],
    });
  }

  function adminPromptPhotosReady() {
    const tr = t();
    addMessage({
      html: `Photos attached: <b>${state.draft.media_paths.length}</b>. Add more via 📎 or publish:`,
      buttons: [
        [{ text: `Ready (${state.draft.media_paths.length} photo) — Review`, onClick: adminConfirmPublish }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  function adminConfirmPublish() {
    const tr = t();
    state.inputStep = null;
    const d = state.draft;
    const addrLine = d.address ? `\n${d.address}` : "";
    const floorLine = d.floor ? `\nFloor: ${d.floor}` : "";
    const flags = [];
    if (d.has_generator) flags.push("Generator: ✅");
    if (d.has_inverter) flags.push("Inverter: ✅");
    if (d.has_pool) flags.push("Pool: ✅");
    if (d.pet_friendly) flags.push("Animal Friendly: ✅");
    if (d.has_security) flags.push("Security: ✅");
    const flagsLine = flags.length ? `\n${flags.join("  •  ")}` : "";
    const contactLine = [d.contact_telegram, d.contact_phone].filter(Boolean).join(" • ");
    const suffix = d.deal_type === "rent" ? (state.lang === "uk" ? " / міс." : " / month") : "";
    addMessage({
      photoUrl: d.media_urls?.[0] || null,
      html:
        `<b>Preview before publishing:</b>\n\n` +
        `<b>${d.title}</b> (${tr.deals[d.deal_type]} • ${tr.ptypes[d.property_type]})\n` +
        `${d.city_name}, ${d.area_name}${addrLine}\n` +
        `${d.area_sqm} m²${floorLine}${flagsLine}\n` +
        `<b>$${Number(d.price_usd).toLocaleString("en-US")}${suffix}</b> | ${Number(d.price_uah).toLocaleString("en-US")} ₴${suffix}` +
        (contactLine ? `\n${contactLine}` : "") +
        `\n\n${d.description}`,
      buttons: [
        [{ text: tr.admPublishNow, onClick: publishDraft }],
        [{ text: tr.btnCancel, onClick: showAdminMenu }],
      ],
    });
  }

  async function publishDraft() {
    const tr = t();
    const resp = await fetch("/api/preview/property", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state.draft),
    });
    if (!resp.ok) {
      addMessage({ html: "⚠️ Could not publish listing. Please check inputs." });
      return;
    }
    const created = await resp.json();
    reloadWebPreview();
    renderChannelPost(created);
    addMessage({ html: tr.admPublished(created.id) });
    showAdminMenu();
  }

  async function renderChannelPost(prop) {
    if (!channelFeed || !prop) return;
    let memberCount = state.bio.channel_members_count || "0";
    try {
      const sr = await fetch("/api/stats");
      if (sr.ok) {
        const st = await sr.json();
        memberCount = st.channel_members_count ?? memberCount;
      }
    } catch {}
    const imgHtml = prop.media_urls?.[0]
      ? `<img src="${prop.media_urls[0]}" style="width:100%;max-height:220px;object-fit:cover;border-radius:8px;margin-bottom:10px;" />`
      : "";
    channelFeed.innerHTML = `
      <div style="background:#141a22;border:1px solid rgba(255,255,255,0.07);border-radius:10px;padding:14px 16px;max-width:480px;">
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:0.78rem;color:#8bbce8;font-weight:600;margin-bottom:8px;">
          <span>PrimeRealtors VIP (@PrimeRealtorsVIP)</span>
          <span style="color:#8a99a8;font-weight:500;">${memberCount} ${state.lang === "uk" ? "підписників" : "subscribers"}</span>
        </div>
        ${imgHtml}
        <div style="font-size:0.86rem;line-height:1.45;color:#eef3f8;">${formatBotHtml(formatPropCard(prop))}</div>
        <div class="ch-reactions" style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;">
          <button type="button" class="ch-react-btn" data-count="12" style="background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.12);color:#fff;padding:4px 10px;border-radius:14px;font-size:0.78rem;cursor:pointer;">❤️ <span>12</span></button>
          <button type="button" class="ch-react-btn" data-count="7" style="background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.12);color:#fff;padding:4px 10px;border-radius:14px;font-size:0.78rem;cursor:pointer;">🔥 <span>7</span></button>
          <button type="button" class="ch-react-btn" data-count="5" style="background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.12);color:#fff;padding:4px 10px;border-radius:14px;font-size:0.78rem;cursor:pointer;">💎 <span>5</span></button>
          <button type="button" class="ch-react-btn" data-count="3" style="background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.12);color:#fff;padding:4px 10px;border-radius:14px;font-size:0.78rem;cursor:pointer;">👏 <span>3</span></button>
        </div>
        <div style="margin-top:8px;display:flex;gap:6px;">
          <div style="flex:1;background:rgba(255,255,255,0.09);text-align:center;padding:8px;border-radius:8px;font-size:0.8rem;">
            View Details & Contact (ID #${prop.id})
          </div>
          <button type="button" id="chForwardBtn" style="background:rgba(255,255,255,0.09);border:0;color:#fff;padding:8px 12px;border-radius:8px;font-size:0.8rem;cursor:pointer;">
            Forward
          </button>
        </div>
      </div>`;
    document.getElementById("chForwardBtn")?.addEventListener("click", () => simulateForward(prop));
    channelFeed.querySelectorAll(".ch-react-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const active = btn.dataset.reacted === "1";
        const span = btn.querySelector("span");
        const curr = Number(span.textContent || 0);
        if (active) {
          btn.dataset.reacted = "0";
          btn.style.borderColor = "rgba(255,255,255,0.12)";
          btn.style.background = "rgba(255,255,255,0.08)";
          span.textContent = String(Math.max(0, curr - 1));
        } else {
          btn.dataset.reacted = "1";
          btn.style.borderColor = "#d4af72";
          btn.style.background = "rgba(212,175,114,0.22)";
          span.textContent = String(curr + 1);
        }
      });
    });
  }

  async function loadLatestChannelPreview() {
    const resp = await fetch("/api/properties");
    if (resp.ok) {
      const props = await resp.json();
      if (props.length) renderChannelPost(props[0]);
    }
  }

  async function adminListProperties() {
    const tr = t();
    const resp = await fetch("/api/properties?include_inactive=true");
    const props = await resp.json();
    const rows = props.map((p) => {
      const tag = p.status === "active" ? "Active" : "Closed";
      return [{
        text: `#${p.id} [${tag}] ${p.title.slice(0, 24)} (${p.views_count || 0} views • $${p.price_usd.toLocaleString("en-US")})`,
        onClick: () => adminManageProp(p),
      }];
    });
    rows.push([{ text: tr.btnBack, onClick: showAdminMenu }]);
    addMessage({ html: `<b>Listings (${props.length}):</b>`, buttons: rows });
  }

  function adminManageProp(p) {
    const tr = t();
    const closedStatus = p.deal_type === "sale" ? "sold" : "rented";
    const closedLabel = p.deal_type === "sale" ? "Mark as Sold (Hide from Active)" : "Mark as Rented";
    addMessage({
      photoUrl: p.media_urls?.[0] || null,
      html: formatPropCard(p),
      buttons: [
        p.status === "active"
          ? [{ text: closedLabel, onClick: () => adminSetStatus(p.id, closedStatus) }]
          : [{ text: "Restore to Active", onClick: () => adminSetStatus(p.id, "active") }],
        [{ text: "Delete Listing", onClick: () => adminDeleteProp(p.id) }],
        [{ text: tr.btnBack, onClick: adminListProperties }],
      ],
    });
  }

  async function adminSetStatus(propId, status) {
    await fetch(`/api/preview/property/${propId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    reloadWebPreview();
    addMessage({ html: "🏷 Listing status updated! The website on the right has been synced." });
    adminListProperties();
  }

  async function adminDeleteProp(propId) {
    await fetch(`/api/preview/property/${propId}`, { method: "DELETE" });
    reloadWebPreview();
    addMessage({ html: "🗑 Listing deleted." });
    adminListProperties();
  }

  async function adminBioMenu() {
    const tr = t();
    await refreshBio();
    addMessage({
      html: `${tr.bioTitle}\n\n${state.bio.telegram_html}\n\n${tr.bioPickField}`,
      buttons: [
        [{ text: "Brand Name", onClick: () => promptBioField("brand_name", "Type the new Brand Name below:") }],
        [{ text: "Bio Text", onClick: () => promptBioField("bio_text", "Type the new Bio text below:") }],
        [
          { text: "Telegram Handle", onClick: () => promptBioField("telegram_handle", "Type @username:") },
          { text: "Phone", onClick: () => promptBioField("phone", "Type phone number:") },
        ],
        [
          { text: "Contact Address", onClick: () => promptBioField("office_address", "Type office / contact address:") },
          { text: "Support Contact", onClick: () => promptBioField("support_contact", "Type support info / hours:") },
        ],
        [{ text: "Upload Portrait Photo (via attach)", onClick: () => {
          state.inputStep = "adm_bio_photo";
          addMessage({ html: "Click <b>📎</b> at the bottom to upload Angelina's portrait photo:" });
        }}],
        [{ text: tr.btnBack, onClick: showAdminMenu }],
      ],
    });
  }

  function promptBioField(field, promptText) {
    const tr = t();
    state.editingBioField = field;
    state.inputStep = "adm_bio_field";
    addMessage({ html: promptText, buttons: [[{ text: tr.btnCancel, onClick: adminBioMenu }]] });
    textInput.focus();
  }

  // ---------- INPUT HANDLER ----------

  inputForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const val = textInput.value.trim();
    if (!val) return;
    textInput.value = "";
    addMessage({ sender: "user", html: val });

    if (val === "/admin") return switchMode("admin");
    if (val === "/start") return switchMode("client");

    if (state.inputStep === "inquiry") {
      await fetch("/api/inquiries", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          property_id: state.inquiryPropId,
          full_name: "Preview Client",
          contact_info: val,
          note: "Inquiry from simulator",
        }),
      });
      state.inputStep = null;
      addMessage({ html: t().inquirySaved });
      showClientMenu();
      return;
    }

    if (state.inputStep === "adm_new_state") {
      const r = await fetch("/api/preview/location", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: "state", name: val }),
      });
      const data = await r.json();
      state.locations = data.tree;
      state.draft.state_id = data.id;
      state.draft.state_name = data.name;
      adminPickCity(state.locations.find((s) => s.id === data.id));
      return;
    }

    if (state.inputStep === "adm_new_city") {
      const r = await fetch("/api/preview/location", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: "city", parent_id: state.draft.state_id, name: val }),
      });
      const data = await r.json();
      state.locations = data.tree;
      state.draft.city_id = data.id;
      state.draft.city_name = data.name;
      const stObj = state.locations.find((s) => s.id === state.draft.state_id);
      adminPickArea(stObj.cities.find((c) => c.id === data.id));
      return;
    }

    if (state.inputStep === "adm_new_area") {
      const r = await fetch("/api/preview/location", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: "area", parent_id: state.draft.city_id, name: val }),
      });
      const data = await r.json();
      state.locations = data.tree;
      state.draft.area_id = data.id;
      state.draft.area_name = data.name;
      adminPromptAddress();
      return;
    }

    if (state.inputStep === "adm_address") {
      state.draft.address = val;
      adminPromptAreaSqm();
      return;
    }

    if (state.inputStep === "adm_area_sqm") {
      const num = parseFloat(val.replace(",", "."));
      if (!(num > 0)) return addMessage({ html: "Please enter a valid number, e.g. <code>165</code>." });
      state.draft.area_sqm = num;
      adminPromptFloor();
      return;
    }

    if (state.inputStep === "adm_floor") {
      state.draft.floor = val;
      adminPromptPowerBackup();
      return;
    }

    if (state.inputStep === "adm_usd") {
      const usd = parseInt(val.replace(/\D/g, ""), 10);
      if (!(usd > 0)) return addMessage({ html: "Please enter a valid USD amount." });
      state.draft.price_usd = usd;
      adminPromptUah(usd);
      return;
    }

    if (state.inputStep === "adm_uah") {
      const uah = parseInt(val.replace(/\D/g, ""), 10);
      if (!(uah > 0)) return addMessage({ html: "Please enter a valid UAH amount." });
      state.draft.price_uah = uah;
      adminPromptTitle();
      return;
    }

    if (state.inputStep === "adm_title") {
      state.draft.title = val;
      adminPromptDescription();
      return;
    }

    if (state.inputStep === "adm_desc") {
      state.draft.description = val;
      adminPromptContactTg();
      return;
    }

    if (state.inputStep === "adm_contact_tg") {
      state.draft.contact_telegram = val.startsWith("@") ? val : `@${val}`;
      adminPromptContactPhone();
      return;
    }

    if (state.inputStep === "adm_contact_phone") {
      state.draft.contact_phone = val;
      adminPromptPhotos();
      return;
    }

    if (state.inputStep === "adm_bio_field") {
      await fetch("/api/preview/bio", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ field: state.editingBioField, value: val }),
      });
      state.inputStep = null;
      reloadWebPreview();
      addMessage({ html: "✅ Bio updated! Check the live website on the right." });
      adminBioMenu();
      return;
    }

    addMessage({ html: "Use the menu buttons above or type /start or /admin." });
  });

  attachBtn.addEventListener("click", () => photoInput.click());

  photoInput.addEventListener("change", async () => {
    const file = photoInput.files?.[0];
    photoInput.value = "";
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    const resp = await fetch("/api/preview/upload", { method: "POST", body: fd });
    if (!resp.ok) return addMessage({ html: "⚠️ Please upload a JPG, PNG, or WEBP image." });
    const uploaded = await resp.json();

    if (state.inputStep === "adm_bio_photo") {
      await fetch("/api/preview/bio", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ field: "portrait_path", value: uploaded.file_path }),
      });
      state.inputStep = null;
      reloadWebPreview();
      addMessage({ photoUrl: uploaded.url, html: "✅ Portrait photo updated!" });
      adminBioMenu();
      return;
    }

    if (state.inputStep === "adm_photos") {
      state.draft.media_paths.push(uploaded.file_path);
      state.draft.media_urls.push(uploaded.url);
      addMessage({ sender: "user", photoUrl: uploaded.url, html: "Photo uploaded" });
      adminPromptPhotosReady();
      return;
    }

    addMessage({ photoUrl: uploaded.url, html: "Photo uploaded. Start «➕ Add New Listing» or «🖼 Portrait Photo» in Admin to attach it." });
  });

  function switchMode(mode) {
    state.mode = mode;
    modeClientBtn.classList.toggle("active", mode === "client");
    modeAdminBtn.classList.toggle("active", mode === "admin");
    phoneClientTab.classList.toggle("active", mode === "client");
    phoneAdminTab.classList.toggle("active", mode === "admin");
    messagesEl.innerHTML = "";
    if (mode === "admin") {
      showAdminMenu();
    } else {
      showClientMenu();
    }
  }

  langToggleBtn.addEventListener("click", () => {
    state.lang = state.lang === "en" ? "uk" : "en";
    applyStudioChrome();
    loadLatestChannelPreview();
    switchMode(state.mode);
  });

  modeClientBtn.addEventListener("click", () => switchMode("client"));
  modeAdminBtn.addEventListener("click", () => switchMode("admin"));
  phoneClientTab.addEventListener("click", () => switchMode("client"));
  phoneAdminTab.addEventListener("click", () => switchMode("admin"));

  applyStudioChrome();
  loadLatestChannelPreview();
  switchMode("client");
})();
