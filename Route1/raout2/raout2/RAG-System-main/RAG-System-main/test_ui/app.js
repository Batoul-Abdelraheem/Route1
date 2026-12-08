(() => {
  "use strict";

  const STORAGE_KEY = "svu-rag-color-scheme";
  const URL_STORAGE_KEY = "svu-rag-api-url";

  const metaColorScheme = document.querySelector('meta[name="color-scheme"]');
  const themeToggleBtn = document.getElementById("theme-toggle");
  const themeLabel = document.getElementById("theme-label");

  const apiBaseUrlInput = document.getElementById("api-base-url");
  const checkHealthBtn = document.getElementById("check-health-btn");
  const healthBadge = document.getElementById("health-badge");
  const healthText = document.getElementById("health-text");
  const healthMeta = document.getElementById("health-meta");

  const ragForm = document.getElementById("rag-form");
  const questionInput = document.getElementById("question-input");
  const questionError = document.getElementById("question-error");
  const universityTypeSelect = document.getElementById("university-type");
  const studentTypeSelect = document.getElementById("student-type");
  const topKInput = document.getElementById("top-k");
  const minSimInput = document.getElementById("min-similarity");
  const geminiKeyInput = document.getElementById("gemini-key");
  const serverApiKeyInput = document.getElementById("server-api-key");
  const toggleKeyBtn = document.getElementById("toggle-key-visibility");
  const apiKeyGroup = document.getElementById("api-key-group");
  const submitBtn = document.getElementById("submit-btn");
  const submitBtnText = document.getElementById("submit-btn-text");
  const clearBtn = document.getElementById("clear-btn");

  const responseMetrics = document.getElementById("response-metrics");
  const formattedOutput = document.getElementById("formatted-output");
  const rawJsonOutput = document.getElementById("raw-json-output");
  const curlOutput = document.getElementById("curl-output");
  const copyJsonBtn = document.getElementById("copy-json-btn");
  const copyCurlBtn = document.getElementById("copy-curl-btn");
  const refreshStatsBtn = document.getElementById("refresh-stats-btn");
  const statsOutput = document.getElementById("stats-output");

  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
  const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

  let lastJsonText = "";
  let lastCurlText = "";
  let questionTouched = false;
  let healthRetryTimer = null;

  // --- Theme management ---
  const darkMedia = window.matchMedia("(prefers-color-scheme: dark)");

  function getStoredTheme() {
    try {
      const val = localStorage.getItem(STORAGE_KEY);
      return val === "light" || val === "dark" ? val : null;
    } catch {
      return null;
    }
  }

  function applyTheme(storedTheme) {
    const content = storedTheme ?? "light dark";
    metaColorScheme.content = content;
    if (storedTheme) {
      document.documentElement.dataset.theme = storedTheme;
    } else {
      delete document.documentElement.dataset.theme;
    }

    const effective = storedTheme ?? (darkMedia.matches ? "dark" : "light");
    const isOverride = storedTheme !== null;
    themeToggleBtn.setAttribute("aria-pressed", String(isOverride));
    themeLabel.textContent = isOverride
      ? effective === "dark"
        ? "داكن"
        : "فاتح"
      : `تلقائي (${effective === "dark" ? "داكن" : "فاتح"})`;
  }

  themeToggleBtn.addEventListener("click", () => {
    const systemTheme = darkMedia.matches ? "dark" : "light";
    const currentRendered = getStoredTheme() ?? systemTheme;
    const target = currentRendered === "dark" ? "light" : "dark";

    try {
      if (target === systemTheme) {
        localStorage.removeItem(STORAGE_KEY);
        applyTheme(null);
      } else {
        localStorage.setItem(STORAGE_KEY, target);
        applyTheme(target);
      }
    } catch {
      applyTheme(target === systemTheme ? null : target);
    }
  });

  darkMedia.addEventListener("change", () => {
    applyTheme(getStoredTheme());
  });

  window.addEventListener("storage", (event) => {
    if (event.key === STORAGE_KEY) {
      applyTheme(getStoredTheme());
    }
  });

  applyTheme(getStoredTheme());

  // --- Tabs management ---
  function activateTab(selectedTab, shouldFocus = false) {
    tabs.forEach((tab, idx) => {
      const isSelected = tab === selectedTab;
      tab.setAttribute("aria-selected", String(isSelected));
      tab.tabIndex = isSelected ? 0 : -1;
      const panel = panels[idx];
      if (panel) {
        panel.hidden = !isSelected;
        if (isSelected) {
          panel.tabIndex = 0;
        } else {
          panel.removeAttribute("tabindex");
        }
      }
    });

    if (shouldFocus) {
      selectedTab.focus();
    }

    if (selectedTab.id === "tab-stats") {
      loadStats();
    }
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activateTab(tab, false));
    tab.addEventListener("keydown", (event) => {
      const isRtl = getComputedStyle(tab.parentElement).direction === "rtl";
      const nextKey = isRtl ? "ArrowLeft" : "ArrowRight";
      const prevKey = isRtl ? "ArrowRight" : "ArrowLeft";

      let targetIndex = null;
      if (event.key === nextKey) {
        targetIndex = (index + 1) % tabs.length;
      } else if (event.key === prevKey) {
        targetIndex = (index - 1 + tabs.length) % tabs.length;
      } else if (event.key === "Home") {
        targetIndex = 0;
      } else if (event.key === "End") {
        targetIndex = tabs.length - 1;
      }

      if (targetIndex !== null) {
        event.preventDefault();
        activateTab(tabs[targetIndex], true);
      }
    });
  });

  // --- Helpers ---
  function getBaseUrl() {
    const raw = apiBaseUrlInput.value.trim().replace(/\/+$/, "");
    return raw || "http://127.0.0.1:8001";
  }

  try {
    const savedUrl = localStorage.getItem(URL_STORAGE_KEY);
    if (savedUrl) {
      apiBaseUrlInput.value = savedUrl;
    }
  } catch {}

  apiBaseUrlInput.addEventListener("change", () => {
    try {
      localStorage.setItem(URL_STORAGE_KEY, getBaseUrl());
    } catch {}
    checkHealth();
  });

  function getSelectedMode() {
    const checked = ragForm.querySelector('input[name="endpoint_mode"]:checked');
    return checked ? checked.value : "ask";
  }

  function syncModeVisibility() {
    const isAsk = getSelectedMode() === "ask";
    apiKeyGroup.hidden = !isAsk;
  }

  ragForm.querySelectorAll('input[name="endpoint_mode"]').forEach((radio) => {
    radio.addEventListener("change", syncModeVisibility);
  });
  syncModeVisibility();

  // --- Password visibility toggle ---
  toggleKeyBtn.addEventListener("click", () => {
    const isHidden = geminiKeyInput.type === "password";
    geminiKeyInput.type = isHidden ? "text" : "password";
    toggleKeyBtn.setAttribute("aria-pressed", String(isHidden));
    toggleKeyBtn.textContent = isHidden ? "إخفاء" : "إظهار";
    toggleKeyBtn.setAttribute("aria-label", isHidden ? "إخفاء المفتاح" : "إظهار المفتاح");
  });

  // --- Health check ---
  function setHealthState(state, message, meta = "") {
    healthBadge.className = `badge badge-${state}`;
    healthText.textContent = message;
    healthMeta.textContent = meta;
  }

  async function checkHealth(retriesLeft = 0) {
    if (healthRetryTimer) {
      clearTimeout(healthRetryTimer);
      healthRetryTimer = null;
    }

    setHealthState("pending", "جاري الاتصال بالسيرفر...");
    const baseUrl = getBaseUrl();

    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 3000);
      const res = await fetch(`${baseUrl}/health`, { signal: controller.signal });
      clearTimeout(timeoutId);

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data = await res.json();
      const keyStatus = data.gemini_api_key_configured ? "مفتاح Gemini مُعد" : "بدون مفتاح Gemini في .env";
      setHealthState(
        "ok",
        "السيرفر متصل وجاهز",
        `Chunks: ${data.indexed_chunks ?? "-"} • Model: ${data.gemini_model ?? "-"} • ${keyStatus}`
      );
    } catch (err) {
      if (retriesLeft > 0) {
        setHealthState("pending", "في انتظار تشغيل السيرفر...", `محاولة إعادة الاتصال (${retriesLeft})`);
        healthRetryTimer = setTimeout(() => checkHealth(retriesLeft - 1), 1500);
        return;
      }
      setHealthState(
        "err",
        "تعذر الاتصال بالسيرفر",
        `تأكد أن السيرفر يعمل على ${baseUrl}`
      );
    }
  }

  checkHealthBtn.addEventListener("click", () => checkHealth(0));

  // --- Form validation ---
  function validateQuestion() {
    const value = questionInput.value.trim();
    if (!value) {
      questionInput.setAttribute("aria-invalid", "true");
      questionError.textContent = "من فضلك اكتب سؤالاً أولاً قبل الإرسال.";
      questionError.hidden = false;
      return false;
    }
    questionInput.removeAttribute("aria-invalid");
    questionError.textContent = "";
    questionError.hidden = true;
    return true;
  }

  questionInput.addEventListener("input", () => {
    if (questionInput.getAttribute("aria-invalid") === "true" && questionInput.value.trim()) {
      validateQuestion();
    }
  });

  questionInput.addEventListener("blur", () => {
    if (questionTouched || questionInput.value.length > 0) {
      validateQuestion();
    }
  });

  questionInput.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      ragForm.requestSubmit();
    }
  });

  document.querySelectorAll("[data-sample]").forEach((btn) => {
    btn.addEventListener("click", () => {
      questionInput.value = btn.getAttribute("data-sample") || "";
      questionTouched = true;
      validateQuestion();
      questionInput.focus();
    });
  });

  clearBtn.addEventListener("click", () => {
    ragForm.reset();
    syncModeVisibility();
    questionTouched = false;
    questionInput.removeAttribute("aria-invalid");
    questionError.hidden = true;
    questionInput.focus();
  });

  // --- Build request payload & curl command ---
  function buildRequestInfo() {
    const mode = getSelectedMode();
    const endpoint = mode === "retrieve" ? "/retrieve" : "/ask";
    const payload = {
      question: questionInput.value.trim(),
    };

    if (universityTypeSelect.value) {
      payload.university_type = universityTypeSelect.value;
    }
    if (studentTypeSelect.value) {
      payload.student_type = studentTypeSelect.value;
    }
    if (topKInput.value !== "") {
      const k = Number.parseInt(topKInput.value, 10);
      if (!Number.isNaN(k)) payload.top_k = k;
    }
    if (minSimInput.value !== "") {
      const sim = Number.parseFloat(minSimInput.value);
      if (!Number.isNaN(sim)) payload.min_similarity = sim;
    }

    const customKey = mode === "ask" ? geminiKeyInput.value.trim() : "";
    const serverApiKey = serverApiKeyInput.value.trim();
    const url = `${getBaseUrl()}${endpoint}`;

    const jsonBody = JSON.stringify(payload);
    const escapedBody = jsonBody.replace(/'/g, "'\\''");
    const lines = [
      `curl -X POST "${url}" \\`,
      `  -H "Content-Type: application/json" \\`,
    ];
    if (customKey) {
      lines.push(`  -H "X-Gemini-API-Key: ${customKey}" \\`);
    }
    if (serverApiKey) {
      lines.push(`  -H "X-API-Key: ${serverApiKey}" \\`);
    }
    lines.push(`  -d '${escapedBody}'`);

    return {
      mode,
      url,
      payload,
      customKey,
      serverApiKey,
      curlCommand: lines.join("\n"),
    };
  }

  // --- Render response ---
  function createPill(text, tone = "") {
    const span = document.createElement("span");
    span.className = `metric-pill${tone ? ` ${tone}` : ""}`;
    span.textContent = text;
    return span;
  }

  function renderMetrics(status, latencyMs, data, mode) {
    responseMetrics.replaceChildren();
    const okTone = status >= 200 && status < 300 ? "ok" : "err";
    responseMetrics.appendChild(createPill(`HTTP ${status}`, okTone));
    responseMetrics.appendChild(createPill(`${latencyMs} ms`));

    if (data && typeof data === "object") {
      if (data.language) {
        responseMetrics.appendChild(createPill(`Lang: ${data.language}`));
      }
      if (mode === "ask" && typeof data.grounded === "boolean") {
        responseMetrics.appendChild(
          createPill(data.grounded ? "Grounded: true" : "Grounded: false", data.grounded ? "ok" : "warn")
        );
      }
      if (typeof data.out_of_scope === "boolean") {
        responseMetrics.appendChild(
          createPill(data.out_of_scope ? "Out of scope" : "In scope", data.out_of_scope ? "warn" : "ok")
        );
      }
      const count = Array.isArray(data.sources)
        ? data.sources.length
        : Array.isArray(data.chunks)
          ? data.chunks.length
          : null;
      if (count !== null) {
        responseMetrics.appendChild(createPill(`Chunks: ${count}`));
      }
    }
  }

  function renderFormattedSuccess(data, mode) {
    formattedOutput.replaceChildren();

    if (mode === "ask") {
      const answerBox = document.createElement("div");
      answerBox.className = `answer-box${data.grounded === false ? " not-grounded" : ""}`;

      const title = document.createElement("p");
      title.className = "answer-title";
      title.textContent = `الإجابة (${data.reason || "ok"})`;
      answerBox.appendChild(title);

      const answerP = document.createElement("p");
      answerP.className = "answer-text";
      answerP.dir = "auto";
      answerP.textContent = data.answer ?? "";
      answerBox.appendChild(answerP);
      formattedOutput.appendChild(answerBox);

      if (Array.isArray(data.pipeline_stages) && data.pipeline_stages.length > 0) {
        const stagesWrap = document.createElement("div");
        const stagesTitle = document.createElement("p");
        stagesTitle.className = "answer-title";
        stagesTitle.textContent = "مراحل البايبلاين المنفذة:";
        stagesWrap.appendChild(stagesTitle);

        const list = document.createElement("div");
        list.className = "stages-list";
        data.pipeline_stages.forEach((stage) => {
          const tag = document.createElement("span");
          tag.className = "stage-tag";
          tag.dir = "ltr";
          tag.textContent = stage;
          list.appendChild(tag);
        });
        stagesWrap.appendChild(list);
        formattedOutput.appendChild(stagesWrap);
      }
    }

    const items = mode === "ask" ? data.sources : data.chunks;
    const sourcesSection = document.createElement("div");
    const sourcesTitle = document.createElement("p");
    sourcesTitle.className = "answer-title";
    sourcesTitle.textContent =
      mode === "ask"
        ? `المصادر المسترجعة (${Array.isArray(items) ? items.length : 0}):`
        : `الـ Chunks المسترجعة (${data.count ?? (Array.isArray(items) ? items.length : 0)}):`;
    sourcesSection.appendChild(sourcesTitle);

    if (!Array.isArray(items) || items.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "لا توجد مقاطع مطابقة فوق حد التشابه المحدد.";
      sourcesSection.appendChild(empty);
      formattedOutput.appendChild(sourcesSection);
      return;
    }

    const list = document.createElement("div");
    list.className = "sources-list";

    items.forEach((item, index) => {
      const meta = item.metadata && typeof item.metadata === "object" ? item.metadata : item;
      const card = document.createElement("article");
      card.className = "source-card";

      const head = document.createElement("div");
      head.className = "source-head";

      const tags = document.createElement("div");
      tags.className = "source-tags";

      const idxTag = document.createElement("span");
      idxTag.className = "tag";
      idxTag.textContent = `#${index + 1}`;
      tags.appendChild(idxTag);

      [meta.college, meta.university_type, meta.student_type, meta.source_file].forEach((val) => {
        if (val) {
          const t = document.createElement("span");
          t.className = "tag";
          t.textContent = String(val);
          tags.appendChild(t);
        }
      });

      const simBadge = document.createElement("span");
      simBadge.className = "similarity-badge";
      simBadge.dir = "ltr";
      const simVal = typeof item.similarity === "number" ? item.similarity.toFixed(4) : item.similarity;
      simBadge.textContent = `Similarity: ${simVal}`;

      head.appendChild(tags);
      head.appendChild(simBadge);
      card.appendChild(head);

      const body = document.createElement("p");
      body.className = "source-text";
      body.dir = "auto";
      body.textContent = item.text ?? "";
      card.appendChild(body);

      list.appendChild(card);
    });

    sourcesSection.appendChild(list);
    formattedOutput.appendChild(sourcesSection);
  }

  function renderFormattedError(message, detail = "") {
    formattedOutput.replaceChildren();
    const box = document.createElement("div");
    box.className = "answer-box error-box";

    const title = document.createElement("p");
    title.className = "answer-title";
    title.textContent = "حدث خطأ أثناء تنفيذ الطلب";
    box.appendChild(title);

    const p = document.createElement("p");
    p.className = "answer-text";
    p.dir = "auto";
    p.textContent = detail ? `${message}\n${detail}` : message;
    box.appendChild(p);

    formattedOutput.appendChild(box);
  }

  // --- Submit handler ---
  ragForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    questionTouched = true;
    if (!validateQuestion()) {
      questionInput.focus();
      return;
    }

    const reqInfo = buildRequestInfo();
    lastCurlText = reqInfo.curlCommand;
    curlOutput.querySelector("code").textContent = lastCurlText;
    copyCurlBtn.disabled = false;

    submitBtn.disabled = true;
    submitBtnText.textContent = "جاري الإرسال...";
    responseMetrics.replaceChildren(createPill("جاري انتظار الرد..."));

    const headers = {
      "Content-Type": "application/json",
    };
    if (reqInfo.customKey) {
      headers["X-Gemini-API-Key"] = reqInfo.customKey;
    }
    if (reqInfo.serverApiKey) {
      headers["X-API-Key"] = reqInfo.serverApiKey;
    }

    const startedAt = performance.now();
    try {
      const response = await fetch(reqInfo.url, {
        method: "POST",
        headers,
        body: JSON.stringify(reqInfo.payload),
      });
      const latencyMs = Math.round(performance.now() - startedAt);
      const rawText = await response.text();

      let parsedData = null;
      try {
        parsedData = JSON.parse(rawText);
        lastJsonText = JSON.stringify(parsedData, null, 2);
      } catch {
        lastJsonText = rawText;
      }

      rawJsonOutput.querySelector("code").textContent = lastJsonText;
      copyJsonBtn.disabled = !lastJsonText;

      renderMetrics(response.status, latencyMs, parsedData, reqInfo.mode);

      if (!response.ok) {
        const detail = parsedData && parsedData.detail ? String(parsedData.detail) : rawText;
        renderFormattedError(`فشل الطلب بكود HTTP ${response.status}`, detail);
      } else if (parsedData) {
        renderFormattedSuccess(parsedData, reqInfo.mode);
      } else {
        renderFormattedError("الرد لم يكن بصيغة JSON صالحة", rawText);
      }
    } catch (err) {
      const latencyMs = Math.round(performance.now() - startedAt);
      responseMetrics.replaceChildren(createPill("Network Error", "err"), createPill(`${latencyMs} ms`));
      lastJsonText = JSON.stringify({ error: String(err) }, null, 2);
      rawJsonOutput.querySelector("code").textContent = lastJsonText;
      copyJsonBtn.disabled = false;
      renderFormattedError(
        "تعذر الوصول إلى السيرفر.",
        `تأكد أن السيرفر يعمل على ${getBaseUrl()} وأن الاتصال مسموح.`
      );
    } finally {
      submitBtn.disabled = false;
      submitBtnText.textContent = "إرسال الطلب";
    }
  });

  // --- Copy buttons ---
  async function copyWithFeedback(button, text, originalLabel) {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "تم النسخ ✓";
      setTimeout(() => {
        button.textContent = originalLabel;
      }, 1600);
    } catch {
      button.textContent = "تعذر النسخ";
      setTimeout(() => {
        button.textContent = originalLabel;
      }, 1600);
    }
  }

  copyJsonBtn.addEventListener("click", () => copyWithFeedback(copyJsonBtn, lastJsonText, "نسخ JSON"));
  copyCurlBtn.addEventListener("click", () => copyWithFeedback(copyCurlBtn, lastCurlText, "نسخ الأمر"));

  // --- Stats loader ---
  async function loadStats() {
    statsOutput.replaceChildren();
    const loading = document.createElement("p");
    loading.className = "hint";
    loading.textContent = "جاري تحميل الإحصائيات...";
    statsOutput.appendChild(loading);

    try {
      const headers = {};
      if (serverApiKeyInput.value.trim()) {
        headers["X-API-Key"] = serverApiKeyInput.value.trim();
      }
      const res = await fetch(`${getBaseUrl()}/stats`, { headers });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      statsOutput.replaceChildren();
      const grid = document.createElement("div");
      grid.className = "stats-grid";

      const entries = [
        ["إجمالي الـ Chunks", data.total_chunks ?? "-"],
        ["اسم الـ Collection", data.collection_name ?? "-"],
        ["عدد الكليات", Array.isArray(data.colleges) ? data.colleges.length : data.colleges_count ?? "-"],
      ];

      entries.forEach(([label, val]) => {
        const tile = document.createElement("div");
        tile.className = "stat-tile";
        const v = document.createElement("div");
        v.className = "stat-value";
        v.textContent = String(val);
        const n = document.createElement("div");
        n.className = "stat-name";
        n.textContent = label;
        tile.appendChild(v);
        tile.appendChild(n);
        grid.appendChild(tile);
      });

      statsOutput.appendChild(grid);

      if (Array.isArray(data.colleges) && data.colleges.length > 0) {
        const title = document.createElement("p");
        title.className = "answer-title";
        title.textContent = "الكليات المفهرسة:";
        statsOutput.appendChild(title);

        const chips = document.createElement("div");
        chips.className = "colleges-list";
        data.colleges.forEach((college) => {
          const tag = document.createElement("span");
          tag.className = "tag";
          tag.textContent = String(college);
          chips.appendChild(tag);
        });
        statsOutput.appendChild(chips);
      }

      const rawPre = document.createElement("pre");
      rawPre.className = "code-block";
      rawPre.dir = "ltr";
      const code = document.createElement("code");
      code.textContent = JSON.stringify(data, null, 2);
      rawPre.appendChild(code);
      statsOutput.appendChild(rawPre);
    } catch (err) {
      statsOutput.replaceChildren();
      const box = document.createElement("div");
      box.className = "answer-box error-box";
      box.textContent = `تعذر جلب الإحصائيات: ${String(err)}`;
      statsOutput.appendChild(box);
    }
  }

  refreshStatsBtn.addEventListener("click", loadStats);

  // Initial health check with short retries in case start_server.bat opened UI just as uvicorn is finishing startup
  checkHealth(4);
})();
