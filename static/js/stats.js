const renderChart = (data, labels) => {
  var canvas = document.getElementById("myChart");
  if (!canvas) return;
  var ctx = canvas.getContext("2d");
  new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: labels,
      datasets: [
        {
          label: "Last 6 months expenses",
          data: data,
          backgroundColor: [
            "#4f7261",
            "#141517",
            "#7a9a89",
            "#c5b89e",
            "#9eb3a7",
            "#5a5e5b",
            "#d9d6cc",
            "#3a5749",
          ],
          borderColor: "#ffffff",
          borderWidth: 2,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      cutoutPercentage: 62,
      legend: {
        position: "bottom",
        labels: { boxWidth: 12, padding: 14, fontColor: "#4a4e4b" },
      },
      title: {
        display: false,
      },
    },
  });
};

const getChartData = () => {
  fetch("/expense_category_summary")
    .then((res) => res.json())
    .then((results) => {
      const category_data = results.expense_category_data || {};
      const labels = Object.keys(category_data);
      const data = Object.values(category_data);
      renderChart(data, labels);
    });
};

document.addEventListener("DOMContentLoaded", getChartData);
