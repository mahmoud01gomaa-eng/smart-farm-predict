const translations = {
  ar: {
    direction: "rtl",
    title: "Smart Crop | اختيار المحصول",
    language: "English",
    switchLabel: "Switch to English",
    required: "من فضلك أكمل الحقول المطلوبة.",
    temperature: "تأكد أن أقل درجة حرارة ≤ المتوسط ≤ أعلى درجة حرارة.",
    loading: "جارٍ تحليل البيانات... قد يستغرق ذلك لحظات.",
    failed: "لم نتمكن من إكمال التوقع. تأكد أن خدمة Smart Crop تعمل ثم حاول مرة أخرى.",
    success: "اكتمل التوقع وحُفظت النتيجة.",
    request: "رقم الطلب",
    rank: "الاقتراح",
    chance: "احتمال النموذج",
    weatherNote: "تذكير: للتوقعات المستقبلية، استخدم توقعات الطقس أو المعدلات المناخية المتاحة وقت التخطيط، وليس طقسًا مستقبليًا مسجلًا لاحقًا.",
    errors: {
      422: "بعض القيم غير مقبولة. راجع حدود الحقول والوحدات ثم حاول مرة أخرى.",
      404: "تعذر الوصول إلى خدمة التوقع. أعد تشغيل التطبيق وحاول مرة أخرى.",
      500: "حدث خطأ أثناء حفظ النتيجة أو تشغيل الموديل. راجع إعداد قاعدة البيانات ثم حاول مرة أخرى."
    }
  },
  en: {
    direction: "ltr",
    title: "Smart Crop | Crop suggestions",
    language: "العربية",
    switchLabel: "التبديل إلى العربية",
    required: "Please complete all required fields.",
    temperature: "Check that minimum temperature ≤ average temperature ≤ maximum temperature.",
    loading: "Analyzing your details... this may take a moment.",
    failed: "We couldn't complete the prediction. Make sure the Smart Crop service is running, then try again.",
    success: "Prediction complete and saved.",
    request: "Request",
    rank: "Suggestion",
    chance: "Model likelihood",
    weatherNote: "Reminder: For future-year predictions, use weather forecasts or climate averages available when planning, not future observed weather.",
    errors: {
      422: "Some values are not accepted. Check the field limits and units, then try again.",
      404: "The prediction service could not be reached. Restart the app and try again.",
      500: "An error occurred while saving the result or running the model. Check the database setup and try again."
    }
  }
};

const form = document.querySelector("#crop-form");
const languageButton = document.querySelector("#language-toggle");
const languageLabel = document.querySelector("#language-label");
const submitButton = document.querySelector("#submit-button");
const statusMessage = document.querySelector("#form-status");
const resultsSection = document.querySelector("#results");
const resultsMeta = document.querySelector("#results-meta");
const resultsList = document.querySelector("#results-list");
const weatherNote = document.querySelector("#weather-note");

let currentLanguage = "ar";

function setLanguage(language) {
  currentLanguage = language;
  const copy = translations[language];
  document.documentElement.lang = language;
  document.documentElement.dir = copy.direction;
  document.title = copy.title;
  languageLabel.textContent = copy.language;
  languageButton.setAttribute("aria-label", copy.switchLabel);

  document.querySelectorAll("[data-ar][data-en]").forEach((element) => {
    element.textContent = element.dataset[language];
  });
}

function showStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("is-error", isError);
}

function makeResultCard(item, index) {
  const card = document.createElement("article");
  card.className = `result-card${index === 0 ? " is-top" : ""}`;

  const rank = document.createElement("div");
  rank.className = "result-rank";
  rank.textContent = `${translations[currentLanguage].rank} ${index + 1}`;

  const crop = document.createElement("h3");
  crop.className = "result-crop";
  crop.textContent = item.crop;

  const percent = document.createElement("div");
  percent.className = "result-percent";
  percent.textContent = `${item.probability_percent}% ${translations[currentLanguage].chance}`;

  const track = document.createElement("div");
  track.className = "result-track";
  track.setAttribute("role", "img");
  track.setAttribute("aria-label", `${item.crop}: ${item.probability_percent}%`);

  const fill = document.createElement("div");
  fill.className = "result-fill";
  fill.style.width = `${Math.max(0, Math.min(100, item.probability_percent))}%`;
  track.append(fill);
  card.append(rank, crop, percent, track);
  return card;
}

function renderResults(result) {
  resultsMeta.textContent = `${translations[currentLanguage].request} #${result.prediction_id}`;
  resultsList.replaceChildren(...result.top_predictions.map(makeResultCard));
  weatherNote.textContent = translations[currentLanguage].weatherNote;
  resultsSection.hidden = false;
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

languageButton.addEventListener("click", () => {
  setLanguage(currentLanguage === "ar" ? "en" : "ar");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const copy = translations[currentLanguage];

  if (!form.reportValidity()) {
    showStatus(copy.required, true);
    return;
  }

  const formValues = Object.fromEntries(new FormData(form).entries());
  const payload = Object.fromEntries(
    Object.entries(formValues).map(([key, value]) => [
      key,
      key === "season" ? value : Number(value)
    ])
  );

  if (
    payload.temp_min_c > payload.temp_mean_c ||
    payload.temp_mean_c > payload.temp_max_c
  ) {
    showStatus(copy.temperature, true);
    form.elements.temp_min_c.focus();
    return;
  }

  submitButton.disabled = true;
  showStatus(copy.loading);

  try {
    const response = await fetch("/predict?top_n=3", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      showStatus(
        copy.errors[response.status] || result.detail || copy.failed,
        true
      );
      return;
    }

    renderResults(result);
    showStatus(translations[currentLanguage].success);
  } catch {
    showStatus(copy.failed, true);
  } finally {
    submitButton.disabled = false;
  }
});

setLanguage(currentLanguage);
