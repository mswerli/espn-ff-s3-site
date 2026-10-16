/* ============================================================
   THIS WEEK - the landing page
   One file, weekly_summary.json (league_reports/reports/weekly_overview.py):
   every week of the season with its payout, payout winner, survivor
   elimination and award winners. A week's "status" says how to read it:
     final        - played, results stand
     in_progress  - being played; values are "as of generated_at"
     upcoming     - only what the payout will be
============================================================ */
const DASH = `<span class="muted">—</span>`;

const fmtPoints = (n) => Number(n).toFixed(2);

function fmtUpdated(iso) {
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return "";
  return when.toLocaleString(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
  });
}

/* "RP 178.96", with the team (and any players) on hover. */
function winnerCell(owner, figure, hover) {
  const title = hover ? ` title="${escapeHTML(hover)}"` : "";
  return `<span class="winner"${title}><strong>${escapeHTML(owner)}</strong> <span class="muted">${escapeHTML(figure)}</span></span>`;
}

function payoutWinnerCell(payout) {
  if (!payout || !payout.owner) return DASH;
  const hover = [payout.team, (payout.players || []).join(", ")].filter(Boolean).join(" - ");
  return winnerCell(payout.owner, fmtPoints(payout.points), hover);
}

function awardCell(key, winner) {
  if (!winner) return DASH;
  const figure = key === "least_efficient" ? `${fmtPoints(winner.efficiency)}%` : fmtPoints(winner.points);
  return winnerCell(winner.owner, figure, winner.team);
}

function survivorCell(week, survivor) {
  if (week.status === "upcoming") return DASH;
  if (!week.survivor_eliminated) {
    return week.week >= survivor.last_elimination_week ? `<span class="muted">Pool closed</span>` : DASH;
  }
  const owner = `<strong>${escapeHTML(week.survivor_eliminated)}</strong>`;
  return week.status === "in_progress" ? `${owner} <span class="muted">lowest so far</span>` : owner;
}

function renderStatus(data) {
  const current = data.weeks.find(w => w.week === data.current_week);
  let state;
  if (!current) state = data.weeks.length ? "Season complete" : "Season hasn't started";
  else if (current.status === "in_progress") state = `Week ${current.week} in progress`;
  else state = `Week ${current.week} is up next`;

  document.getElementById("season-heading").textContent = `${data.year} Season`;
  const updated = fmtUpdated(data.generated_at);
  document.getElementById("status-line").textContent = updated ? `${state} · updated ${updated}` : state;
}

function renderSurvivor(survivor) {
  const list = document.getElementById("survivor-list");
  list.innerHTML = "";
  const atRisk = survivor.at_risk ? survivor.at_risk.owner : null;

  survivor.remaining.forEach(owner => {
    const li = document.createElement("li");
    li.textContent = owner;
    if (owner === atRisk) {
      li.classList.add("at-risk");
      li.title = "Lowest score so far this week";
    }
    list.appendChild(li);
  });

  const note = document.getElementById("survivor-note");
  if (!survivor.remaining.length) note.textContent = "No survivor pool results yet.";
  else if (atRisk) note.textContent = `${atRisk} has the lowest score so far this week.`;
  else note.textContent = "";
}

/* A league with no weekly payout rules gets no payout columns at all. */
const hasPayouts = (data) => data.weeks.some(w => w.payout);

function renderWeeks(data) {
  const payouts = hasPayouts(data);
  const table = document.getElementById("weeks-table");
  table.querySelector("thead").innerHTML = `
    <tr>
      <th>Week</th>
      ${payouts ? `<th class="text-col">Payout</th><th>Payout Winner</th>` : ""}
      <th>Survivor Out</th>
      ${data.awards.map(a => `<th>${escapeHTML(a.name)}</th>`).join("")}
    </tr>`;

  const tbody = table.querySelector("tbody");
  tbody.innerHTML = "";
  data.weeks.forEach(week => {
    const tr = document.createElement("tr");
    tr.className = `week-${week.status.replace("_", "-")}`;
    const live = week.status === "in_progress" ? ` <span class="badge">Live</span>` : "";
    tr.innerHTML = `
      <td class="week-col">${week.week}${live}</td>
      ${payouts ? `
      <td class="text-col">${week.payout ? escapeHTML(week.payout.text) : DASH}</td>
      <td>${payoutWinnerCell(week.payout)}</td>` : ""}
      <td>${survivorCell(week, data.survivor)}</td>
      ${data.awards.map(a => `<td>${awardCell(a.key, week.awards[a.key])}</td>`).join("")}`;
    tbody.appendChild(tr);
  });

  if (!data.weeks.length) {
    tbody.innerHTML = `<tr><td colspan="${2 + data.awards.length}" class="muted">No weeks to show yet.</td></tr>`;
  }
}

/* Per-owner totals. Final weeks only - a lead in a week still being played
   isn't a win yet. */
function renderTally(data) {
  const tally = {};
  const ensure = (owner) => {
    if (!tally[owner]) tally[owner] = { payouts: 0, awards: {}, survivor: "—" };
    return tally[owner];
  };

  data.survivor.remaining.forEach(owner => { ensure(owner).survivor = "Alive"; });
  Object.entries(data.survivor.eliminated).forEach(([owner, week]) => { ensure(owner).survivor = `Week ${week}`; });

  data.weeks.filter(w => w.status === "final").forEach(week => {
    if (week.payout && week.payout.owner) ensure(week.payout.owner).payouts += 1;
    Object.entries(week.awards).forEach(([key, winner]) => {
      const t = ensure(winner.owner);
      t.awards[key] = (t.awards[key] || 0) + 1;
    });
  });

  const payouts = hasPayouts(data);
  const table = document.getElementById("tally-table");
  table.querySelector("thead").innerHTML = `
    <tr>
      <th>Owner</th>
      ${payouts ? `<th>Payouts Won</th>` : ""}
      <th>Survivor Exit</th>
      ${data.awards.map(a => `<th>${escapeHTML(a.name)}</th>`).join("")}
    </tr>`;

  const tbody = table.querySelector("tbody");
  tbody.innerHTML = "";
  Object.entries(tally)
    .sort((a, b) => a[0].localeCompare(b[0]))
    .forEach(([owner, t]) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHTML(owner)}</td>
        ${payouts ? `<td>${t.payouts}</td>` : ""}
        <td>${t.survivor}</td>
        ${data.awards.map(a => `<td>${t.awards[a.key] || 0}</td>`).join("")}`;
      tbody.appendChild(tr);
    });
  makeTableSortable(table);
}

loadJSON("weekly_summary.json")
  .then(data => {
    renderStatus(data);
    renderSurvivor(data.survivor);
    renderWeeks(data);
    renderTally(data);
  })
  .catch(reportLoadError("#weeks-table"));
