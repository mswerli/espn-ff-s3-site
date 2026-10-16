/* ============================================================
   HABITS
============================================================ */
loadText("most_drafted_players.csv")
  .then(text => {
    const { rows } = parseCSV(text);

    const tbody = document.querySelector("#habits-table tbody");
    tbody.innerHTML = "";
    for (const row of rows) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${row[1]}</td>
        <td>${row[2]}</td>
        <td>${row[3]}</td>
        <td>${row[4]}</td>
      `;
      tbody.appendChild(tr);
    }

    makeTableSortable(document.getElementById("habits-table"));
  })
  .catch(reportLoadError("#habits-table"));
