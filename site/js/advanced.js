/* ============================================================
   ADVANCED METRICS (All-Time + Season Dropdown, ONE TABLE)
============================================================ */
loadText("advanced_team_metrics.csv")
  .then(t => {
    const { headers, rows } = parseCSV(t);
    const idx = {
      year: headers.indexOf("Year"),
      owner: headers.indexOf("Owner Name"),
      truew: headers.indexOf("Normalized True Wins"),
      truel: headers.indexOf("Normalized True Losses"),
      wl: headers.indexOf("True W/L"),
      pct: headers.indexOf("True W/L %"),
      luck: headers.indexOf("Luck Index"),
      sos: headers.indexOf("Strength of Schedule"),
      eff: headers.indexOf("Manager Efficiency")
    };

    const seasonMap = {}, overall = {};
    rows.forEach(r => {
      const y = r[idx.year];
      if (!seasonMap[y]) seasonMap[y] = [];
      seasonMap[y].push(r);

      if (!overall[r[idx.owner]])
        overall[r[idx.owner]] = { c: 0, w: 0, l: 0, luck: 0, sos: 0, eff: 0 };

      const o = overall[r[idx.owner]];
      o.c++;
      o.w += +r[idx.truew];
      o.l += +r[idx.truel];
      o.luck += +r[idx.luck];
      o.sos += +r[idx.sos];
      o.eff += +r[idx.eff];
    });

    const select = document.getElementById("advanced-season-select");
    const container = document.getElementById("advanced-table-container");
    const tables = {};

    const allTable = document.createElement("table");
    allTable.innerHTML = `
      <thead>
        <tr>
          <th>Owner</th>
          <th>True W/L</th>
          <th>True W/L %</th>
          <th>Luck</th>
          <th>SOS</th>
          <th>Efficiency</th>
        </tr>
      </thead>`;
    const allTB = document.createElement("tbody");

    Object.entries(overall).forEach(([k, o]) => {
      const total = o.w + o.l;
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${k}</td>
        <td>${o.w.toFixed(1)} - ${o.l.toFixed(1)}</td>
        <td>${total ? (o.w / total).toFixed(3) : "0.000"}</td>
        <td>${(o.luck / o.c).toFixed(3)}</td>
        <td>${(o.sos / o.c).toFixed(2)}</td>
        <td>${(o.eff / o.c).toFixed(3)}</td>`;
      allTB.appendChild(tr);
    });

    allTable.appendChild(allTB);
    makeTableSortable(allTable);
    tables["all"] = allTable;

    Object.keys(seasonMap).sort((a, b) => b - a).forEach(y => {
      const opt = document.createElement("option");
      opt.value = y; opt.textContent = y;
      select.appendChild(opt);

      const table = document.createElement("table");
      table.innerHTML = `
        <thead>
          <tr>
            <th>Owner</th>
            <th>True W/L</th>
            <th>True %</th>
            <th>Luck</th>
            <th>SOS</th>
            <th>Efficiency</th>
          </tr>
        </thead>`;
      const tb = document.createElement("tbody");

      seasonMap[y].forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>${r[idx.owner]}</td>
          <td>${r[idx.wl]}</td>
          <td>${r[idx.pct]}</td>
          <td>${r[idx.luck]}</td>
          <td>${(+r[idx.sos]).toFixed(2)}</td>
          <td>${(+r[idx.eff]).toFixed(3)}</td>`;
        tb.appendChild(tr);
      });

      table.appendChild(tb);
      makeTableSortable(table);
      tables[y] = table;
    });

    function renderAdvanced(v) {
      container.innerHTML = "";
      container.appendChild(tables[v]);
    }
    renderAdvanced("all");
    select.onchange = e => renderAdvanced(e.target.value);
  })
  .catch(reportLoadError("#advanced-table-container"));
