/* ============================================================
   LEAGUE HISTORY — ONE TABLE, DROPDOWN CONTROLS IT
============================================================ */
loadText("league_history.csv")
  .then(csv => {
    const { headers, rows } = parseCSV(csv);

    const idx = {
      year: headers.indexOf("Year"),
      ownerId: headers.indexOf("Owner ID"),
      owner: headers.indexOf("Owner Name"),
      wins: headers.indexOf("Wins"),
      losses: headers.indexOf("Losses"),
      pf: headers.indexOf("Points For"),
      pa: headers.indexOf("Points Against"),
      standing: headers.indexOf("Final Standing"),
      sacko: headers.indexOf("Sacko"),
      champion: headers.indexOf("Champion")
    };

    const seasonMap = {};
    rows.forEach(r => {
      const y = r[idx.year];
      if (!seasonMap[y]) seasonMap[y] = [];
      seasonMap[y].push(r);
    });

    const seasonSelect = document.getElementById("season-select");
    seasonSelect.innerHTML = `<option value="all">All</option>`;
    const years = Object.keys(seasonMap).sort((a, b) => b - a);
    years.forEach(y => {
      const opt = document.createElement("option");
      opt.value = y;
      opt.textContent = y;
      seasonSelect.appendChild(opt);
    });

    const container = document.getElementById("tables-container");
    container.innerHTML = `
      <div class="table-wrapper">
        <table id="history-season-table">
          <thead></thead>
          <tbody></tbody>
        </table>
      </div>
    `;

    const table = document.getElementById("history-season-table");
    const thead = table.querySelector("thead");
    const tbody = table.querySelector("tbody");

    function setHeader(mode) {
      if (mode === "all") {
        thead.innerHTML = `
          <tr>
            <th>Owner</th>
            <th>Seasons</th>
            <th>Wins</th>
            <th>Losses</th>
            <th>Win %</th>
            <th>Points For</th>
            <th>Points Against</th>
            <th>Point Diff</th>
            <th>Championships</th>
            <th>Sackos</th>
          </tr>
        `;
      } else {
        thead.innerHTML = `
          <tr>
            <th>Owner</th>
            <th>Wins</th>
            <th>Losses</th>
            <th>Win %</th>
            <th>Points For</th>
            <th>Points Against</th>
            <th>Point Diff</th>
          </tr>
        `;
      }
    }

    function renderAllTimeAggregated() {
      const agg = {};

      rows.forEach(r => {
        const id = r[idx.ownerId];
        if (!agg[id]) {
          agg[id] = {
            owner: r[idx.owner],
            seasonsSet: new Set(),
            wins: 0,
            losses: 0,
            pf: 0,
            pa: 0,
            champs: 0,
            sackos: 0
          };
        }
        const o = agg[id];
        o.seasonsSet.add(r[idx.year]);
        o.wins += +r[idx.wins];
        o.losses += +r[idx.losses];
        o.pf += +r[idx.pf];
        o.pa += +r[idx.pa];
        if (r[idx.standing] === "1") o.champs += 1;
        if (r[idx.sacko] === "True") o.sackos += 1;
      });

      let out = Object.values(agg).map(o => {
        const games = o.wins + o.losses;
        const wp = games ? (o.wins / games) : 0;
        return {
          ...o,
          seasons: o.seasonsSet.size,
          wp,
          diff: o.pf - o.pa
        };
      });

      // 5+ seasons only
      out = out.filter(o => o.seasons >= 5);

      // Sort: Win% desc, then PF desc
      out.sort((a, b) => (b.wp - a.wp) || (b.pf - a.pf));

      tbody.innerHTML = "";
      out.forEach(o => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>${o.owner}</td>
          <td>${o.seasons}</td>
          <td>${o.wins}</td>
          <td>${o.losses}</td>
          <td>${(o.wp * 100).toFixed(1)}%</td>
          <td>${o.pf.toFixed(2)}</td>
          <td>${o.pa.toFixed(2)}</td>
          <td>${o.diff.toFixed(2)}</td>
          <td>${o.champs}</td>
          <td>${o.sackos}</td>
        `;
        tbody.appendChild(tr);
      });
    }

    function renderSeason(year) {
      const seasonRows = seasonMap[year] || [];
      const mapped = seasonRows.map(r => {
        const wins = +r[idx.wins];
        const losses = +r[idx.losses];
        const games = wins + losses;
        const wp = games ? wins / games : 0;
        const pf = +r[idx.pf];
        const pa = +r[idx.pa];
        return { r, wp, pf, pa };
      });

      mapped.sort((a, b) => (b.wp - a.wp) || (b.pf - a.pf));

      tbody.innerHTML = "";
      mapped.forEach(({ r, wp, pf, pa }) => {
        const isChampion = r[idx.standing] === "1";
        const isSacko = r[idx.sacko] === "True";

        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>
            ${r[idx.owner]}
            ${isChampion ? " 🏆" : ""}
            ${isSacko ? " 💩" : ""}
          </td>
          <td>${r[idx.wins]}</td>
          <td>${r[idx.losses]}</td>
          <td>${(wp * 100).toFixed(1)}%</td>
          <td>${pf.toFixed(2)}</td>
          <td>${pa.toFixed(2)}</td>
          <td>${(pf - pa).toFixed(2)}</td>
        `;
        tbody.appendChild(tr);
      });
    }

    function render(selection) {
      if (selection === "all") {
        setHeader("all");
        renderAllTimeAggregated();
      } else {
        setHeader("year");
        renderSeason(selection);
      }
      makeTableSortable(table);
    }

    seasonSelect.value = "all";
    render("all");

    seasonSelect.addEventListener("change", e => render(e.target.value));
  })
  .catch(reportLoadError("#tables-container"));
