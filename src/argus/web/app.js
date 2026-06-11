const timeline = document.querySelector("#timeline");
const matches = document.querySelector("#matches");
const answer = document.querySelector("#answer");
const form = document.querySelector("#ask-form");
const question = document.querySelector("#question");
const refresh = document.querySelector("#refresh");

function fmtTime(value) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function memoryCard(record, score) {
  const image = record.image_path
    ? `<a href="/memories/${record.id}/image" target="_blank"><img class="thumb" src="/memories/${record.id}/image" alt=""></a>`
    : `<div class="thumb"></div>`;
  const scoreText = score === undefined ? "" : `<span class="score">${score.toFixed(3)}</span>`;
  return `
    <article class="memory">
      ${image}
      <div>
        <div class="caption">${escapeHtml(record.caption)}</div>
        <div class="meta">
          <span>${fmtTime(record.captured_at)}</span>
          <span>${escapeHtml(record.source)}</span>
          ${scoreText}
        </div>
      </div>
    </article>
  `;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function loadRecent() {
  timeline.innerHTML = "";
  const response = await fetch("/memories/recent?limit=40");
  const records = await response.json();
  timeline.innerHTML = records.length
    ? records.map((record) => memoryCard(record)).join("")
    : `<p class="meta">No memories yet.</p>`;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const q = question.value.trim();
  if (!q) return;
  answer.hidden = false;
  answer.textContent = "Thinking...";
  matches.innerHTML = "";
  const response = await fetch(`/answer?q=${encodeURIComponent(q)}&limit=8`);
  const result = await response.json();
  answer.textContent = result.answer;
  matches.innerHTML = result.hits.length
    ? result.hits.map((hit) => memoryCard(hit.record, hit.score)).join("")
    : `<p class="meta">No matches.</p>`;
});

refresh.addEventListener("click", loadRecent);
loadRecent();
