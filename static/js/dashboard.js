/**
 * FinanceGuru - Dashboard JavaScript
 * Handles dashboard functionality, charts and expense tracking
 */

document.addEventListener('DOMContentLoaded', function() {
    // Add expense form toggle
    initializeExpenseForm();
    
    // Initialize financial tips
    initializeFinancialTips();
});

/**
 * Initialize the expense form and toggle functionality
 */
function initializeExpenseForm() {
    const addExpenseBtn = document.getElementById('add-expense-btn');
    const addFirstExpenseBtn = document.getElementById('add-first-expense-btn');
    const cancelExpenseBtn = document.getElementById('cancel-expense-btn');
    const expenseFormContainer = document.querySelector('.expense-form-container');
    
    if (addExpenseBtn && expenseFormContainer) {
        addExpenseBtn.addEventListener('click', function() {
            expenseFormContainer.style.display = 'block';
            addExpenseBtn.style.display = 'none';
        });
    }
    
    if (addFirstExpenseBtn && expenseFormContainer) {
        addFirstExpenseBtn.addEventListener('click', function() {
            expenseFormContainer.style.display = 'block';
            addExpenseBtn.style.display = 'none';
        });
    }
    
    if (cancelExpenseBtn && expenseFormContainer && addExpenseBtn) {
        cancelExpenseBtn.addEventListener('click', function() {
            expenseFormContainer.style.display = 'none';
            addExpenseBtn.style.display = 'block';
        });
    }
}

/**
 * Initialize the expense breakdown chart
 * @param {Array} categories - Expense categories
 * @param {Array} values - Expense amounts
 */
function initializeExpenseChart(categories, values) {
    const ctx = document.getElementById('expenseChart');
    
    if (!ctx) return;
    
    const colors = [
        '#1e40af', '#2563eb', '#3b82f6', '#60a5fa', '#93c5fd', 
        '#38bdf8', '#0ea5e9', '#0284c7', '#0369a1', '#075985'
    ];
    
    // Generate color array based on number of categories
    const chartColors = categories.map((_, index) => colors[index % colors.length]);
    
    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: categories,
            datasets: [{
                data: values,
                backgroundColor: chartColors,
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'right',
                    labels: {
                        font: {
                            size: 12
                        },
                        boxWidth: 15
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const value = context.raw;
                            const total = context.dataset.data.reduce((acc, val) => acc + val, 0);
                            const percentage = ((value / total) * 100).toFixed(1);
                            return `₹${value.toLocaleString('en-IN')} (${percentage}%)`;
                        }
                    }
                }
            }
        }
    });
}

/**
 * Initialize the monthly expense trend chart
 * @param {Array} labels - Month labels
 * @param {Array} data - Monthly expense data
 */
function initializeTrendChart(labels, data) {
    const ctx = document.getElementById('trendChart');
    
    if (!ctx) return;
    
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Monthly Expenses',
                data: data,
                backgroundColor: 'rgba(59, 130, 246, 0.2)',
                borderColor: '#3b82f6',
                borderWidth: 2,
                tension: 0.3,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return '₹' + value.toLocaleString('en-IN');
                        }
                    }
                }
            },
            plugins: {
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            return '₹' + context.raw.toLocaleString('en-IN');
                        }
                    }
                }
            }
        }
    });
}

/**
 * Fetch financial tips from the AI assistant
 */
function fetchFinancialTips() {
    const tipsContainer = document.getElementById('financial-tips-container');
    
    if (!tipsContainer) return;
    
    // Make a fetch request to get expense analysis
    fetch('/analyze-expenses')
        .then(response => {
            if (!response.ok) {
                throw new Error('Failed to fetch expense analysis');
            }
            return response.json();
        })
        .then(data => {
            if (data.status === 'success') {
                const analysis = data.analysis;
                
                // Create HTML content
                let html = `
                    <div class="mb-3">
                        <h5 class="mb-2">Spending Analysis</h5>
                        <p>${analysis.summary}</p>
                    </div>
                `;
                
                if (analysis.areas_of_concern && analysis.areas_of_concern.length > 0) {
                    html += `
                        <div class="mb-3">
                            <h5 class="mb-2">Areas to Review</h5>
                            <ul class="list-group">
                    `;
                    
                    analysis.areas_of_concern.forEach(area => {
                        html += `<li class="list-group-item list-group-item-warning">${area}</li>`;
                    });
                    
                    html += `
                            </ul>
                        </div>
                    `;
                }
                
                if (analysis.savings_opportunities && analysis.savings_opportunities.length > 0) {
                    html += `
                        <div>
                            <h5 class="mb-2">Savings Tips</h5>
                            <ul class="list-group">
                    `;
                    
                    analysis.savings_opportunities.forEach(tip => {
                        html += `<li class="list-group-item list-group-item-success">${tip}</li>`;
                    });
                    
                    html += `
                            </ul>
                        </div>
                    `;
                }
                
                tipsContainer.innerHTML = html;
            } else {
                tipsContainer.innerHTML = `
                    <div class="alert alert-info">
                        <i class="fas fa-info-circle me-2"></i>
                        Add more expenses to get personalized financial tips.
                    </div>
                `;
            }
        })
        .catch(error => {
            console.error('Error fetching financial tips:', error);
            tipsContainer.innerHTML = `
                <div class="alert alert-info">
                    <i class="fas fa-lightbulb me-2"></i>
                    <p>Try these general tips:</p>
                    <ul>
                        <li>Create a monthly budget and stick to it</li>
                        <li>Save at least 20% of your income</li>
                        <li>Build an emergency fund of 3-6 months' expenses</li>
                        <li>Consider tax-saving investments like PPF or ELSS</li>
                    </ul>
                </div>
            `;
        });
}
