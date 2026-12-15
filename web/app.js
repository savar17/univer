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

function countUniversityCoverage(universityId) {
  const officialCount = state.bundle.instructions.filter(
    (inst) => !inst.is_general && inst.university_id === universityId
  ).length;
  const sourceCount = state.bundle.sources.filter(
    (src) => src.university_id === universityId
  ).length;
  return { officialCount, sourceCount };
}

function renderTopMeta() {
  const metrics = state.bundle.validation_metrics || {};
  const uniCount = metrics.universities_count || state.bundle.universities.length;
  const srcCount = metrics.sources_count || state.bundle.sources.length;
  const checkedAt = state.bundle.monitor_checked_at
    ? state.bundle.monitor_checked_at.slice(0, 10)
    : (state.bundle.generated_at || "").slice(0, 10);

  const utilEl = document.getElementById("utility-meta");
  if (utilEl) {
    utilEl.innerHTML = `
      <span>${escapeHtml(srcCount)} ta rasmiy manba</span>
      <span class="utility-highlight">Oxirgi tekshiruv: ${escapeHtml(checkedAt)}</span>
    `;
  }

  const kpiUnis = document.getElementById("kpi-unis");
  const kpiSources = document.getElementById("kpi-sources");
  if (kpiUnis) kpiUnis.textContent = `${uniCount} ta OTM`;
  if (kpiSources) kpiSources.textContent = `${srcCount} ta rasmiy sahifa`;

  // o'ng paneldagi monitoring vidjeti
  const monBody = document.getElementById("monitor-widget-body");
  if (monBody) {
    const summary = state.bundle.monitor_summary || {};
    const changed = summary.changed_flagged != null ? summary.changed_flagged : 0;
    const failed = summary.failed != null ? summary.failed : 0;
    monBody.innerHTML = `
      <div class="monitor-row"><span>Jadval:</span><strong>Har kecha 03:00</strong></div>
      <div class="monitor-row"><span>Oxirgi sana:</span><strong>${escapeHtml(checkedAt)}</strong></div>
      <div class="monitor-row"><span>Kuzatilayotgan sahifalar:</span><strong>${escapeHtml(srcCount)} ta</strong></div>
      <div class="monitor-row"><span>Tekshiruv kutayotgan:</span><strong>${escapeHtml(changed)} ta</strong></div>
      <div class="monitor-row"><span>So'nggi xato javoblar:</span><strong>${escapeHtml(failed)} ta</strong></div>
    `;
  }
}

function renderUniversities() {
  const tabsEl = document.getElementById("university-tabs");
  const infoEl = document.getElementById("university-info");
  const totalSits = state.bundle.situations.length;

  tabsEl.innerHTML = state.bundle.universities
    .map((uni) => {
      const isActive = uni.university_id === state.selectedUniversityId;
      const cov = countUniversityCoverage(uni.university_id);
      const roleTag = uni.is_default ? "Asosiy OTM" : "Farg'ona OTM";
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
            <span class="priority-tag">${escapeHtml(roleTag)}</span>
          </span>
          <span class="uni-name">${escapeHtml(uni.name_uz)}</span>
          <span class="uni-coverage">${escapeHtml(cov.officialCount)}/${escapeHtml(totalSits)} rasmiy yo'riqnoma • ${escapeHtml(cov.sourceCount)} manba</span>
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
  if (activeUni && infoEl) {
    infoEl.innerHTML = `
      <div class="widget-title">Tezkor rasmiy aloqa (${escapeHtml(activeUni.short_code)})</div>
      <div class="contact-list">
        <div><strong>Manzil:</strong> ${escapeHtml(activeUni.address_uz)}</div>
        <div><strong>Telefon:</strong> ${escapeHtml((activeUni.phones || []).join(", "))}</div>
        <div><strong>E-pochta:</strong> ${escapeHtml(activeUni.email)}</div>
      </div>
      <a class="contact-cta" href="${escapeHtml(activeUni.website)}" target="_blank" rel="noopener noreferrer">
        Rasmiy saytga o'tish →
      </a>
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
    listEl.innerHTML = `<p class="muted" style="padding:14px;">So'rov bo'yicha vaziyat topilmadi.</p>`;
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
      const numLabel = String(sit.order).padStart(2, "0");
      return `
        <button
          type="button"
          class="situation-btn ${isActive ? "active" : ""}"
          role="option"
          aria-selected="${isActive}"
          data-situation-id="${escapeHtml(sit.situation_id)}"
        >
          <span class="sit-row">
            <span class="sit-title"><span class="sit-num">${escapeHtml(numLabel)}</span>${escapeHtml(sit.title_uz)}</span>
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
    return `<span class="badge badge-warning">Manba o'zgardi: tekshiruv kutilmoqda</span>`;
  }
  if (reviewStatus === "source_unavailable") {
    return `<span class="badge badge-warning">Manba vaqtincha mavjud emas (oxirgi tasdiqlangan)</span>`;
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
    .map((step, idx) => {
      const stepNum = String(idx + 1).padStart(2, "0");
      return `
        <li class="step-item">
          <span class="step-num">${escapeHtml(stepNum)}</span>
          <span class="step-text">${escapeHtml(step)}</span>
        </li>
      `;
    })
    .join("");

  let sourcesHtml = "";
  if (!isGeneral && Array.isArray(inst.source_ids) && inst.source_ids.length > 0) {
    const resolved = inst.source_ids.map((sid) => sourceMap[sid]).filter(Boolean);
    const primaryUrl = resolved.length > 0 ? resolved[0].source_url : "";
    const items = resolved
      .map(
        (src) =>
          `<li><a href="${escapeHtml(src.source_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(src.title)}</a> <span class="muted">(${escapeHtml(src.date_captured)})</span></li>`
      )
      .join("");
    const ctaBtn = primaryUrl
      ? `<a class="source-cta-btn" href="${escapeHtml(primaryUrl)}" target="_blank" rel="noopener noreferrer">Rasmiy sahifani ochish →</a>`
      : "";
    sourcesHtml = `
      <div class="sources-box">
        <div class="sources-box-head">
          <strong>Rasmiy manbalar:</strong>
          ${ctaBtn}
        </div>
        <ul>${items}</ul>
      </div>
    `;
  }

  const disclaimerHtml = isGeneral && inst.general_disclaimer_uz
    ? `<div class="disclaimer-box"><strong>Diqqat:</strong> ${escapeHtml(inst.general_disclaimer_uz)}</div>`
    : "";

  return `
    <article class="panel guidance-card ${cardClass}">
      <div class="card-badges">
        ${typeBadge}
        ${renderStatusBadge(inst.review_status)}
      </div>
      ${statusBanner}
      <h3>${escapeHtml(inst.title_uz)}</h3>
      <p class="muted">${escapeHtml(inst.summary_uz)}</p>
      <ol class="steps-blocks">${stepsHtml}</ol>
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
      <div class="fallback-notice">
        <strong>${escapeHtml(activeUni ? activeUni.name_uz : "")}</strong> uchun ushbu vaziyat bo'yicha alohida ochiq rasmiy yo'riqnoma sahifasi aniqlanmadi.
        Quyida aniq belgilangan <strong>Umumiy tavsiya</strong> keltirilgan.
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
  renderTopMeta();
  renderUniversities();
  renderSituations();
  renderGuidance();
  renderUniversitySources();
}

function jumpToSituation(situationId) {
  state.searchQuery = "";
  const searchInput = document.getElementById("situation-search");
  if (searchInput) searchInput.value = "";
  state.selectedSituationId = situationId;
  renderSituations();
  renderGuidance();
  const workspace = document.getElementById("portal-workspace");
  if (workspace) workspace.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function init() {
  const searchInput = document.getElementById("situation-search");
  const searchForm = document.getElementById("hero-search-form");

  if (searchInput) {
    searchInput.addEventListener("input", (event) => {
      state.searchQuery = event.target.value;
      renderSituations();
      renderGuidance();
    });
  }

  if (searchForm) {
    searchForm.addEventListener("submit", (event) => {
      event.preventDefault();
      state.searchQuery = searchInput ? searchInput.value : "";
      renderSituations();
      renderGuidance();
      const workspace = document.getElementById("portal-workspace");
      if (workspace) workspace.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  document.querySelectorAll("[data-quick-sit]").forEach((btn) => {
    btn.addEventListener("click", () => jumpToSituation(btn.dataset.quickSit));
  });

  const headerCta = document.getElementById("header-cta");
  if (headerCta) {
    headerCta.addEventListener("click", (event) => {
      event.preventDefault();
      jumpToSituation("admission");
    });
  }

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
      <div class="panel empty-state">
        <h3>Ma'lumotlarni yuklashda xatolik yuz berdi</h3>
        <p class="muted">Statik ma'lumotlar fayli (<code>data/published_guide.json</code>) topilmadi: ${escapeHtml(err.message)}</p>
      </div>
    `;
  }
}

document.addEventListener("DOMContentLoaded", init);
