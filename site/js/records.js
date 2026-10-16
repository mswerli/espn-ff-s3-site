/* ============================================================
   RECORDS
============================================================ */
let allRecords = [];

loadText("all_time_records.csv")
  .then(csv => {
    const { headers, rows } = parseCSV(csv);

    const idx = {
      category: headers.indexOf("Category"),
      record: headers.indexOf("Record"),
      owner: headers.indexOf("Owner"),
      detail: headers.indexOf("Detail"),
      points: headers.indexOf("Points"),
      year: headers.indexOf("Year"),
      week: headers.indexOf("Week")
    };

    allRecords = rows.map(r => ({
      Category: r[idx.category],
      Record: r[idx.record],
      Owner: r[idx.owner],
      Detail: r[idx.detail],
      Points: r[idx.points],
      Year: r[idx.year],
      Week: r[idx.week]
    }));

    renderRecords("All");
    makeTableSortable(document.getElementById("records-table"));
  })
  .catch(reportLoadError("#records-table"));

function renderRecords(category) {
  const tbody = document.querySelector("#records-table tbody");
  tbody.innerHTML = "";

  allRecords
    .filter(r => category === "All" || r.Category === category)
    .forEach(r => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${r.Category}</td>
        <td>${r.Record}</td>
        <td>${r.Owner}</td>
        <td>${r.Detail}</td>
        <td>${r.Points}</td>
        <td>${r.Year}</td>
        <td>${r.Week}</td>
      `;
      tbody.appendChild(tr);
    });
}

document.getElementById("category-filter").addEventListener("change", e => {
  renderRecords(e.target.value);
});
