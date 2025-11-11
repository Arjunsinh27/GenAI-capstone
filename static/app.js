// Global state
let sessionId = generateSessionId();
let isProcessing = false;

// DOM Elements
const chatContainer = document.getElementById('chatContainer');
const userInput = document.getElementById('userInput');
const sendBtn = document.getElementById('sendBtn');
const resetBtn = document.getElementById('resetBtn');
const statusDiv = document.getElementById('status');

// Generate unique session ID
function generateSessionId() {
    return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
}

// Add message to chat
function addMessage(role, content, chartData = null, functionCalls = []) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}-message`;
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    
    // Add role label
    const roleLabel = document.createElement('strong');
    roleLabel.textContent = role === 'user' ? 'You:' : 'Assistant:';
    contentDiv.appendChild(roleLabel);
    
    // Add content (support HTML for formatting)
    const contentP = document.createElement('div');
    contentP.innerHTML = formatMessage(content);
    contentDiv.appendChild(contentP);
    
    // Add function calls info (for assistant messages)
    if (functionCalls && functionCalls.length > 0) {
        const functionsDiv = document.createElement('div');
        functionsDiv.className = 'function-calls';
        functionsDiv.innerHTML = `<strong>Data Sources:</strong> ${functionCalls.join(', ')}`;
        contentDiv.appendChild(functionsDiv);
    }
    
    messageDiv.appendChild(contentDiv);
    chatContainer.appendChild(messageDiv);
    
    // Add chart if provided
    if (chartData) {
        renderChart(chartData);
    }
    
    // Scroll to bottom
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// Format message (preserve line breaks, lists, etc.)
function formatMessage(text) {
    // Convert markdown-style lists to HTML
    text = text.replace(/^\*\s+(.+)$/gm, '<li>$1</li>');
    text = text.replace(/^-\s+(.+)$/gm, '<li>$1</li>');
    
    // Wrap consecutive list items in <ul>
    text = text.replace(/(<li>.*<\/li>\s*)+/g, '<ul>$&</ul>');
    
    // Convert line breaks to <br>
    text = text.replace(/\n/g, '<br>');
    
    // Wrap in paragraph
    return `<p>${text}</p>`;
}

// Render chart
function renderChart(chartData) {
    if (!chartData || !chartData.data || chartData.data.length === 0) {
        return;
    }
    
    const chartContainer = document.createElement('div');
    chartContainer.className = 'chart-container';
    
    const title = document.createElement('h4');
    title.textContent = `${chartData.metric.toUpperCase()} Trend - ${chartData.machine_id}`;
    chartContainer.appendChild(title);
    
    const canvas = document.createElement('canvas');
    canvas.className = 'chart-canvas';
    chartContainer.appendChild(canvas);
    
    chatContainer.appendChild(chartContainer);
    
    // Extract labels and values
    const labels = chartData.data.map(d => {
        const date = new Date(d.timestamp);
        return date.toLocaleString('en-US', { 
            month: 'short', 
            day: 'numeric', 
            hour: '2-digit', 
            minute: '2-digit' 
        });
    });
    
    const values = chartData.data.map(d => d.value);
    
    // Create chart
    new Chart(canvas, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: chartData.metric,
                data: values,
                borderColor: '#667eea',
                backgroundColor: 'rgba(102, 126, 234, 0.1)',
                borderWidth: 3,
                tension: 0.4,
                fill: true,
                pointRadius: 4,
                pointHoverRadius: 6,
                pointBackgroundColor: '#667eea',
                pointBorderColor: '#fff',
                pointBorderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    mode: 'index',
                    intersect: false,
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    padding: 12,
                    titleFont: {
                        size: 14
                    },
                    bodyFont: {
                        size: 13
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: false,
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    },
                    ticks: {
                        font: {
                            size: 12
                        }
                    }
                },
                x: {
                    grid: {
                        display: false
                    },
                    ticks: {
                        font: {
                            size: 11
                        },
                        maxRotation: 45,
                        minRotation: 45
                    }
                }
            },
            interaction: {
                intersect: false,
                mode: 'index'
            }
        }
    });
    
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// Show loading indicator
function showLoading() {
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'message assistant-message';
    loadingDiv.id = 'loading-indicator';
    
    loadingDiv.innerHTML = `
        <div class="loading">
            <div class="loading-dots">
                <div class="loading-dot"></div>
                <div class="loading-dot"></div>
                <div class="loading-dot"></div>
            </div>
            <span>Analyzing...</span>
        </div>
    `;
    
    chatContainer.appendChild(loadingDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// Remove loading indicator
function removeLoading() {
    const loadingDiv = document.getElementById('loading-indicator');
    if (loadingDiv) {
        loadingDiv.remove();
    }
}

// Send message
async function sendMessage() {
    const message = userInput.value.trim();
    
    if (!message || isProcessing) {
        return;
    }
    
    // Add user message
    addMessage('user', message);
    
    // Clear input
    userInput.value = '';
    userInput.style.height = 'auto';
    
    // Disable input
    isProcessing = true;
    sendBtn.disabled = true;
    statusDiv.textContent = 'Processing...';
    
    // Show loading
    showLoading();
    
    try {
        // Send to backend
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: message,
                session_id: sessionId
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        // Update session ID
        sessionId = data.session_id;
        
        // Remove loading
        removeLoading();
        
        // Add assistant response
        addMessage('assistant', data.response, data.chart_data, data.function_calls);
        
        statusDiv.textContent = '';
        
    } catch (error) {
        console.error('Error:', error);
        removeLoading();
        addMessage('assistant', '❌ Sorry, an error occurred. Please try again.');
        statusDiv.textContent = 'Error occurred';
    } finally {
        isProcessing = false;
        sendBtn.disabled = false;
        userInput.focus();
    }
}

// Reset conversation
async function resetConversation() {
    if (!confirm('Start a new conversation? Current chat will be cleared.')) {
        return;
    }
    
    try {
        // Call reset API
        await fetch('/api/chat/reset', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                session_id: sessionId
            })
        });
        
        // Generate new session ID
        sessionId = generateSessionId();
        
        // Clear chat
        chatContainer.innerHTML = `
            <div class="message assistant-message">
                <div class="message-content">
                    <strong>Assistant:</strong>
                    <p>Hello! I can help you analyze manufacturing sensor data. Ask me about:</p>
                    <ul>
                        <li>Machine status and anomalies</li>
                        <li>Sensor trends and patterns</li>
                        <li>Maintenance recommendations</li>
                        <li>Troubleshooting failures</li>
                    </ul>
                    <p><em>Try: "Show all anomalies" or "What's the status of Machine-01?"</em></p>
                </div>
            </div>
        `;
        
        statusDiv.textContent = 'New conversation started';
        setTimeout(() => {
            statusDiv.textContent = '';
        }, 2000);
        
    } catch (error) {
        console.error('Reset error:', error);
        alert('Failed to reset conversation');
    }
}

// Auto-resize textarea
userInput.addEventListener('input', function() {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 120) + 'px';
});

// Send on Enter (Shift+Enter for new line)
userInput.addEventListener('keydown', function(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// Event listeners
sendBtn.addEventListener('click', sendMessage);
resetBtn.addEventListener('click', resetConversation);

// Focus input on load
userInput.focus();

// Test backend connection on load
window.addEventListener('load', async () => {
    try {
        const response = await fetch('/api/health');
        if (response.ok) {
            console.log('✅ Backend connected');
        }
    } catch (error) {
        console.error('❌ Backend connection failed:', error);
        statusDiv.textContent = 'Warning: Backend connection issue';
        statusDiv.style.color = 'red';
    }
});