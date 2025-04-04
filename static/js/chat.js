/**
 * FinanceGuru - Chat JavaScript
 * Handles the AI chat functionality
 */

document.addEventListener('DOMContentLoaded', function() {
    initializeChat();
    scrollChatToBottom();
});

/**
 * Initialize the chat functionality
 */
function initializeChat() {
    const chatForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const chatMessages = document.getElementById('chat-messages');
    const typingIndicator = document.getElementById('typing-indicator');
    
    if (!chatForm || !chatInput || !chatMessages) return;
    
    // Form submission handler
    chatForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const query = chatInput.value.trim();
        if (!query) return;
        
        // Display user message
        addUserMessage(query);
        
        // Clear input
        chatInput.value = '';
        
        // Show typing indicator
        if (typingIndicator) {
            typingIndicator.classList.remove('d-none');
        }
        
        // Scroll to bottom
        scrollChatToBottom();
        
        // Send request to backend
        fetch('/ask', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ query: query })
        })
        .then(response => response.json())
        .then(data => {
            // Hide typing indicator
            if (typingIndicator) {
                typingIndicator.classList.add('d-none');
            }
            
            if (data.status === 'success') {
                // Display AI response
                addAssistantMessage(data.response);
            } else {
                // Display error
                addAssistantMessage('I\'m sorry, I couldn\'t process your request. Please try again.');
            }
            
            // Scroll to bottom
            scrollChatToBottom();
        })
        .catch(error => {
            console.error('Error sending message:', error);
            
            // Hide typing indicator
            if (typingIndicator) {
                typingIndicator.classList.add('d-none');
            }
            
            // Display error message
            addAssistantMessage('I\'m sorry, there was an error processing your request. Please try again later.');
            
            // Scroll to bottom
            scrollChatToBottom();
        });
    });
}

/**
 * Add a user message to the chat
 * @param {string} message - User message text
 */
function addUserMessage(message) {
    const chatMessages = document.getElementById('chat-messages');
    
    if (!chatMessages) return;
    
    const currentTime = new Date();
    const formattedTime = currentTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    const messageHtml = `
        <div class="message user-message">
            <div class="message-avatar">
                <i class="fas fa-user"></i>
            </div>
            <div class="message-content">
                <div class="message-text">
                    <p>${escapeHtml(message)}</p>
                </div>
                <div class="message-time">${formattedTime}</div>
            </div>
        </div>
    `;
    
    chatMessages.insertAdjacentHTML('beforeend', messageHtml);
}

/**
 * Add an assistant message to the chat
 * @param {string} message - Assistant message text
 */
function addAssistantMessage(message) {
    const chatMessages = document.getElementById('chat-messages');
    
    if (!chatMessages) return;
    
    // Format message, preserving line breaks
    const formattedMessage = message.replace(/\n/g, '<br>');
    
    const messageHtml = `
        <div class="message assistant-message">
            <div class="message-avatar">
                <i class="fas fa-robot"></i>
            </div>
            <div class="message-content">
                <div class="message-text">
                    ${formattedMessage}
                </div>
            </div>
        </div>
    `;
    
    chatMessages.insertAdjacentHTML('beforeend', messageHtml);
}

/**
 * Scroll the chat container to the bottom
 */
function scrollChatToBottom() {
    const chatMessages = document.getElementById('chat-messages');
    
    if (chatMessages) {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }
}

/**
 * Escape HTML to prevent XSS attacks
 * @param {string} html - String that might contain HTML
 * @returns {string} - Escaped HTML string
 */
function escapeHtml(html) {
    const div = document.createElement('div');
    div.textContent = html;
    return div.innerHTML;
}
