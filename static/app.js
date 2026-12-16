async function postJSON(url, data) {
  const response = await fetch(url, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data)
  });
  if (!response.ok) throw new Error("حدث خطأ في الاتصال بالخادم.");
  return response.json();
}
async function getRecommendations() {
  const out = document.getElementById("cropResult");
  out.textContent = "جارٍ إعداد الاقتراحات...";
  try {
    const data = await postJSON("/recommend", {
      soil: document.getElementById("soil").value,
      season: document.getElementById("season").value,
      water: document.getElementById("water").value
    });
    out.textContent = "المحاصيل المقترحة مبدئيًا:\n• " + data.crops.join("\n• ") +
      "\n\nملاحظة: " + data.note + "\n\n" + data.notice;
  } catch (e) { out.textContent = e.message; }
}
async function calculateWater() {
  const out = document.getElementById("waterResult");
  try {
    const data = await postJSON("/irrigation", {
      area: document.getElementById("area").value,
      water_mm: document.getElementById("waterMm").value
    });
    out.textContent = "الكمية التقديرية: " + data.water_m3 + " متر مكعب.\n" + data.explanation;
  } catch (e) { out.textContent = e.message; }
}
async function askAssistant() {
  const out = document.getElementById("assistantResult");
  try {
    const data = await postJSON("/assistant", {
      question: document.getElementById("question").value
    });
    out.textContent = data.answer;
  } catch (e) { out.textContent = e.message; }
}
