(function () {
  const urlLang = new URLSearchParams(window.location.search).get("lang");
  let activeLang = urlLang || localStorage.getItem("prime_lang") || "uk";
  let activeCurrency = localStorage.getItem("prime_currency") || "USD";
  let locationsTree = [];
  const state = {
    deal_type: "",
    property_type: "",
    state_id: "",
    city_id: "",
    area_id: "",
  };

  function applyLangUI() {
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.lang === activeLang);
    });
    document.querySelectorAll("[data-uk][data-en]").forEach((el) => {
      el.textContent = activeLang === "en" ? el.dataset.en : el.dataset.uk;
    });
    applyCurrencyUI();
  }

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeLang = btn.dataset.lang || "uk";
      localStorage.setItem("prime_lang", activeLang);
      applyLangUI();
    });
  });

  function applyCurrencyUI() {
    document.querySelectorAll(".currency-btn[data-currency]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.currency === activeCurrency);
    });
    document.querySelectorAll("[data-price-usd]").forEach((card) => {
      const primary = card.querySelector(".price-primary");
      const secondary = card.querySelector(".price-secondary");
      if (!primary || !secondary) return;
      const usd = card.dataset.priceUsd;
      const uah = card.dataset.priceUah;
      const suffix = card.dataset.dealType === "rent" ? (activeLang === "en" ? " / month" : " / міс.") : "";
      if (activeCurrency === "UAH") {
        primary.textContent = uah + suffix;
        secondary.textContent = usd + suffix;
      } else {
        primary.textContent = usd + suffix;
        secondary.textContent = uah + suffix;
      }
    });
  }

  document.querySelectorAll(".currency-btn[data-currency]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeCurrency = btn.dataset.currency || "USD";
      localStorage.setItem("prime_currency", activeCurrency);
      applyCurrencyUI();
    });
  });

  // Detail gallery switcher
  const mainImg = document.getElementById("galleryMainImg");
  document.querySelectorAll(".gallery-thumb").forEach((thumb) => {
    thumb.addEventListener("click", () => {
      if (mainImg && thumb.dataset.src) {
        mainImg.src = thumb.dataset.src;
      }
      document.querySelectorAll(".gallery-thumb").forEach((t) => t.classList.remove("active"));
      thumb.classList.add("active");
    });
  });

  // Collection Filters
  const stateSelect = document.getElementById("filterState");
  const citySelect = document.getElementById("filterCity");
  const areaSelect = document.getElementById("filterArea");
  const grid = document.getElementById("propertyGrid");
  const countLabel = document.getElementById("resultsCount");

  function populateSelect(selectEl, items, placeholder) {
    if (!selectEl) return;
    selectEl.innerHTML = `<option value="">${placeholder}</option>`;
    items.forEach((item) => {
      const opt = document.createElement("option");
      opt.value = String(item.id);
      opt.textContent = item.name;
      selectEl.appendChild(opt);
    });
  }

  function renderProperties(items) {
    if (!grid) return;
    if (countLabel) {
      countLabel.textContent = `Знайдено об'єктів: ${items.length}`;
    }
    if (!items.length) {
      grid.innerHTML = `
        <div class="empty-state">
          За обраними параметрами наразі немає об'єктів. Спробуйте змінити фільтри або залиште персональний запит нижче.
        </div>`;
      return;
    }

    grid.innerHTML = items
      .map((p) => {
        const imgHtml = p.media_urls && p.media_urls.length
          ? `<img src="${p.media_urls[0]}" alt="${escapeHtml(p.title)}" loading="lazy" />`
          : `<div class="card-placeholder">PRIME</div>`;
        const specs = [`<span>${p.area_formatted} м²</span>`];
        if (p.rooms) specs.push(`<span>${escapeHtml(p.rooms)} кімн.</span>`);
        if (p.floor) specs.push(`<span>Поверх ${escapeHtml(p.floor)}</span>`);
        if (p.has_generator) specs.push("<span>⚡ Генератор ✅</span>");
        if (p.has_inverter) specs.push("<span>🔋 Інвертор ✅</span>");
        if (p.has_pool) specs.push("<span>🏊 Басейн ✅</span>");
        if (p.pet_friendly) specs.push("<span>🐾 Тварини ✅</span>");
        if (p.has_security) specs.push("<span>🛡 Охорона ✅</span>");
        specs.push(`<span>👁 ${Number(p.views_count || 0)}</span>`);
        const addrPart = p.address ? ` • ${escapeHtml(p.address)}` : "";
        return `
          <a class="property-card" href="/property/${p.id}"
             data-price-usd="${escapeHtml(p.price_usd_formatted)}"
             data-price-uah="${escapeHtml(p.price_uah_formatted)}"
             data-deal-type="${escapeHtml(p.deal_type)}">
            <div class="card-media">
              ${imgHtml}
              <span class="card-badge">#${p.id} • ${escapeHtml(p.deal_label)} • ${escapeHtml(p.property_type_label)}</span>
            </div>
            <div class="card-body">
              <div class="card-loc">${escapeHtml(p.city_name)} • ${escapeHtml(p.area_name)}${addrPart}</div>
              <h3 class="card-title">${escapeHtml(p.title)}</h3>
              <div class="card-specs">${specs.join("")}</div>
              <div class="card-footer">
                <div>
                  <div class="price-primary">${escapeHtml(p.price_usd_formatted)}</div>
                  <div class="price-secondary">${escapeHtml(p.price_uah_formatted)}</div>
                </div>
                <span class="btn-outline" style="padding:7px 12px;font-size:0.72rem;">Детальніше →</span>
              </div>
            </div>
          </a>`;
      })
      .join("");
    applyCurrencyUI();
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function fetchFilteredProperties() {
    if (!grid) return;
    const params = new URLSearchParams();
    if (state.deal_type) params.set("deal_type", state.deal_type);
    if (state.property_type) params.set("property_type", state.property_type);
    if (state.state_id) params.set("state_id", state.state_id);
    if (state.city_id) params.set("city_id", state.city_id);
    if (state.area_id) params.set("area_id", state.area_id);
    const resp = await fetch(`/api/properties?${params.toString()}`);
    if (resp.ok) {
      const data = await resp.json();
      renderProperties(data);
    }
  }

  if (grid) {
    fetch("/api/locations")
      .then((r) => r.json())
      .then((tree) => {
        locationsTree = tree || [];
      })
      .catch(() => {});

    document.querySelectorAll("[data-filter-group]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const group = btn.dataset.filterGroup;
        const val = btn.dataset.filterValue || "";
        state[group] = val;
        document
          .querySelectorAll(`[data-filter-group="${group}"]`)
          .forEach((b) => b.classList.toggle("active", b === btn));
        fetchFilteredProperties();
      });
    });

    if (stateSelect) {
      stateSelect.addEventListener("change", () => {
        state.state_id = stateSelect.value;
        state.city_id = "";
        state.area_id = "";
        const stObj = locationsTree.find((s) => String(s.id) === state.state_id);
        populateSelect(citySelect, stObj ? stObj.cities : [], "Усі міста");
        populateSelect(areaSelect, [], "Усі райони");
        fetchFilteredProperties();
      });
    }

    if (citySelect) {
      citySelect.addEventListener("change", () => {
        state.city_id = citySelect.value;
        state.area_id = "";
        const stObj = locationsTree.find((s) => String(s.id) === state.state_id);
        const cityObj = stObj ? stObj.cities.find((c) => String(c.id) === state.city_id) : null;
        populateSelect(areaSelect, cityObj ? cityObj.areas : [], "Усі райони");
        fetchFilteredProperties();
      });
    }

    if (areaSelect) {
      areaSelect.addEventListener("change", () => {
        state.area_id = areaSelect.value;
        fetchFilteredProperties();
      });
    }
  }

  // Inquiry Form
  const form = document.getElementById("inquiryForm");
  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const statusEl = document.getElementById("inquiryStatus");
      const payload = {
        property_id: form.dataset.propertyId ? Number(form.dataset.propertyId) : null,
        full_name: form.querySelector('[name="full_name"]').value.trim(),
        contact_info: form.querySelector('[name="contact_info"]').value.trim(),
        note: form.querySelector('[name="note"]')?.value.trim() || null,
      };
      if (statusEl) statusEl.textContent = "Надсилаємо запит…";
      try {
        const resp = await fetch("/api/inquiries", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!resp.ok) throw new Error("Request failed");
        form.reset();
        if (statusEl) {
          statusEl.textContent = "Дякуємо! Запит надіслано Ангеліні — вона зв'яжеться з вами найближчим часом.";
        }
      } catch {
        if (statusEl) {
          statusEl.textContent = "Не вдалося надіслати запит. Спробуйте написати напряму в Telegram.";
        }
      }
    });
  }

  applyLangUI();
  applyCurrencyUI();
})();
