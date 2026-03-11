const form = document.getElementById("form");

const description = document.getElementById("description");
const amount = document.getElementById("amount");
const type = document.getElementById("type");
const category = document.getElementById("category");
const date = document.getElementById("date");

const balance = document.getElementById("balance");
const income = document.getElementById("income");
const expense = document.getElementById("expense");

const list = document.getElementById("transaction-list");

const ctx = document.getElementById("expenseChart");

const allBtn = document.getElementById("all");
const incomeBtn = document.getElementById("income-filter");
const expenseBtn = document.getElementById("expense-filter");

let chart;

let transactions =
  JSON.parse(localStorage.getItem("transactions")) || [];

function updateLocalStorage() {
  localStorage.setItem("transactions", JSON.stringify(transactions));
}

function addTransaction(e) {
  e.preventDefault();

  if (description.value === "" || amount.value === "") {
    alert("Please enter description and amount");
    return;
  }

  const transaction = {
    id: Date.now(),
    description: description.value,
    amount:
      type.value === "expense"
        ? -Number(amount.value)
        : Number(amount.value),
    type: type.value,
    category: category.value,
    date: date.value,
  };

  transactions.push(transaction);

  updateLocalStorage();

  addTransactionDOM(transaction);

  updateValues();
  updateChart();

  description.value = "";
  amount.value = "";
}

function addTransactionDOM(transaction) {
  const sign = transaction.amount < 0 ? "-" : "+";

  const item = document.createElement("li");

  item.classList.add(transaction.amount < 0 ? "minus" : "plus");

  item.innerHTML = `
    <div>
        <strong>${transaction.description}</strong>
        <small>${transaction.category} | ${transaction.date}</small>
    </div>

    <span>${sign}₹${Math.abs(transaction.amount)}</span>

    <button class="delete-btn" onclick="removeTransaction(${
      transaction.id
    })">x</button>
  `;

  list.appendChild(item);
}

function filterTransactions(type) {
  list.innerHTML = "";

  let filtered = transactions;

  if (type === "income") {
    filtered = transactions.filter((t) => t.amount > 0);
  }

  if (type === "expense") {
    filtered = transactions.filter((t) => t.amount < 0);
  }

  filtered.forEach(addTransactionDOM);
}

function updateValues() {
  const amounts = transactions.map((transaction) => transaction.amount);

  const total = amounts.reduce((acc, item) => acc + item, 0);

  const incomeTotal = amounts
    .filter((item) => item > 0)
    .reduce((acc, item) => acc + item, 0);

  const expenseTotal = amounts
    .filter((item) => item < 0)
    .reduce((acc, item) => acc + item, 0);

  balance.innerText = "₹" + total;
  income.innerText = "₹" + incomeTotal;
  expense.innerText = "₹" + Math.abs(expenseTotal);
}

function updateChart() {
  const categoryTotals = {};

  transactions.forEach((t) => {
    if (t.amount < 0) {
      const cat = t.category;

      if (!categoryTotals[cat]) {
        categoryTotals[cat] = 0;
      }

      categoryTotals[cat] += Math.abs(t.amount);
    }
  });

  const labels = Object.keys(categoryTotals);
  const data = Object.values(categoryTotals);

  if (chart) {
    chart.destroy();
  }

  chart = new Chart(ctx, {
    type: "pie",

    data: {
      labels: labels,

      datasets: [
        {
          data: data,

          backgroundColor: [
            "#ff6384",
            "#36a2eb",
            "#ffce56",
            "#4bc0c0",
            "#9966ff",
            "#ff9f40",
          ],
        },
      ],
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

function removeTransaction(id) {
  transactions = transactions.filter(
    (transaction) => transaction.id !== id
  );

  updateLocalStorage();

  init();
}

function init() {
  list.innerHTML = "";

  transactions.forEach(addTransactionDOM);

  updateValues();
  updateChart();
}

form.addEventListener("submit", addTransaction);

allBtn.addEventListener("click", () => filterTransactions("all"));
incomeBtn.addEventListener("click", () =>
  filterTransactions("income")
);
expenseBtn.addEventListener("click", () =>
  filterTransactions("expense")
);

init();