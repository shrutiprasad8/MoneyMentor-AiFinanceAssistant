const searchField = document.querySelector("#searchField");
const tableOutput = document.querySelector(".table-output");
const appTable = document.querySelector(".app-table");
const paginationContainer = document.querySelector(".pagination-container");
const noResults = document.querySelector(".no-results");
const tbody = document.querySelector(".table-body");

if (tableOutput) {
  tableOutput.style.display = "none";
}

if (searchField) {
  searchField.addEventListener("keyup", (e) => {
    const searchValue = e.target.value;
    const sym = window.MM_CURRENCY_SYMBOL || "₹";

    if (searchValue.trim().length > 0) {
      if (paginationContainer) paginationContainer.style.display = "none";
      tbody.innerHTML = "";
      fetch("/search-expenses", {
        body: JSON.stringify({ searchText: searchValue }),
        method: "POST",
      })
        .then((res) => res.json())
        .then((data) => {
          appTable.style.display = "none";
          tableOutput.style.display = "block";

          if (data.length === 0) {
            noResults.style.display = "block";
            tableOutput.style.display = "none";
          } else {
            noResults.style.display = "none";
            data.forEach((item) => {
              tbody.innerHTML += `
                <tr>
                  <td><strong>${sym}${Number(item.amount).toFixed(2)}</strong></td>
                  <td><span class="mm-pill-sage">${item.category}</span></td>
                  <td>${item.description}</td>
                  <td style="color:#6d726f;">${item.date}</td>
                  <td style="text-align:right;">
                    <a href="/edit-expense/${item.id}" class="mm-btn mm-btn-ghost" style="padding:6px 12px;font-size:12px;">Edit</a>
                  </td>
                </tr>`;
            });
          }
        });
    } else {
      tableOutput.style.display = "none";
      appTable.style.display = "block";
      if (paginationContainer) paginationContainer.style.display = "flex";
      noResults.style.display = "none";
    }
  });
}
