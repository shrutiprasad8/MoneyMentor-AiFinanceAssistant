Chart.defaults.global.defaultFontFamily = "'Plus Jakarta Sans', 'Poppins', sans-serif";
Chart.defaults.global.defaultFontColor = "#848885";

function number_format(number, decimals, dec_point, thousands_sep) {
  number = (number + "").replace(",", "").replace(" ", "");
  var n = !isFinite(+number) ? 0 : +number,
    prec = !isFinite(+decimals) ? 0 : Math.abs(decimals),
    sep = typeof thousands_sep === "undefined" ? "," : thousands_sep,
    dec = typeof dec_point === "undefined" ? "." : dec_point,
    s = "",
    toFixedFix = function (n, prec) {
      var k = Math.pow(10, prec);
      return "" + Math.round(n * k) / k;
    };
  s = (prec ? toFixedFix(n, prec) : "" + Math.round(n)).split(".");
  if (s[0].length > 3) {
    s[0] = s[0].replace(/\B(?=(?:\d{3})+(?!\d))/g, sep);
  }
  if ((s[1] || "").length < prec) {
    s[1] = s[1] || "";
    s[1] += new Array(prec - s[1].length + 1).join("0");
  }
  return s.join(dec);
}

var ctx = document.getElementById("myAreaChart");
if (ctx) {
  window.myLineChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
      datasets: [
        {
          label: "Earnings",
          lineTension: 0.38,
          backgroundColor: "rgba(79, 114, 97, 0.12)",
          borderColor: "#4f7261",
          pointRadius: 3,
          pointBackgroundColor: "#4f7261",
          pointBorderColor: "#ffffff",
          pointHoverRadius: 5,
          pointHoverBackgroundColor: "#141517",
          pointHoverBorderColor: "#ffffff",
          pointHitRadius: 10,
          pointBorderWidth: 2,
          data: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      scales: {
        xAxes: [{
          gridLines: { display: false, drawBorder: false },
          ticks: { maxTicksLimit: 12 },
        }],
        yAxes: [{
          ticks: {
            maxTicksLimit: 5,
            padding: 10,
            callback: function (value) {
              var sym = window.MM_CURRENCY_SYMBOL || "₹";
              return sym + number_format(value);
            },
          },
          gridLines: { color: "#f1f0ea", drawBorder: false },
        }],
      },
      legend: { display: false },
      tooltips: {
        backgroundColor: "#141517",
        bodyFontColor: "#ffffff",
        titleFontColor: "#ffffff",
        displayColors: false,
        intersect: false,
        mode: "index",
        callbacks: {
          label: function (tooltipItem, chart) {
            var sym = window.MM_CURRENCY_SYMBOL || "₹";
            var datasetLabel = chart.datasets[tooltipItem.datasetIndex].label || "";
            return datasetLabel + ": " + sym + number_format(tooltipItem.yLabel);
          },
        },
      },
    },
  });
}
