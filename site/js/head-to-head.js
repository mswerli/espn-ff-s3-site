/* ============================================================
   HEAD TO HEAD (All-Time Only, Single Table)
============================================================ */
let h2hData = {};

loadText("head_to_head_lifetime.csv")
  .then(t => {
    const { headers, rows } = parseCSV(t);
    rows.forEach(r => {
      const row = {};
      headers.forEach((k, i) => row[k] = r[i]);
      if (!h2hData[row["Owner Name"]]) h2hData[row["Owner Name"]] = [];
      h2hData[row["Owner Name"]].push(row);
    });

    const sel = document.getElementById("owner-select");
    Object.keys(h2hData).sort().forEach(o => {
      const opt = document.createElement("option");
      opt.value = o; opt.textContent = o;
      sel.appendChild(opt);
    });
    sel.addEventListener("change", filterH2H);
    filterH2H();
  })
  .catch(reportLoadError("#h2h-table"));

function filterH2H() {
  const owner = document.getElementById("owner-select").value;
  const tb = document.querySelector("#h2h-table tbody");
  tb.innerHTML = "";
  (h2hData[owner] || []).forEach(r => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${r["Opponent Name"]}</td>
      <td>${r["Games Played"]}</td>
      <td>${r["Wins"]}</td>
      <td>${r["Losses"]}</td>
      <td>${r["Ties"]}</td>
      <td>${(+r["Points For"]).toFixed(2)}</td>
      <td>${(+r["Points Against"]).toFixed(2)}</td>
      <td>${((+r["Points For"]) - (+r["Points Against"])).toFixed(2)}</td>
      <td>${(+r["Win %"]).toFixed(2)}%</td>`;
    tb.appendChild(tr);
  });
  makeTableSortable(document.getElementById("h2h-table"));
}
