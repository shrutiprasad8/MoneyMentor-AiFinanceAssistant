/**
 * FinanceGuru - Main JavaScript
 * Contains common functionality for the finance application
 */

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Format currency inputs and displays
    formatCurrencyElements();
    
    // Initialize any dismissible alerts
    initializeAlerts();
});

/**
 * Format currency values with the Indian Rupee format
 */
function formatCurrencyElements() {
    const currencyElements = document.querySelectorAll('.currency-value');
    
    currencyElements.forEach(element => {
        const value = parseFloat(element.textContent.replace(/[^\d.-]/g, ''));
        if (!isNaN(value)) {
            element.textContent = formatIndianCurrency(value);
        }
    });
}

/**
 * Format a number as Indian currency (₹)
 * @param {number} amount - The amount to format
 * @returns {string} - Formatted amount with the Indian Rupee symbol
 */
function formatIndianCurrency(amount) {
    // Convert to string and split by decimal point
    const parts = amount.toFixed(2).toString().split('.');
    
    // Format the whole number part with commas for Indian numbering system
    // (e.g., 1,00,000 instead of 100,000)
    let formattedWhole = parts[0];
    if (formattedWhole.length > 3) {
        const lastThree = formattedWhole.substring(formattedWhole.length - 3);
        const remaining = formattedWhole.substring(0, formattedWhole.length - 3);
        formattedWhole = remaining.replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + lastThree;
    }
    
    // Add the decimal part
    return '₹' + formattedWhole + '.' + parts[1];
}

/**
 * Initialize dismissible alerts with auto-close functionality
 */
function initializeAlerts() {
    const autoCloseAlerts = document.querySelectorAll('.alert-dismissible.auto-close');
    
    autoCloseAlerts.forEach(alert => {
        setTimeout(() => {
            const closeButton = alert.querySelector('.btn-close');
            if (closeButton) {
                closeButton.click();
            } else {
                alert.remove();
            }
        }, 5000); // Auto-close after 5 seconds
    });
}

/**
 * Shows a loading spinner in the specified container
 * @param {string} containerId - ID of the container to show spinner in
 */
function showSpinner(containerId) {
    const container = document.getElementById(containerId);
    if (container) {
        container.innerHTML = `
            <div class="d-flex justify-content-center">
                <div class="spinner-border text-primary" role="status">
                    <span class="visually-hidden">Loading...</span>
                </div>
            </div>
        `;
    }
}

/**
 * Display error message in a container
 * @param {string} containerId - ID of the container
 * @param {string} message - Error message to display
 */
function showError(containerId, message) {
    const container = document.getElementById(containerId);
    if (container) {
        container.innerHTML = `
            <div class="alert alert-danger">
                <i class="fas fa-exclamation-circle me-2"></i>
                ${message}
            </div>
        `;
    }
}
