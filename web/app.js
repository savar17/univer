"use strict";

const state = {
  bundle: null,
  selectedUniversityId: null,
  selectedSituationId: null,
  searchQuery: "",
};

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function getSourceMap() {
  const map = {};
  for (const src of state.bundle.sources) {
    map[src.source_id] = src;
  }
  return map;
}

function getInstructionsFor(universityId, situationId) {
  // avval tanlangan unining rasmiy yo'riqnomasi, keyin umumiy tavsiya
  const official = [];
  const general = [];
  for (const inst of state.bundle.instructions) {
    if (inst.situation_id !== situationId) continue;
    if (!inst.is_general && inst.university_id === universityId) {
      official.push(inst);
    } else if (inst.is_general && (inst.university_id === null || inst.university_id === universityId)) {
      general.push(inst);
    }
  }
  return { official, general };
}

function hasOfficialCoverage(universityId, situationId) {
  return state.bundle.instructions.some(
    (inst) => !inst.is_general && inst.university_id === universityId && inst.situation_id === situationId
  );
}

function renderHeaderMeta() {
  const el = document.getElementById("monitor-meta");
  const metrics = state.bundle.validation_metrics || {};
  const checkedAt = state.bundle.monitor_checked_at
    ? state.bundle.monitor_checked_at.slice(0, 10)
    : (state.bundle.generated_at || "").slice(0, 10);

  el.innerHTML = `
    <span class="meta-pill">OTMlar: ${escapeHtml(metrics.universities_count || state.bundle.universities.length)} • Rasmiy sahifalar: ${escapeHtml(metrics.sources_count || state.bundle.sources.length)}</span>
    <span class="meta-pill">Oxirgi tekshiruv: ${escapeHtml(checkedAt)}</span>
  `;
}

function renderUniversities() {
  const tabsEl = document.getElementById("university-tabs");
  const infoEl = document.getElementById("university-info");

  tabsEl.innerHTML = state.bundle.universities
    .map((uni) => {
      const isActive = uni.university_id === state.selectedUniversityId;
      const priorityBadge = uni.is_default
        ? `<span class="priority-tag">Asosiy (Farg'ona)</span>`
        : "";
      return `
        <button
          type="button"
          class="uni-tab ${isActive ? "active" : ""}"
          role="tab"
          aria-selected="${isActive}"
          data-university-id="${escapeHtml(uni.university_id)}"
        >
          <span class="uni-tab-top">
            <span class="uni-code">${escapeHtml(uni.short_code)}</span>
            ${priorityBadge}
          </span>
          <span class="uni-name">${escapeHtml(uni.name_uz)}</span>
        </button>
      `;
    })
    .join("");

  tabsEl.querySelectorAll(".uni-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedUniversityId = btn.dataset.universityId;
      renderAll();
    });
  });

  const activeUni = state.bundle.universities.find(
    (u) => u.university_id === state.selectedUniversityId
  );
  if (activeUni) {
    infoEl.innerHTML = `
      <div><strong>Manzil:</strong> ${escapeHtml(activeUni.address_uz)}</div>
      <div><strong>Telefon:</strong> ${escapeHtml((activeUni.phones || []).join(", "))}</div>
      <div><strong>E-pochta:</strong> ${escapeHtml(activeUni.email)}</div>
      <div><strong>Rasmiy sayt:</strong> <a href="${escapeHtml(activeUni.website)}" target="_blank" rel="noopener noreferrer">${escapeHtml(activeUni.website)}</a></div>
    `;
  }
}

function getFilteredSituations() {
  // qidiruv oddiy, katta-kichik harf farqi yo'q
  const query = state.searchQuery.trim().toLowerCase();
  if (!query) return state.bundle.situations;
  const tokens = query.split(/\s+/).filter(Boolean);
  return state.bundle.situations.filter((sit) => {
    const haystack = [
      sit.title_uz,
      sit.title_en,
      sit.summary_uz,
      ...(sit.keywords_uz || []),
    ]
      .join(" ")
      .toLowerCase();
    return tokens.every((tok) => haystack.includes(tok));
  });
}

function renderSituations() {
  const listEl = document.getElementById("situation-list");
  const filtered = getFilteredSituations();

  if (filtered.length === 0) {
    listEl.innerHTML = `<p class="muted">So'rov bo'yicha vaziyat topilmadi.</p>`;
    return;
  }

  if (!filtered.some((s) => s.situation_id === state.selectedSituationId)) {
    state.selectedSituationId = filtered[0].situation_id;
  }

  listEl.innerHTML = filtered
    .map((sit) => {
      const isActive = sit.situation_id === state.selectedSituationId;
      const official = hasOfficialCoverage(state.selectedUniversityId, sit.situation_id);
      const badgeClass = official ? "official" : "general";
      const badgeLabel = official ? "Rasmiy" : "Umumiy";
      return `
        <button
          type="button"
          class="situation-btn ${isActive ? "active" : ""}"
          role="option"
          aria-selected="${isActive}"
          data-situation-id="${escapeHtml(sit.situation_id)}"
        >
          <span class="sit-row">
            <span class="sit-title">${escapeHtml(sit.order)}. ${escapeHtml(sit.title_uz)}</span>
            <span class="mini-badge ${badgeClass}">${badgeLabel}</span>
          </span>
        </button>
      `;
    })
    .join("");

  listEl.querySelectorAll(".situation-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedSituationId = btn.dataset.situationId;
      renderSituations();
      renderGuidance();
    });
  });
}

function renderStatusBadge(reviewStatus) {
  if (reviewStatus === "review_required") {
    return `<span class="badge badge-warning">Manba o'zgardi: qayta tekshiruv kutilmoqda</span>`;
  }
  if (reviewStatus === "source_unavailable") {
    return `<span class="badge badge-warning">Manba vaqtincha mavjud emas (oxirgi tasdiqlangan ma'lumot)</span>`;
  }
  return `<span class="badge badge-verified">Tasdiqlangan</span>`;
}

function renderInstructionCard(inst, sourceMap) {
  const isGeneral = Boolean(inst.is_general);
  const cardClass = isGeneral ? "general-card" : "official-card";
  const typeBadge = isGeneral
    ? `<span class="badge badge-general">Umumiy tavsiya</span>`
    : `<span class="badge badge-official">Rasmiy OTM yo'riqnomasi</span>`;

  let statusBanner = "";
  if (inst.review_status === "review_required") {
    statusBanner = `
      <div class="status-banner">
        Avtomatik monitoring rasmiy sahifada o'zgarish aniqladi. Yangi matn mutaxassis tekshiruvidan o'tmaguncha oxirgi tasdiqlangan yo'riqnoma ko'rsatilmoqda.
      </div>
    `;
  } else if (inst.review_status === "source_unavailable") {
    statusBanner = `
      <div class="status-banner">
        Oxirgi tekshiruvda rasmiy manba vaqtincha javob bermadi. Tizim oxirgi tasdiqlangan ma'lumotni saqlab qoldi.
      </div>
    `;
  }

  const stepsHtml = (inst.steps_uz || [])
    .map((step) => `<li>${escapeHtml(step)}</li>`)
    .join("");

  let sourcesHtml = "";
  if (!isGeneral && Array.isArray(inst.source_ids) && inst.source_ids.length > 0) {
    const items = inst.source_ids
      .map((sid) => sourceMap[sid])
      .filter(Boolean)
      .map(
        (src) =>
          `<li><a href="${escapeHtml(src.source_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(src.title)}</a> <span class="muted">(${escapeHtml(src.date_captured)})</span></li>`
      )
      .join("");
    sourcesHtml = `
      <div class="sources-box">
        <strong>Rasmiy manbalar:</strong>
        <ul>${items}</ul>
      </div>
    `;
  }

  const disclaimerHtml = isGeneral && inst.general_disclaimer_uz
    ? `<div class="disclaimer-box"><strong>Diqqat:</strong> ${escapeHtml(inst.general_disclaimer_uz)}</div>`
    : "";

  return `
    <article class="card guidance-card ${cardClass}">
      <div class="card-badges">
        ${typeBadge}
        ${renderStatusBadge(inst.review_status)}
      </div>
      ${statusBanner}
      <h3>${escapeHtml(inst.title_uz)}</h3>
      <p class="muted">${escapeHtml(inst.summary_uz)}</p>
      <ol class="steps-list">${stepsHtml}</ol>
      ${disclaimerHtml}
      ${sourcesHtml}
      <div class="meta-footer">
        Oxirgi tekshirilgan sana: <strong>${escapeHtml(inst.last_verified_at)}</strong>
      </div>
    </article>
  `;
}

function renderGuidance() {
  const container = document.getElementById("guidance-content");
  const sourceMap = getSourceMap();
  const { official, general } = getInstructionsFor(
    state.selectedUniversityId,
    state.selectedSituationId
  );

  const cards = [];
  // agar rasmiy sahifa topilmasa umumiy tavsiya chiqadi
  if (official.length === 0) {
    const activeUni = state.bundle.universities.find(
      (u) => u.university_id === state.selectedUniversityId
    );
    cards.push(`
      <div class="card">
        <p class="muted">
          <strong>${escapeHtml(activeUni ? activeUni.name_uz : "")}</strong> uchun ushbu vaziyat bo'yicha alohida ochiq rasmiy yo'riqnoma sahifasi aniqlanmadi.
          Quyida aniq belgilangan <strong>Umumiy tavsiya</strong> keltirilgan.
        </p>
      </div>
    `);
  }

  for (const inst of official) {
    cards.push(renderInstructionCard(inst, sourceMap));
  }
  for (const inst of general) {
    cards.push(renderInstructionCard(inst, sourceMap));
  }

  container.innerHTML = cards.join("");
}

function renderUniversitySources() {
  const uniSources = state.bundle.sources.filter(
    (s) => s.university_id === state.selectedUniversityId
  );
  document.getElementById("uni-source-count").textContent = String(uniSources.length);
  const listEl = document.getElementById("uni-sources-list");
  listEl.innerHTML = uniSources
    .map(
      (src) => `
      <div class="source-row">
        <div><strong>${escapeHtml(src.title)}</strong></div>
        <div><a href="${escapeHtml(src.source_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(src.source_url)}</a></div>
        <div class="muted">Turi: ${escapeHtml(src.source_type)} • Qayd etilgan sana: ${escapeHtml(src.date_captured)}</div>
      </div>
    `
    )
    .join("");
}

function renderAll() {
  renderHeaderMeta();
  renderUniversities();
  renderSituations();
  renderGuidance();
  renderUniversitySources();
}

async function init() {
  const searchInput = document.getElementById("situation-search");
  searchInput.addEventListener("input", (event) => {
    state.searchQuery = event.target.value;
    renderSituations();
    renderGuidance();
  });

  try {
    const response = await fetch("data/published_guide.json", { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    state.bundle = await response.json();
    // default qilib RNU Farg'ona ochiladi
    const defaultUni =
      state.bundle.universities.find((u) => u.is_default) ||
      state.bundle.universities[0];
    state.selectedUniversityId = defaultUni.university_id;
    state.selectedSituationId = state.bundle.situations[0].situation_id;
    renderAll();
  } catch (err) {
    document.getElementById("guidance-content").innerHTML = `
      <div class="card">
        <h3>Ma'lumotlarni yuklashda xatolik yuz berdi</h3>
        <p class="muted">Statik ma'lumotlar fayli (<code>data/published_guide.json</code>) topilmadi: ${escapeHtml(err.message)}</p>
      </div>
    `;
  }
}

document.addEventListener("DOMContentLoaded", init);
