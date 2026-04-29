let categoryChartInstance = null;
let barChartInstance = null;
let trendChartInstance = null;

const typeSelect = document.getElementById("type");
const expenseCategory = document.getElementById("expense-category");
const incomeCategory = document.getElementById("income-category");
const recurringCheckbox = document.getElementById("is-recurring");
const recurringOptions = document.getElementById("recurring-options");
const recurrenceFrequency = document.getElementById("recurrence-frequency");
const recurrenceEndDate = document.getElementById("recurrence-end-date");

function toggleCategory() {
    if (!typeSelect || !expenseCategory || !incomeCategory) {
        return;
    }

    if (typeSelect.value === "income") {
        incomeCategory.style.display = "block";
        expenseCategory.style.display = "none";
        incomeCategory.disabled = false;
        expenseCategory.disabled = true;
        return;
    }

    incomeCategory.style.display = "none";
    expenseCategory.style.display = "block";
    incomeCategory.disabled = true;
    expenseCategory.disabled = false;
}

function toggleRecurringOptions() {
    if (!recurringCheckbox || !recurringOptions || !recurrenceFrequency || !recurrenceEndDate) {
        return;
    }

    const enabled = recurringCheckbox.checked;
    recurringOptions.classList.toggle("is-hidden", !enabled);
    recurrenceFrequency.disabled = !enabled;
    recurrenceEndDate.disabled = !enabled;

    if (!enabled) {
        recurrenceFrequency.value = "";
        recurrenceEndDate.value = "";
    }
}

function highlightActiveFilter() {
    const params = new URLSearchParams(window.location.search);
    const filter = params.get("filter") || "all";
    const buttons = document.querySelectorAll(".filter-btn");

    buttons.forEach((button) => {
        button.classList.remove("active-filter");
        if (button.value === filter) {
            button.classList.add("active-filter");
        }
    });
}

function parseChartDataset(containerId) {
    const node = document.getElementById(containerId);
    if (!node) {
        return null;
    }

    return {
        labels: JSON.parse(node.dataset.labels || "[]"),
        values: JSON.parse(node.dataset.values || "[]"),
    };
}

function loadPieChart() {
    const dataset = parseChartDataset("chart-data");
    const canvas = document.getElementById("categoryChart");

    if (!dataset || !canvas || dataset.labels.length === 0) {
        return;
    }

    if (categoryChartInstance) {
        categoryChartInstance.destroy();
    }

    categoryChartInstance = new Chart(canvas, {
        type: "pie",
        data: {
            labels: dataset.labels,
            datasets: [{
                data: dataset.values,
                backgroundColor: [
                    "#ff6b6b",
                    "#4dabf7",
                    "#51cf66",
                    "#ffd43b",
                    "#845ef7",
                    "#ffa94d",
                ],
                borderWidth: 1,
            }],
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: "bottom",
                },
            },
        },
    });
}

function loadBarChart() {
    const dataset = parseChartDataset("bar-chart-data");
    const canvas = document.getElementById("monthlyBarChart");

    if (!dataset || !canvas || dataset.labels.length === 0) {
        return;
    }

    if (barChartInstance) {
        barChartInstance.destroy();
    }

    barChartInstance = new Chart(canvas, {
        type: "bar",
        data: {
            labels: dataset.labels,
            datasets: [{
                label: "Monthly Expenses",
                data: dataset.values,
                backgroundColor: "#4dabf7",
            }],
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    display: false,
                },
            },
            scales: {
                y: {
                    beginAtZero: true,
                },
            },
        },
    });
}

function loadLineChart() {
    const dataset = parseChartDataset("line-data");
    const canvas = document.getElementById("trendChart");

    if (!dataset || !canvas || dataset.labels.length === 0) {
        return;
    }

    const context = canvas.getContext("2d");

    if (trendChartInstance) {
        trendChartInstance.destroy();
    }

    trendChartInstance = new Chart(context, {
        type: "line",
        data: {
            labels: dataset.labels,
            datasets: [{
                label: "Monthly Expenses",
                data: dataset.values,
                borderWidth: 3,
                tension: 0.3,
                fill: true,
                pointRadius: 5,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                },
            },
        },
    });
}

function initializeThemeToggle() {
    const toggleButton = document.getElementById("theme-toggle");
    if (!toggleButton) {
        return;
    }

    const body = document.body;
    const storedTheme = localStorage.getItem("theme");

    if (storedTheme === "dark") {
        body.classList.add("dark-theme");
        toggleButton.textContent = "Light Mode";
    }

    toggleButton.addEventListener("click", () => {
        body.classList.toggle("dark-theme");

        if (body.classList.contains("dark-theme")) {
            localStorage.setItem("theme", "dark");
            toggleButton.textContent = "Light Mode";
            return;
        }

        localStorage.setItem("theme", "light");
        toggleButton.textContent = "Dark Mode";
    });
}

document.addEventListener("DOMContentLoaded", () => {
    toggleCategory();
    toggleRecurringOptions();
    highlightActiveFilter();
    loadPieChart();
    loadBarChart();
    loadLineChart();
    initializeThemeToggle();

    if (typeSelect) {
        typeSelect.addEventListener("change", toggleCategory);
    }

    if (recurringCheckbox) {
        recurringCheckbox.addEventListener("change", toggleRecurringOptions);
    }
});
