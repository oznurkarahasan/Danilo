// Modern Chat Interface - Main JavaScript

// DOM Elements
const sidebar = document.getElementById('sidebar');
const sidebarToggle = document.getElementById('sidebar-toggle');
const sidebarOverlay = document.getElementById('sidebar-overlay');
const newChatBtn = document.getElementById('new-chat-btn');
const chatList = document.getElementById('chat-list');
const messagesContainer = document.getElementById('messages');
const userInput = document.getElementById('user-input');
const sendBtn = document.getElementById('send-btn');
const micBtn = document.getElementById('mic-btn');
const authBtn = document.getElementById('auth-btn');
const authStatus = document.getElementById('auth-status');
const authModal = document.getElementById('auth-modal');
const closeModal = document.getElementById('close-modal');
const loginBtn = document.getElementById('login-btn');
const usernameInput = document.getElementById('username');
const passwordInput = document.getElementById('password');
const managementPanel = document.getElementById('management-panel');
const panelTitle = document.getElementById('panel-title');
const panelContent = document.getElementById('panel-content');
const closePanelBtn = document.getElementById('close-panel');
const menuItems = document.querySelectorAll('.menu-item');
// ... (Diğer DOM öğeleri)

const showRegisterBtn = document.getElementById('show-register');
const showLoginBtn = document.getElementById('show-login');
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const authModalTitle = document.getElementById('auth-modal-title');
// API Configuration
const API_BASE = '/api/v1/';

// Global State
let chatContext = JSON.parse(sessionStorage.getItem('chatContext')) || [];
let isRecording = false;
let mediaRecorder = null;
let audioChunks = [];
let audioContext = null;
let analyser = null;
let silenceTimeout = null;
let accessToken = sessionStorage.getItem('accessToken') || '';
let currentChatId = sessionStorage.getItem('currentChatId') || null;
let chatMessages = JSON.parse(sessionStorage.getItem('chatMessages')) || [];

// Voice Activity Detection Settings
const VAD_SILENCE_THRESHOLD = -35;
const VAD_SILENCE_DURATION = 1500;

// ===== Utility Functions =====

// Simple Markdown to HTML converter
function formatMarkdown(text) {
    if (!text) return '';

    // Escape HTML first to prevent XSS, but preserve line breaks
    let html = text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');

    // Split into lines for better processing (preserve line breaks)
    const lines = html.split(/\n/);
    const processedLines = [];
    let inList = false;
    let listType = null; // 'ul' or 'ol'

    for (let i = 0; i < lines.length; i++) {
        let line = lines[i];

        // Headers
        if (line.match(/^### (.*)$/)) {
            if (inList) {
                processedLines.push(listType === 'ul' ? '</ul>' : '</ol>');
                inList = false;
            }
            line = line.replace(/^### (.*)$/, '<h3>$1</h3>');
        } else if (line.match(/^## (.*)$/)) {
            if (inList) {
                processedLines.push(listType === 'ul' ? '</ul>' : '</ol>');
                inList = false;
            }
            line = line.replace(/^## (.*)$/, '<h2>$1</h2>');
        } else if (line.match(/^# (.*)$/)) {
            if (inList) {
                processedLines.push(listType === 'ul' ? '</ul>' : '</ol>');
                inList = false;
            }
            line = line.replace(/^# (.*)$/, '<h1>$1</h1>');
        }
        // Unordered lists
        else if (line.match(/^[\*\-+] (.*)$/)) {
            if (!inList || listType !== 'ul') {
                if (inList) {
                    processedLines.push(listType === 'ol' ? '</ol>' : '');
                }
                processedLines.push('<ul>');
                inList = true;
                listType = 'ul';
            }
            line = line.replace(/^[\*\-+] (.*)$/, '<li>$1</li>');
        }
        // Ordered lists
        else if (line.match(/^\d+\. (.*)$/)) {
            if (!inList || listType !== 'ol') {
                if (inList) {
                    processedLines.push(listType === 'ul' ? '</ul>' : '');
                }
                processedLines.push('<ol>');
                inList = true;
                listType = 'ol';
            }
            line = line.replace(/^\d+\. (.*)$/, '<li>$1</li>');
        }
        // Regular line
        else {
            if (inList) {
                processedLines.push(listType === 'ul' ? '</ul>' : '</ol>');
                inList = false;
            }
        }

        // Format inline elements
        // Bold
        line = line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        line = line.replace(/__(.*?)__/g, '<strong>$1</strong>');

        // Italic (but not if already bold)
        line = line.replace(/(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)/g, '<em>$1</em>');
        line = line.replace(/(?<!_)_(?!_)(.*?)(?<!_)_(?!_)/g, '<em>$1</em>');

        // Code blocks (multiline)
        line = line.replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>');
        // Inline code
        line = line.replace(/`([^`]+)`/g, '<code>$1</code>');

        // Links
        line = line.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');

        processedLines.push(line);
    }

    // Close any open list
    if (inList) {
        processedLines.push(listType === 'ul' ? '</ul>' : '</ol>');
    }

    html = processedLines.join('\n');

    // Convert remaining line breaks to <br>
    html = html.replace(/\n/g, '<br>');

    return html;
}

// ===== Text-to-Speech =====
let currentSpeech = null;

function speakMessage(text) {
    // Önceki konuşmayı durdur
    if (currentSpeech) {
        window.speechSynthesis.cancel();
        currentSpeech = null;
    }

    if (!text) return;

    currentSpeech = new SpeechSynthesisUtterance(text);
    currentSpeech.lang = 'tr-TR'; // Türkçe için
    currentSpeech.rate = 1; // Hızı ayarlayabilirsiniz
    currentSpeech.pitch = 1; // Ton

    currentSpeech.onend = () => {
        currentSpeech = null;
    };

    window.speechSynthesis.speak(currentSpeech);
}

function stopSpeech() {
    // Konuşmayı durdur
    if (window.speechSynthesis.speaking) {
        window.speechSynthesis.cancel();
    }
    currentSpeech = null;
}


function getAuthToken() {
    return sessionStorage.getItem('accessToken') || '';
}

function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `panel-notification ${type}`;
    notification.textContent = message;

    // Find or create notification container
    let container = document.querySelector('.notification-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'notification-container';
        container.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 10000; display: flex; flex-direction: column; gap: 10px;';
        document.body.appendChild(container);
    }

    // Add notification to container
    container.appendChild(notification);

    // Auto remove after 3 seconds
    setTimeout(() => {
        notification.classList.add('fade-out');
        setTimeout(() => {
            notification.remove();
            // Remove container if empty
            if (container.children.length === 0) {
                container.remove();
            }
        }, 300);
    }, 3000);
}

function updateAuthStatus() {
    const username = sessionStorage.getItem('username');
    if (accessToken && username) {
        authStatus.textContent = username;
        // authBtn.textContent = 'Çıkış Yap'; // Removed as per user request
        authBtn.style.display = 'none'; // Hide button when logged in
        loadChatHistory();
    } else {
        authStatus.textContent = 'Misafir';
        authBtn.textContent = 'Giriş Yap';
        authBtn.style.display = 'block'; // Show button when logged out
        chatList.innerHTML = '<div class="empty-state"><i class="fas fa-lock"></i><p>Giriş yapın</p></div>';
    }
}

function autoResize() {
    userInput.style.height = 'auto';
    userInput.style.height = Math.min(userInput.scrollHeight, 120) + 'px';
}

function isRecipeMessage(text) {
    // Handle null or undefined text
    if (!text || typeof text !== 'string') {
        return false;
    }

    const lowerText = text.toLowerCase();

    // Exclude common greetings and casual conversations
    const casualPhrases = [
        'nasılsın', 'naber', 'merhaba', 'selam', 'günaydın', 'iyi akşamlar',
        'adın ne', 'kimsin', 'ne yapıyorsun', 'nasıl gidiyor',
        'teşekkür', 'sağol', 'hoşça kal', 'görüşürüz'
    ];

    // If it's a casual conversation, definitely not a recipe
    if (casualPhrases.some(phrase => lowerText.includes(phrase))) {
        return false;
    }

    // Must be longer than 150 characters (recipes are detailed)
    if (text.length < 150) return false;

    // Strong recipe indicators (must have at least one)
    const strongIndicators = [
        'malzemeler:', 'ingredients:',
        'yapılışı:', 'hazırlanışı:', 'tarifi:',
        'adımlar:', 'steps:',
        '📖', '🥘', '👨‍🍳' // RAG response emojis
    ];

    const hasStrongIndicator = strongIndicators.some(indicator => lowerText.includes(indicator));

    // Recipe-specific keywords
    const recipeKeywords = [
        'malzeme', 'ingredients',
        'gram', 'kg', 'ml', 'litre',
        'kaşık', 'su bardağı', 'çay kaşığı', 'yemek kaşığı',
        'fırın', 'oven', 'tavada', 'tencere',
        'karıştır', 'ekle', 'koy', 'pişir', 'kavur',
        'dakika', 'saat', 'minute',
        'doğra', 'yıka', 'temizle', 'soy'
    ];

    // Count recipe keywords
    const keywordCount = recipeKeywords.filter(keyword => lowerText.includes(keyword)).length;

    // Recipe if: has strong indicator OR has 3+ recipe keywords
    return hasStrongIndicator || keywordCount >= 3;
}

function addSaveButton(messageDiv, recipeText) {
    if (!accessToken || !messageDiv) return;

    const contentDiv = messageDiv.querySelector('.message-content');
    if (!contentDiv) return;

    // Check if button already exists
    if (contentDiv.querySelector('.save-recipe-btn')) return;

    // Check if it's a recipe
    if (!isRecipeMessage(recipeText)) return;

    const saveBtn = document.createElement('button');
    saveBtn.className = 'save-recipe-btn';
    saveBtn.innerHTML = '<i class="fas fa-star"></i>';
    saveBtn.title = 'Tarifi Kaydet';
    saveBtn.onclick = () => saveRecipeFromMessage(recipeText, messageDiv);
    contentDiv.appendChild(saveBtn);
}

function displayMessage(text, sender, saveToStorage = true) {
    // Handle null or undefined text
    if (!text) {
        console.warn('displayMessage called with empty text');
        return;
    }

    // Remove welcome screen
    const welcomeScreen = document.querySelector('.welcome-screen');
    if (welcomeScreen) {
        welcomeScreen.remove();
    }

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = formatMarkdown(text);

    messageDiv.appendChild(contentDiv);

    // Add save button for assistant messages if user is logged in and message looks like a recipe
    if (sender === 'assistant' && accessToken && isRecipeMessage(text)) {
        const saveBtn = document.createElement('button');
        saveBtn.className = 'save-recipe-btn';
        saveBtn.innerHTML = '<i class="fas fa-star"></i>';
        saveBtn.title = 'Tarifi Kaydet';
        saveBtn.onclick = () => saveRecipeFromMessage(text, messageDiv);
        contentDiv.appendChild(saveBtn);
    }

    messagesContainer.appendChild(messageDiv);

    // Save to sessionStorage
    if (saveToStorage) {
        const messageData = {
            text: text,
            sender: sender,
            timestamp: new Date().toISOString()
        };
        chatMessages.push(messageData);
        sessionStorage.setItem('chatMessages', JSON.stringify(chatMessages));
    }

    // Smooth scroll to bottom
    setTimeout(() => {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }, 100);

    // Force scroll after animation
    setTimeout(() => {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }, 400);
}



// ===== Sidebar Functions =====

function toggleSidebar() {
    sidebar.classList.toggle('open');
    sidebarOverlay.classList.toggle('active');
}

function closeSidebar() {
    sidebar.classList.remove('open');
    sidebarOverlay.classList.remove('active');
}

function openManagementPanel(title, content) {
    panelTitle.textContent = title;
    panelContent.innerHTML = content;
    managementPanel.classList.add('open');
}

function closeManagementPanel() {
    managementPanel.classList.remove('open');
}

// ===== Chat Functions =====

async function loadChatHistory() {
    if (!accessToken) return;

    try {
        const response = await fetch(`${API_BASE}assistant/saved-chats/`, {
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });

        if (response.ok) {
            const chats = await response.json();
            renderChatHistory(chats);
        } else if (response.status === 401) {
            // Token expired
            handleLogout();
        }
    } catch (error) {
        console.error('Chat history load error:', error);
    }
}

function filterChats(searchTerm) {
    const chatItems = document.querySelectorAll('.chat-item');
    chatItems.forEach(item => {
        const title = item.textContent.toLowerCase();
        if (title.includes(searchTerm.toLowerCase())) {
            item.style.display = 'flex';
        } else {
            item.style.display = 'none';
        }
    });
}

function renderChatHistory(chats) {
    if (!chats || chats.length === 0) {
        chatList.innerHTML = `
            <div class="search-container">
                <input type="text" id="chat-search" placeholder="Sohbetlerde ara..." class="search-input">
                <i class="fas fa-search search-icon"></i>
            </div>
            <div class="empty-state"><i class="fas fa-comment"></i><p>Henüz sohbet yok</p></div>
        `;
        return;
    }

    const searchHtml = `
        <div class="search-container">
            <input type="text" id="chat-search" placeholder="Sohbetlerde ara..." class="search-input">
            <i class="fas fa-search search-icon"></i>
        </div>
    `;

    const chatsHtml = chats.map(chat => `
        <div class="chat-item ${currentChatId == chat.id ? 'active' : ''}" data-chat-id="${chat.id}">
            <div class="chat-item-content">
                <span class="chat-item-title">${chat.title || 'Başlıksız Sohbet'}</span>
            </div>
            <button class="chat-delete-btn" data-chat-id="${chat.id}" title="Sohbeti Sil">
                <i class="fas fa-trash"></i>
            </button>
        </div>
    `).join('');

    chatList.innerHTML = searchHtml + chatsHtml;

    // Add search functionality
    const searchInput = document.getElementById('chat-search');
    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            filterChats(e.target.value);
        });
    }

    // Add click listeners for chat items
    document.querySelectorAll('.chat-item').forEach(item => {
        const chatContent = item.querySelector('.chat-item-content');
        chatContent.addEventListener('click', () => {
            const chatId = item.dataset.chatId;
            loadChat(chatId);

            // Update active state
            document.querySelectorAll('.chat-item').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
        });
    });

    // Add click listeners for delete buttons
    document.querySelectorAll('.chat-delete-btn').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            e.stopPropagation(); // Prevent chat from loading
            const chatId = btn.dataset.chatId;
            await deleteChat(chatId);
        });
    });
}

async function loadChat(chatId) {
    if (!accessToken) {
        console.error('No access token');
        return;
    }

    // Stop any ongoing speech
    stopSpeech();

    const url = `${API_BASE}assistant/saved-chats/${chatId}/`;
    console.log('Loading chat:', chatId, 'URL:', url);

    try {
        const response = await fetch(url, {
            headers: {
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            }
        });

        console.log('Response status:', response.status);

        if (response.ok) {
            const chat = await response.json();
            console.log('Chat loaded:', chat);
            console.log('Conversation data:', chat.conversation_data);

            currentChatId = chatId;
            chatContext = chat.conversation_data || [];

            // Save to sessionStorage
            sessionStorage.setItem('currentChatId', currentChatId);
            sessionStorage.setItem('chatContext', JSON.stringify(chatContext));

            // Clear and render messages
            messagesContainer.innerHTML = '';
            chatMessages = [];

            // Debug: Log all messages with details
            console.log('=== CHAT CONTEXT DEBUG ===');
            console.log('Total messages:', chatContext.length);

            chatContext.forEach((msg, index) => {
                console.log(`\nMessage ${index}:`, {
                    role: msg.role,
                    hasContent: !!msg.content,
                    contentLength: msg.content ? msg.content.length : 0,
                    contentPreview: msg.content ? msg.content.substring(0, 100) : 'NO CONTENT',
                    hasTool: !!msg.tool_calls
                });
            });

            // Render conversation
            let displayCount = 0;
            chatContext.forEach((msg, index) => {
                // Skip system and tool messages
                if (msg.role === 'system' || msg.role === 'tool') {
                    console.log(`Skipping message ${index}: ${msg.role}`);
                    return;
                }

                // Skip assistant tool calls without content
                if (msg.role === 'assistant' && msg.tool_calls && !msg.content) {
                    console.log(`Skipping message ${index}: assistant tool call`);
                    return;
                }

                // Display if has content
                if (msg.content && msg.content.trim().length > 0) {
                    console.log(`✅ Displaying message ${index}: ${msg.role} - "${msg.content.substring(0, 50)}..."`);
                    displayMessage(msg.content, msg.role, false); // Don't save to storage
                    displayCount++;
                } else {
                    console.log(`❌ Skipping message ${index}: ${msg.role} - no content`);
                }
            });

            console.log(`\n=== DISPLAYED ${displayCount} MESSAGES ===\n`);

            // Close sidebar on mobile
            if (window.innerWidth <= 1024) {
                closeSidebar();
            }
        } else {
            // Log detailed error
            const errorData = await response.json().catch(() => ({}));
            console.error('Load chat error:', response.status, errorData);
            displayMessage(`❌ Sohbet yüklenemedi: ${errorData.detail || response.statusText}`, 'assistant');
        }
    } catch (error) {
        console.error('Load chat error:', error);
        displayMessage(`❌ Sohbet yüklenemedi: ${error.message}`, 'assistant');
    }
}

async function deleteChat(chatId) {
    if (!confirm('Bu sohbeti silmek istediğinizden emin misiniz?')) {
        return;
    }

    try {
        const response = await fetch(`${API_BASE}assistant/saved-chats/${chatId}/`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${accessToken}` }
        });

        if (response.ok || response.status === 204) {
            // If deleted chat was the current one, start new chat
            if (currentChatId == chatId) {
                startNewChat();
            }

            // Reload chat history
            await loadChatHistory();

            displayMessage('✅ Sohbet başarıyla silindi.', 'assistant');
        } else {
            displayMessage('❌ Sohbet silinemedi.', 'assistant');
        }
    } catch (error) {
        console.error('Delete chat error:', error);
        displayMessage('❌ Sohbet silinirken hata oluştu.', 'assistant');
    }
}

function startNewChat() {
    // Stop any ongoing speech
    stopSpeech();

    currentChatId = null;
    chatContext = [];
    chatMessages = [];

    // Clear sessionStorage
    sessionStorage.removeItem('currentChatId');
    sessionStorage.removeItem('chatContext');
    sessionStorage.removeItem('chatMessages');

    messagesContainer.innerHTML = `
        <div class="welcome-screen">
      <div class="welcome-icon">
        <img src="/static/images/fortnite-tmnt.gif"
             alt="Pizza SpongeBob"
             class="spongebob-gif"
             style="width:250px; border-radius:500px; border:3px solid red;">
      </div>
      <h1>Merhaba!</h1>
      <p>Size nasıl yardımcı olabilirim?</p>
    </div>
  `;


    // Remove active state from chat items
    document.querySelectorAll('.chat-item').forEach(item => {
        item.classList.remove('active');
    });
}

// ===== API Functions =====

async function sendMessage(prompt) {
    // Check if user wants to save the last recipe
    const saveRecipeKeywords = ['tarifi kaydet', 'bu tarifi kaydet', 'kaydet', 'save recipe', 'save this recipe'];
    const lowerPrompt = prompt.toLowerCase().trim();

    if (saveRecipeKeywords.some(keyword => lowerPrompt.includes(keyword))) {
        // Find the last assistant message that looks like a recipe
        const assistantMessages = Array.from(document.querySelectorAll('.message.assistant'));

        for (let i = assistantMessages.length - 1; i >= 0; i--) {
            const messageDiv = assistantMessages[i];
            const contentDiv = messageDiv.querySelector('.message-content');
            const text = contentDiv.textContent || contentDiv.innerText;

            // Remove the save button text from the content
            const cleanText = text.replace('★', '').trim();

            if (isRecipeMessage(cleanText)) {
                await saveRecipeFromMessage(cleanText, messageDiv);
                sendBtn.disabled = false;
                userInput.focus();
                return; // Don't send to AI
            }
        }

        // If no recipe found
        displayMessage('❌ Kaydedilecek tarif bulunamadı. Lütfen önce bir tarif isteyin.', 'assistant');
        sendBtn.disabled = false;
        userInput.focus();
        return;
    }

    // Use streaming for logged-in users
    if (accessToken) {
        await sendMessageStream(prompt);
    } else {
        await sendMessageNonStream(prompt);
    }
}

async function sendMessageStream(prompt) {
    const url = `${API_BASE}assistant/chat/stream/`;

    // Create empty assistant message for streaming
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message assistant';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = '';

    messageDiv.appendChild(contentDiv);
    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    try {
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify({
                prompt: prompt,
                context: chatContext,
                ...(currentChatId && { chat_id: currentChatId })
            })
        });

        if (!response.ok) {
            throw new Error('Streaming başlatılamadı');
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullResponse = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value);
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const data = JSON.parse(line.slice(6));

                    if (data.content) {
                        fullResponse += data.content;
                        contentDiv.innerHTML = formatMarkdown(fullResponse);
                        messagesContainer.scrollTop = messagesContainer.scrollHeight;
                    }

                    if (data.done) {
                        chatContext = data.new_context || [];
                        sessionStorage.setItem('chatContext', JSON.stringify(chatContext));

                        // Update chat_id if provided
                        if (data.chat_id) {
                            currentChatId = data.chat_id;
                            sessionStorage.setItem('currentChatId', currentChatId);
                        }

                        // Add save button if it's a recipe
                        if (isRecipeMessage(fullResponse)) {
                            addSaveButton(messageDiv, fullResponse);
                        }

                        // TTS
                        if (accessToken) {
                            speakMessage(fullResponse);
                        }
                    }

                    if (data.error) {
                        throw new Error(data.error);
                    }
                }
            }
        }

    } catch (error) {
        console.error('Streaming Error:', error);
        contentDiv.innerHTML = formatMarkdown(`❌ Hata: ${error.message}`);
    } finally {
        sendBtn.disabled = false;
        userInput.focus();
    }
}

async function sendMessageNonStream(prompt) {
    const url = `${API_BASE}assistant/chat/anonymous/`;

    try {
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                prompt: prompt,
                context: chatContext
            })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || errorData.error || 'Unknown error');
        }

        const data = await response.json();
        chatContext = data.new_context || [];
        sessionStorage.setItem('chatContext', JSON.stringify(chatContext));

        displayMessage(data.response, 'assistant');

    } catch (error) {
        console.error('Chat Error:', error);
        displayMessage(`❌ Hata: ${error.message}`, 'assistant');
    } finally {
        sendBtn.disabled = false;
        userInput.focus();
    }
}

async function handleLogin() {
    const username = document.getElementById('login-username').value.trim();
    const password = document.getElementById('login-password').value.trim();

    if (!username || !password) {
        alert('Lütfen kullanıcı adı ve şifre girin!');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}token/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });

        const data = await response.json();

        if (response.ok) {
            accessToken = data.access;
            sessionStorage.setItem('accessToken', accessToken);
            sessionStorage.setItem('username', username);

            authModal.classList.remove('active');
            updateAuthStatus();

            // Trigger custom event for immediate updates
            window.dispatchEvent(new CustomEvent('authChanged'));

            // Start new chat (clean slate)
            startNewChat();

            // Load chat history after a short delay
            setTimeout(() => {
                loadChatHistory();
            }, 200);

            document.getElementById('login-username').value = '';
            document.getElementById('login-password').value = '';
        } else {
            alert(`Giriş Başarısız: ${data.detail || JSON.stringify(data)}`);
        }

    } catch (error) {
        console.error('Login Error:', error);
        alert('Giriş işlemi başarısız oldu.');
    }
}

async function handleRegister() {
    const username = document.getElementById('register-username').value.trim();
    const email = document.getElementById('register-email').value.trim();
    const password = document.getElementById('register-password').value.trim();
    const passwordConfirm = document.getElementById('register-password-confirm').value.trim();

    if (!username || !email || !password || !passwordConfirm) {
        alert('Lütfen tüm alanları doldurun!');
        return;
    }

    if (password !== passwordConfirm) {
        alert('Şifreler eşleşmiyor!');
        return;
    }

    if (password.length < 6) {
        alert('Şifre en az 6 karakter olmalıdır!');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}assistant/auth/register/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, email, password })
        });

        const data = await response.json().catch(() => ({ error: 'Bilinmeyen sunucu yanıtı' }));

        if (response.ok) {
            alert(data.message || 'Kayıt başarılı! Şimdi giriş yapabilirsiniz.');

            // Switch to login form
            registerForm.classList.remove('active');
            loginForm.classList.add('active');
            authModalTitle.textContent = 'Giriş Yap';

            // Clear register form
            document.getElementById('register-username').value = '';
            document.getElementById('register-email').value = '';
            document.getElementById('register-password').value = '';
            document.getElementById('register-password-confirm').value = '';

            displayMessage('✅ Kayıt başarılı! Şimdi giriş yapabilirsiniz.', 'assistant');
        } else {
            const errorMessage = data.error || data.detail || JSON.stringify(data) || 'Kayıt başarısız.';
            alert('Kayıt başarısız: ' + errorMessage);
        }
    } catch (error) {
        console.error('Register Error:', error);
        alert('Kayıt işlemi başarısız oldu. Lütfen tekrar deneyin.');
    }
}

function handleLogout() {
    accessToken = '';
    sessionStorage.removeItem('accessToken');
    sessionStorage.removeItem('username');
    sessionStorage.removeItem('chatContext');
    sessionStorage.removeItem('currentChatId');
    sessionStorage.removeItem('chatMessages');

    chatContext = [];
    currentChatId = null;
    chatMessages = [];

    updateAuthStatus();
    startNewChat();
    displayMessage('Çıkış yapıldı. Misafir modunda devam ediyorsunuz.', 'assistant');
}

// ===== Voice Functions =====

function checkSilence() {
    if (!isRecording || !analyser) return;

    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteFrequencyData(dataArray);

    const sum = dataArray.reduce((a, b) => a + b, 0);
    const average = sum / bufferLength;
    const currentVolume = 20 * (Math.log(average / 128) / Math.log(10));

    if (currentVolume < VAD_SILENCE_THRESHOLD) {
        if (!silenceTimeout) {
            silenceTimeout = setTimeout(() => {
                if (isRecording) {
                    stopRecording();
                    displayMessage('Sessizlik algılandı, kayıt durduruluyor...', 'assistant');
                }
            }, VAD_SILENCE_DURATION);
        }
    } else {
        clearTimeout(silenceTimeout);
        silenceTimeout = null;
    }

    requestAnimationFrame(checkSilence);
}

async function startRecording() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

        audioContext = new (window.AudioContext || window.webkitAudioContext)();
        analyser = audioContext.createAnalyser();
        const microphone = audioContext.createMediaStreamSource(stream);

        analyser.fftSize = 256;
        microphone.connect(analyser);

        mediaRecorder = new MediaRecorder(stream, {
            mimeType: 'audio/webm; codecs=opus'
        });
        audioChunks = [];

        mediaRecorder.ondataavailable = event => {
            audioChunks.push(event.data);
        };

        mediaRecorder.onstop = () => {
            stream.getTracks().forEach(track => track.stop());
            const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
            transcribeAndSend(audioBlob);
        };

        mediaRecorder.start();
        isRecording = true;
        micBtn.classList.add('recording');
        displayMessage('🎙️ Kayıt başladı... Konuşmaya başlayın.', 'assistant');

        checkSilence();

    } catch (error) {
        console.error('Recording Error:', error);
        displayMessage('❌ Mikrofon erişimi reddedildi.', 'assistant');
    }
}

function stopRecording() {
    if (!isRecording) return;

    clearTimeout(silenceTimeout);
    silenceTimeout = null;

    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }

    if (audioContext) {
        audioContext.close();
        audioContext = null;
    }

    isRecording = false;
    micBtn.classList.remove('recording');
}

async function transcribeAndSend(audioBlob) {
    displayMessage('🎤 Ses kaydınız işleniyor...', 'assistant');

    try {
        const formData = new FormData();
        formData.append('audio', audioBlob, 'recording.webm');

        const response = await fetch(`${API_BASE}assistant/audio-to-text/`, {
            method: 'POST',
            headers: {
                ...(accessToken && { 'Authorization': `Bearer ${accessToken}` })
            },
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || errorData.detail || 'STT Error');
        }

        const data = await response.json();
        const transcribedText = data.transcribed_text;

        displayMessage(transcribedText, 'user');
        sendMessage(transcribedText);

    } catch (error) {
        console.error('STT Error:', error);
        displayMessage(`❌ Ses işlenemedi: ${error.message}`, 'assistant');
    } finally {
        sendBtn.disabled = false;
    }
}

async function speakResponse(text) {
    if (!accessToken) return;

    try {
        const response = await fetch(`${API_BASE}assistant/text-to-audio/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${accessToken}`
            },
            body: JSON.stringify({ text: text })
        });

        if (response.ok) {
            const audioBlob = await response.blob();
            const audioUrl = URL.createObjectURL(audioBlob);
            const audio = new Audio(audioUrl);
            audio.play();
        }
    } catch (error) {
        console.error('TTS Error:', error);
    }
}

// ===== Management Panel Functions =====

async function fetchManagementData(endpoint) {
    const token = getAuthToken();

    if (!token) {
        openManagementPanel('Giriş Gerekli', `
            <div class="empty-state">
                <i class="fas fa-lock"></i>
                <p>Bu bilgilere erişmek için giriş yapmanız gerekiyor.</p>
            </div>
        `);
        return;
    }

    try {
        openManagementPanel('Yükleniyor...', `
            <div class="loading-state">
                <i class="fas fa-spinner"></i>
                <p>Veriler yükleniyor...</p>
            </div>
        `);

        const response = await fetch(`${API_BASE}assistant/${endpoint}/`, {
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });

        if (!response.ok) {
            if (response.status === 401) {
                sessionStorage.removeItem('accessToken');
                sessionStorage.removeItem('username');
                throw new Error('Oturum süreniz dolmuş. Lütfen tekrar giriş yapın.');
            }
            const errorData = await response.json();
            throw new Error(errorData.detail || response.statusText);
        }

        const data = await response.json();
        renderManagementData(data, endpoint);

    } catch (error) {
        openManagementPanel('Hata', `
            <div class="error-state">
                <i class="fas fa-exclamation-circle"></i>
                <p>Veri yüklenemedi</p>
                <small>${error.message}</small>
            </div>
        `);
    }
}

function renderManagementData(data, endpoint) {
    let title = '';
    let content = '';

    if (endpoint === 'restrictions') {
        title = 'Kısıtlamalarım';

        // Search box
        content = `
            <div class="search-container">
                <input type="text" id="restrictions-search" placeholder="Kısıtlamalarda ara..." class="search-input">
                <i class="fas fa-search search-icon"></i>
            </div>
        `;

        // Add restriction form (moved to top)
        content += `
            <div class="add-form">
                <h5>Yeni Kısıtlama Ekle</h5>
                <input type="text" id="new-restriction-input" placeholder="Malzeme adı..." />
                <div class="form-check">
                    <input type="checkbox" id="is-allergy-check" />
                    <label for="is-allergy-check">Alerji mi?</label>
                </div>
                <button class="add-btn" onclick="addRestriction()">
                    <i class="fas fa-plus"></i> Ekle
                </button>
            </div>
        `;

        if (!data || data.length === 0) {
            content += `
                <div class="empty-state">
                    <i class="fas fa-info-circle"></i>
                    <p>Kayıtlı kısıtlamanız yok.</p>
                </div>
            `;
        } else {
            // Bulk actions header
            content += `
                <div class="bulk-actions-header">
                    <div class="items-list-title">Kayıtlı Kısıtlamalar</div>
                    <div class="bulk-actions-buttons">
                        <button class="bulk-btn select-all-btn" onclick="selectAllRestrictions()">
                            <i class="fas fa-check-square"></i> Tümünü Seç
                        </button>
                        <button class="bulk-btn delete-selected-btn disabled" id="delete-selected-btn" onclick="deleteSelectedRestrictions()">
                            <i class="fas fa-trash"></i> Seçilenleri Sil
                        </button>
                    </div>
                </div>
            `;

            // Sort: active first, then inactive
            const sortedData = data.sort((a, b) => {
                if (a.is_active === b.is_active) return 0;
                return a.is_active ? -1 : 1;
            });

            content += '<div class="items-list" id="restrictions-list">';
            sortedData.forEach(item => {
                const type = item.is_allergy ? 'Alerji' : 'Sevmediği';
                const badgeClass = item.is_allergy ? 'badge-danger' : 'badge-warning';
                const statusClass = item.is_active ? 'active' : 'inactive';
                const statusText = item.is_active ? 'Aktif' : 'Pasif';

                content += `
                    <div class="list-item ${statusClass}" data-name="${item.ingredient_name.toLowerCase()}" data-id="${item.id}">
                        <input type="checkbox" class="item-checkbox" data-id="${item.id}" onchange="updateBulkActions()">
                        <div class="item-info">
                            <i class="fas ${item.is_allergy ? 'fa-exclamation-triangle' : 'fa-times-circle'}"></i>
                            <span class="item-name">${item.ingredient_name}</span>
                            <span class="item-badge ${badgeClass}">${type}</span>
                            <span class="item-status ${statusClass}">${statusText}</span>
                        </div>
                        <div class="item-menu">
                            <button class="menu-toggle-btn" onclick="toggleItemMenu(event, ${item.id})">
                                <i class="fas fa-ellipsis-v"></i>
                            </button>
                            <div class="item-menu-dropdown" id="menu-${item.id}">
                                <button onclick="toggleRestriction(${item.id}, ${item.is_active})">
                                    <i class="fas fa-${item.is_active ? 'pause' : 'play'}-circle"></i>
                                    ${item.is_active ? 'Pasifleştir' : 'Aktifleştir'}
                                </button>
                                <button onclick="removeRestriction(${item.id})" class="danger">
                                    <i class="fas fa-trash"></i> Sil
                                </button>
                            </div>
                        </div>
                    </div>
                `;
            });
            content += '</div>';
        }

    } else if (endpoint === 'saved-recipes') {
        title = 'Kaydedilen Tarifler';

        // Search box
        content = `
            <div class="search-container">
                <input type="text" id="recipes-search" placeholder="Tariflerde ara..." class="search-input">
                <i class="fas fa-search search-icon"></i>
            </div>
        `;

        // Add recipe form (moved to top)
        content += `
            <div class="add-form">
                <h5>Yeni Tarif Ekle</h5>
                <input type="text" id="new-recipe-title" placeholder="Tarif başlığı..." />
                <textarea id="new-recipe-content" placeholder="Tarif içeriği (malzemeler, adımlar...)..." rows="6"></textarea>
                <button class="add-btn" onclick="addRecipe()">
                    <i class="fas fa-plus"></i> Tarif Ekle
                </button>
            </div>
        `;

        if (!data || data.length === 0) {
            content += `
                <div class="empty-state">
                    <i class="fas fa-info-circle"></i>
                    <p>Kayıtlı tarifiniz yok.</p>
                </div>
            `;
        } else {
            content += '<div class="items-list-title">Kayıtlı Tarifler</div>';
            content += '<div class="items-list" id="recipes-list">';
            data.forEach(item => {
                const date = new Date(item.date_saved).toLocaleDateString('tr-TR');
                content += `
                    <div class="list-item" data-name="${item.title.toLowerCase()}">
                        <div class="item-info">
                            <i class="fas fa-book"></i>
                            <div>
                                <div class="item-name">${item.title}</div>
                                <small style="color: var(--text-muted);">${date}</small>
                            </div>
                        </div>
                        <div class="item-actions">
                            <button class="view-btn" onclick="viewRecipe(${item.id})" title="Görüntüle">
                                <i class="fas fa-eye"></i>
                            </button>
                            <button class="remove-btn" onclick="removeRecipe(${item.id})" title="Sil">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    </div>
                `;
            });
            content += '</div>';
        }
    }

    openManagementPanel(title, content);

    // Add search functionality after rendering
    setTimeout(() => {
        if (endpoint === 'restrictions') {
            const searchInput = document.getElementById('restrictions-search');
            if (searchInput) {
                searchInput.addEventListener('input', (e) => {
                    filterListItems('restrictions-list', e.target.value);
                });
            }
        } else if (endpoint === 'saved-recipes') {
            const searchInput = document.getElementById('recipes-search');
            if (searchInput) {
                searchInput.addEventListener('input', (e) => {
                    filterListItems('recipes-list', e.target.value);
                });
            }
        }
    }, 100);
}

function filterListItems(listId, searchTerm) {
    const list = document.getElementById(listId);
    if (!list) return;

    const items = list.querySelectorAll('.list-item');
    items.forEach(item => {
        const name = item.dataset.name || '';
        if (name.includes(searchTerm.toLowerCase())) {
            item.style.display = 'flex';
        } else {
            item.style.display = 'none';
        }
    });
}

// Global functions for management actions
window.addRestriction = async function () {
    const input = document.getElementById('new-restriction-input');
    const isAllergyCheck = document.getElementById('is-allergy-check');
    const token = getAuthToken();

    const ingredientName = input.value.trim();

    if (!ingredientName) {
        alert('Lütfen bir malzeme adı girin.');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}assistant/restrictions/`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                ingredient_name: ingredientName,
                is_allergy: isAllergyCheck.checked
            })
        });

        if (response.ok) {
            input.value = '';
            isAllergyCheck.checked = false;
            showPanelNotification('✅ Kısıtlama başarıyla eklendi.', 'success');
            fetchManagementData('restrictions');
        } else {
            const errorData = await response.json();
            showPanelNotification(`❌ Ekleme başarısız: ${errorData.detail || 'Bilinmeyen hata'}`, 'error');
        }
    } catch (error) {
        console.error('Add restriction error:', error);
        showPanelNotification('❌ Bir hata oluştu.', 'error');
    }
};

window.removeRestriction = async function (restrictionId) {
    if (!confirm("Bu kısıtlamayı kalıcı olarak kaldırmak istediğinizden emin misiniz?")) {
        return;
    }

    const token = getAuthToken();

    try {
        const response = await fetch(`${API_BASE}assistant/restrictions/${restrictionId}/`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${token}` }
        });

        if (response.status === 204 || response.ok) {
            showPanelNotification('✅ Kısıtlama başarıyla kaldırıldı.', 'success');
            fetchManagementData('restrictions');
        } else {
            showPanelNotification('❌ Kaldırma işlemi başarısız oldu.', 'error');
        }
    } catch (error) {
        console.error('Remove restriction error:', error);
        showPanelNotification('❌ Bir hata oluştu.', 'error');
    }
};

window.updateBulkActions = function () {
    const checkboxes = document.querySelectorAll('.item-checkbox');
    const checkedCount = Array.from(checkboxes).filter(cb => cb.checked).length;
    const deleteBtn = document.getElementById('delete-selected-btn');

    if (deleteBtn) {
        if (checkedCount > 0) {
            deleteBtn.classList.remove('disabled');
            deleteBtn.disabled = false;
        } else {
            deleteBtn.classList.add('disabled');
            deleteBtn.disabled = true;
        }
    }
};

window.selectAllRestrictions = function () {
    const checkboxes = document.querySelectorAll('.item-checkbox');
    const allChecked = Array.from(checkboxes).every(cb => cb.checked);

    // Toggle: If all checked, uncheck all. Otherwise, check all.
    checkboxes.forEach(cb => {
        cb.checked = !allChecked;
    });

    updateBulkActions();
};

window.toggleItemMenu = function (event, itemId) {
    event.stopPropagation();

    // Close all other menus
    document.querySelectorAll('.item-menu-dropdown').forEach(menu => {
        if (menu.id !== `menu-${itemId}`) {
            menu.classList.remove('show');
        }
    });

    // Toggle current menu
    const menu = document.getElementById(`menu-${itemId}`);
    if (menu) {
        menu.classList.toggle('show');
    }
};

window.toggleRestriction = async function (restrictionId, isActive) {
    const token = getAuthToken();

    try {
        const response = await fetch(`${API_BASE}assistant/restrictions/${restrictionId}/toggle/`, {
            method: 'PATCH',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });

        if (response.ok) {
            const data = await response.json();
            const action = data.is_active ? 'aktifleştirildi' : 'pasifleştirildi';
            showPanelNotification(`✅ Kısıtlama ${action}.`, 'success');
            fetchManagementData('restrictions');
        } else {
            showPanelNotification('❌ İşlem başarısız oldu.', 'error');
        }
    } catch (error) {
        console.error('Toggle restriction error:', error);
        showPanelNotification('❌ Bir hata oluştu.', 'error');
    }
};

function showPanelNotification(message, type = 'success') {
    // Remove existing notification
    const existingNotification = document.querySelector('.panel-notification');
    if (existingNotification) {
        existingNotification.remove();
    }

    // Create notification
    const notification = document.createElement('div');
    notification.className = `panel-notification ${type}`;
    notification.textContent = message;

    // Insert at top of panel content
    const panelContent = document.getElementById('panel-content');
    if (panelContent) {
        panelContent.insertBefore(notification, panelContent.firstChild);

        // Auto remove after 3 seconds
        setTimeout(() => {
            notification.classList.add('fade-out');
            setTimeout(() => notification.remove(), 300);
        }, 3000);
    }
}

// Close menus when clicking outside
document.addEventListener('click', function (event) {
    if (!event.target.closest('.item-menu')) {
        document.querySelectorAll('.item-menu-dropdown').forEach(menu => {
            menu.classList.remove('show');
        });
    }
});

window.deleteSelectedRestrictions = async function () {
    const checkboxes = document.querySelectorAll('.item-checkbox:checked');
    const selectedIds = Array.from(checkboxes).map(cb => cb.dataset.id);

    if (selectedIds.length === 0) {
        displayMessage('❌ Lütfen silmek istediğiniz kısıtlamaları seçin.', 'assistant');
        return;
    }

    if (!confirm(`${selectedIds.length} kısıtlamayı silmek istediğinizden emin misiniz?`)) {
        return;
    }

    const token = getAuthToken();
    let successCount = 0;
    let errorCount = 0;

    for (const id of selectedIds) {
        try {
            const response = await fetch(`${API_BASE}assistant/restrictions/${id}/`, {
                method: 'DELETE',
                headers: { 'Authorization': `Bearer ${token}` }
            });

            if (response.status === 204 || response.ok) {
                successCount++;
            } else {
                errorCount++;
            }
        } catch (error) {
            console.error('Delete error:', error);
            errorCount++;
        }
    }

    const message = errorCount > 0
        ? `✅ ${successCount} kısıtlama silindi. ❌ ${errorCount} hata oluştu.`
        : `✅ ${successCount} kısıtlama başarıyla silindi.`;

    showPanelNotification(message, errorCount > 0 ? 'error' : 'success');
    fetchManagementData('restrictions');
};

window.addRecipe = async function () {
    const titleInput = document.getElementById('new-recipe-title');
    const contentInput = document.getElementById('new-recipe-content');
    const token = getAuthToken();

    const title = titleInput.value.trim();
    const content = contentInput.value.trim();

    if (!title || !content) {
        alert('Lütfen tarif başlığı ve içeriği girin.');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}assistant/saved-recipes/`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                title: title,
                recipe_content: content
            })
        });

        if (response.ok) {
            titleInput.value = '';
            contentInput.value = '';
            alert('Tarif başarıyla eklendi.');
            fetchManagementData('saved-recipes');
        } else {
            const errorData = await response.json();
            alert(`Ekleme başarısız: ${errorData.detail || 'Bilinmeyen hata'}`);
        }
    } catch (error) {
        console.error('Add recipe error:', error);
        alert('Bir hata oluştu.');
    }
};

window.removeRecipe = async function (recipeId) {
    if (!confirm("Bu tarifi kalıcı olarak silmek istediğinizden emin misiniz?")) {
        return;
    }

    const token = getAuthToken();

    try {
        const response = await fetch(`${API_BASE}assistant/saved-recipes/${recipeId}/`, {
            method: 'DELETE',
            headers: { 'Authorization': `Bearer ${token}` }
        });

        if (response.status === 204 || response.ok) {
            alert('Tarif başarıyla silindi.');
            fetchManagementData('saved-recipes');
        } else {
            alert('Silme işlemi başarısız oldu.');
        }
    } catch (error) {
        console.error('Remove recipe error:', error);
        alert('Bir hata oluştu.');
    }
};

async function saveRecipeFromMessage(recipeText, messageDiv) {
    if (!accessToken) {
        alert('Tarif kaydetmek için giriş yapmalısınız.');
        return;
    }

    // Extract title from first line or first 50 characters
    const lines = recipeText.split('\n');
    let title = lines[0].substring(0, 50);

    // Clean up title (remove markdown, special chars)
    title = title.replace(/[#*_]/g, '').trim();
    if (title.length === 0) {
        title = 'Kaydedilen Tarif';
    }

    try {
        const response = await fetch(`${API_BASE}assistant/saved-recipes/`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${accessToken}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                title: title,
                recipe_content: recipeText
            })
        });

        if (response.ok) {
            // Change button to saved state
            const saveBtn = messageDiv.querySelector('.save-recipe-btn');
            if (saveBtn) {
                saveBtn.classList.add('saved');
                saveBtn.innerHTML = '<i class="fas fa-check"></i>';
                saveBtn.title = 'Kaydedildi';
                saveBtn.onclick = null; // Disable further clicks
            }

            displayMessage('✅ Tarif başarıyla kaydedildi!', 'assistant');
        } else {
            const errorData = await response.json();
            displayMessage(`❌ Tarif kaydedilemedi: ${errorData.detail || 'Bilinmeyen hata'}`, 'assistant');
        }
    } catch (error) {
        console.error('Save recipe error:', error);
        displayMessage('❌ Tarif kaydedilirken bir hata oluştu.', 'assistant');
    }
}

window.viewRecipe = async function (recipeId) {
    const token = getAuthToken();

    try {
        const response = await fetch(`${API_BASE}assistant/saved-recipes/${recipeId}/`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });

        if (response.ok) {
            const recipe = await response.json();
            const content = recipe.recipe_content;

            // Build notes list HTML
            const notes = Array.isArray(recipe.user_notes) ? recipe.user_notes : [];
            let notesListHTML = '';

            if (notes.length > 0) {
                notesListHTML = '<div class="notes-list">';
                notes.forEach((note, index) => {
                    const noteDate = new Date(note.date).toLocaleDateString('tr-TR', {
                        day: 'numeric',
                        month: 'short',
                        year: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit'
                    });
                    notesListHTML += `
                        <div class="note-item" data-note-index="${index}">
                            <div class="note-content">
                                <div class="note-text">${note.text}</div>
                                <div class="note-date">${noteDate}</div>
                            </div>
                            <button class="delete-note-btn" onclick="window.deleteRecipeNote(${recipeId}, ${index}, event)" title="Notu Sil">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    `;
                });
                notesListHTML += '</div>';
            }

            // Show recipe in panel
            const recipeContent = `
                <div class="recipe-view">
                    <div class="recipe-header">
                        <h3>${recipe.title}</h3>
                        <div class="recipe-date">
                            <i class="fas fa-calendar"></i>
                            ${new Date(recipe.date_saved).toLocaleDateString('tr-TR', {
                year: 'numeric',
                month: 'long',
                day: 'numeric'
            })}
                        </div>
                    </div>
                    
                    <div class="recipe-section">
                        <div class="recipe-content">
                            ${content.replace(/\n/g, '<br>')}
                        </div>
                    </div>
                    
                    <div class="recipe-section notes-section">
                        <h4><i class="fas fa-sticky-note"></i> Notlarım</h4>
                        ${notesListHTML}
                        <div class="add-note-form">
                            <textarea id="recipe-notes" class="recipe-notes-input" placeholder="Yeni not ekle..." rows="3"></textarea>
                            <button class="save-notes-btn" onclick="window.addRecipeNote(${recipeId}, event)">
                                <i class="fas fa-plus"></i> Not Ekle
                            </button>
                        </div>
                    </div>
                    
                    <div class="recipe-actions">
                        <button class="modal-btn secondary-btn" onclick="fetchManagementData('saved-recipes')">
                            <i class="fas fa-arrow-left"></i> Geri Dön
                        </button>
                        <button class="modal-btn danger-btn" onclick="removeRecipe(${recipeId})">
                            <i class="fas fa-trash"></i> Tarifi Sil
                        </button>
                    </div>
                </div>
            `;

            openManagementPanel('Tarif Detayı', recipeContent);
        } else {
            alert('Tarif yüklenemedi.');
        }
    } catch (error) {
        console.error('View recipe error:', error);
        alert('Bir hata oluştu.');
    }
};

window.addRecipeNote = async function (recipeId, event) {
    const token = getAuthToken();

    if (!token) {
        showNotification('Lütfen giriş yapın.', 'error');
        return;
    }

    const notesInput = document.getElementById('recipe-notes');
    if (!notesInput) {
        showNotification('Not alanı bulunamadı.', 'error');
        return;
    }

    const noteText = notesInput.value.trim();

    if (!noteText) {
        showNotification('Lütfen bir not yazın.', 'error');
        return;
    }

    // Disable button during save
    const saveBtn = event ? event.target : document.querySelector('.save-notes-btn');
    const originalText = saveBtn.innerHTML;
    saveBtn.disabled = true;
    saveBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Ekleniyor...';

    try {
        const response = await fetch(`${API_BASE}assistant/saved-recipes/${recipeId}/add-note/`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ note: noteText })
        });

        if (response.ok) {
            const data = await response.json();
            showNotification('Not başarıyla eklendi! 📝', 'success');

            // Clear input
            notesInput.value = '';

            // Reset button
            saveBtn.innerHTML = originalText;
            saveBtn.disabled = false;

            // Add note to list dynamically
            const notesList = document.querySelector('.notes-list');
            const notes = data.user_notes || [];
            const lastNote = notes[notes.length - 1];

            if (lastNote) {
                const noteDate = new Date(lastNote.date).toLocaleDateString('tr-TR', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit'
                });

                const noteHTML = `
                    <div class="note-item note-item-new" data-note-index="${notes.length - 1}" style="opacity: 0; transform: translateY(-10px);">
                        <div class="note-content">
                            <div class="note-text">${lastNote.text}</div>
                            <div class="note-date">${noteDate}</div>
                        </div>
                        <button class="delete-note-btn" onclick="window.deleteRecipeNote(${recipeId}, ${notes.length - 1}, event)" title="Notu Sil">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                `;

                if (notesList) {
                    notesList.insertAdjacentHTML('beforeend', noteHTML);
                } else {
                    // Create notes list if it doesn't exist
                    const notesSection = document.querySelector('.notes-section');
                    const newList = document.createElement('div');
                    newList.className = 'notes-list';
                    newList.innerHTML = noteHTML;
                    notesSection.insertBefore(newList, document.querySelector('.add-note-form'));
                }

                // Animate new note
                setTimeout(() => {
                    const newNoteItem = document.querySelector('.note-item-new');
                    if (newNoteItem) {
                        newNoteItem.style.opacity = '1';
                        newNoteItem.style.transform = 'translateY(0)';
                        newNoteItem.classList.remove('note-item-new');
                    }
                }, 50);
            }
        } else {
            const errorData = await response.json();
            showNotification(errorData.error || 'Not eklenemedi.', 'error');
            saveBtn.innerHTML = originalText;
            saveBtn.disabled = false;
        }
    } catch (error) {
        console.error('Add note error:', error);
        showNotification('Bir hata oluştu.', 'error');
        saveBtn.innerHTML = originalText;
        saveBtn.disabled = false;
    }
};

window.deleteRecipeNote = async function (recipeId, noteIndex, event) {
    const token = getAuthToken();

    if (!token) {
        showNotification('Lütfen giriş yapın.', 'error');
        return;
    }

    if (!confirm('Bu notu silmek istediğinizden emin misiniz?')) {
        return;
    }

    const deleteBtn = event ? event.target.closest('.delete-note-btn') : null;
    if (deleteBtn) {
        deleteBtn.disabled = true;
        deleteBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
    }

    try {
        const response = await fetch(`${API_BASE}assistant/saved-recipes/${recipeId}/delete-note/`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ note_index: noteIndex })
        });

        if (response.ok) {
            showNotification('Not silindi.', 'success');

            // Remove note from DOM with animation
            const noteItem = document.querySelector(`.note-item[data-note-index="${noteIndex}"]`);
            if (noteItem) {
                noteItem.style.opacity = '0';
                noteItem.style.transform = 'translateX(-20px)';
                setTimeout(() => {
                    noteItem.remove();

                    // Update remaining note indices after removal
                    const notesList = document.querySelector('.notes-list');
                    if (notesList) {
                        const remainingNotes = notesList.querySelectorAll('.note-item');
                        remainingNotes.forEach((note, index) => {
                            note.setAttribute('data-note-index', index);
                            const deleteBtn = note.querySelector('.delete-note-btn');
                            if (deleteBtn) {
                                deleteBtn.setAttribute('onclick', `window.deleteRecipeNote(${recipeId}, ${index}, event)`);
                            }
                        });

                        // Check if notes list is empty
                        if (remainingNotes.length === 0) {
                            notesList.remove();
                        }
                    }
                }, 300);
            }
        } else {
            const errorData = await response.json();
            showNotification(errorData.error || 'Not silinemedi.', 'error');
            if (deleteBtn) {
                deleteBtn.disabled = false;
                deleteBtn.innerHTML = '<i class="fas fa-trash"></i>';
            }
        }
    } catch (error) {
        console.error('Delete note error:', error);
        showNotification('Bir hata oluştu.', 'error');
        if (deleteBtn) {
            deleteBtn.disabled = false;
            deleteBtn.innerHTML = '<i class="fas fa-trash"></i>';
        }
    }
};

// ===== Event Listeners =====

// Sidebar
sidebarToggle.addEventListener('click', toggleSidebar);
sidebarOverlay.addEventListener('click', closeSidebar);
newChatBtn.addEventListener('click', startNewChat);

// Management Panel
closePanelBtn.addEventListener('click', closeManagementPanel);

// Menu Items
menuItems.forEach(item => {
    item.addEventListener('click', (e) => {
        const target = e.currentTarget.getAttribute('data-target');
        fetchManagementData(target);
    });
});

// Chat
sendBtn.addEventListener('click', () => {
    const prompt = userInput.value.trim();
    if (!prompt) return;

    displayMessage(prompt, 'user');
    userInput.value = '';
    autoResize();
    sendBtn.disabled = true;

    sendMessage(prompt);
});

userInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendBtn.click();
    }
});

userInput.addEventListener('input', autoResize);

// Voice
micBtn.addEventListener('click', () => {
    if (!accessToken) {
        displayMessage('⚠️ Sesli komut için lütfen giriş yapın.', 'assistant');
        return;
    }

    if (isRecording) {
        stopRecording();
        displayMessage('Kayıt manuel olarak durduruldu.', 'assistant');
    } else {
        startRecording();
    }
});

// Auth
authBtn.addEventListener('click', () => {
    if (accessToken) {
        if (confirm('Çıkış yapmak istediğinize emin misiniz?')) {
            handleLogout();
        }
    } else {
        authModal.classList.add('active');
        setTimeout(() => {
            if (usernameInput) {
                usernameInput.focus();
            }
        }, 100);
    }
});

closeModal.addEventListener('click', () => {
    authModal.classList.remove('active');
});

authModal.addEventListener('click', (e) => {
    if (e.target === authModal) {
        authModal.classList.remove('active');
    }
});

loginBtn.addEventListener('click', handleLogin);

// Form switching
showRegisterBtn.addEventListener('click', () => {
    loginForm.classList.remove('active');
    registerForm.classList.add('active');
    authModalTitle.textContent = 'Kayıt Ol';
});

showLoginBtn.addEventListener('click', () => {
    registerForm.classList.remove('active');
    loginForm.classList.add('active');
    authModalTitle.textContent = 'Giriş Yap';
});

// Enter key handlers
document.getElementById('login-password').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        loginBtn.click();
    }
});

document.getElementById('register-password-confirm').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        document.getElementById('register-submit-btn').click();
    }
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        if (managementPanel.classList.contains('open')) {
            closeManagementPanel();
        } else if (sidebar.classList.contains('open') && window.innerWidth <= 1024) {
            closeSidebar();
        }
    }
});

// ===== Initialization =====
window.addEventListener('load', async () => {
    // Stop any ongoing speech from previous session
    stopSpeech();

    updateAuthStatus();

    // Restore current chat if exists
    if (accessToken && currentChatId) {
        console.log('Restoring chat:', currentChatId);
        await loadChat(currentChatId);
    } else if (chatMessages.length > 0) {
        // Restore messages from session storage if no chat ID but messages exist
        chatMessages.forEach(msg => {
            displayMessage(msg.text, msg.sender, false);
        });
    }

    userInput.focus();

    // Auto-open sidebar on desktop
    if (window.innerWidth > 1024) {
        sidebar.classList.add('open');
    }

    console.log('Modern Chat Interface loaded!');
});

// Stop speech when page is about to unload
window.addEventListener('beforeunload', () => {
    stopSpeech();
});

// Stop speech when page visibility changes (tab switch)
document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
        stopSpeech();
    }
});

// Handle window resize
window.addEventListener('resize', () => {
    if (window.innerWidth > 1024) {
        sidebar.classList.add('open');
        sidebarOverlay.classList.remove('active');
    } else {
        if (!sidebarOverlay.classList.contains('active')) {
            sidebar.classList.remove('open');
        }
    }
});

// Listen for auth changes
window.addEventListener('storage', (e) => {
    if (e.key === 'accessToken') {
        accessToken = e.newValue || '';
        updateAuthStatus();
    }
});

// Custom event for immediate auth updates
window.addEventListener('authChanged', () => {
    updateAuthStatus();
});
/*document.getElementById("register-btn").addEventListener("click", async () => {
  const username = document.getElementById("username").value.trim();
  const password = document.getElementById("password").value.trim();

  if (!username || !password) {
    alert("Lütfen kullanıcı adı ve şifre girin.");
    return;
  }

  try {
    const response = await fetch("/auth/register/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ username, password }),
    });

    const data = await response.json();

    if (response.ok) {
      alert(data.message);
      document.getElementById("username").value = "";
      document.getElementById("password").value = "";
    } else {
      alert(data.error || "Kayıt sırasında bir hata oluştu.");
    }
  } catch (error) {
    console.error("Kayıt hatası:", error);
    alert("Sunucu hatası oluştu.");
  }
});*/
// Register button handler
document.getElementById('register-btn').addEventListener('click', handleRegister);


// ===== User Profile & Dropdown Logic =====
document.addEventListener('DOMContentLoaded', () => {
    console.log('Initializing Profile Menu Logic...');

    const userProfileTrigger = document.getElementById('user-profile-trigger');
    const userDropdown = document.getElementById('user-dropdown');
    const settingsBtn = document.getElementById('settings-btn');
    const helpBtn = document.getElementById('help-btn');
    const logoutBtn = document.getElementById('logout-btn');
    const settingsModal = document.getElementById('settings-modal');
    const helpModal = document.getElementById('help-modal');
    const closeSettingsBtn = document.getElementById('close-settings');
    const closeHelpBtn = document.getElementById('close-help');

    if (userProfileTrigger) {
        console.log('User profile trigger found');
        userProfileTrigger.addEventListener('click', (e) => {
            console.log('Profile clicked');
            e.stopPropagation();
            if (!accessToken) {
                // Guest users should not see dropdown
                console.log('Guest user - dropdown hidden');
                return;
            }
            userDropdown.classList.toggle('show');
            console.log('Dropdown classes:', userDropdown.classList);
        });
    } else {
        console.error('User profile trigger NOT found');
    }

    // Close Dropdown when clicking outside
    document.addEventListener('click', (e) => {
        if (userDropdown && userDropdown.classList.contains('show')) {
            if (!userProfileTrigger.contains(e.target)) {
                userDropdown.classList.remove('show');
            }
        }
    });

    // Settings Modal
    if (settingsBtn) {
        settingsBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            userDropdown.classList.remove('show');
            settingsModal.classList.add('active');
        });
    }

    if (closeSettingsBtn) {
        closeSettingsBtn.addEventListener('click', () => {
            settingsModal.classList.remove('active');
        });
    }

    if (settingsModal) {
        settingsModal.addEventListener('click', (e) => {
            if (e.target === settingsModal) {
                settingsModal.classList.remove('active');
            }
        });
    }

    // Help Modal
    if (helpBtn) {
        helpBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            userDropdown.classList.remove('show');
            helpModal.classList.add('active');
        });
    }

    if (closeHelpBtn) {
        closeHelpBtn.addEventListener('click', () => {
            helpModal.classList.remove('active');
        });
    }

    if (helpModal) {
        helpModal.addEventListener('click', (e) => {
            if (e.target === helpModal) {
                helpModal.classList.remove('active');
            }
        });
    }

    // Logout
    /*if (logoutBtn) {
        logoutBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            if (confirm('Çıkış yapmak istediğinize emin misiniz?')) {
                handleLogout();
            }
        });
    }*/

    // ===== Settings Logic =====
    const updateProfileBtn = document.getElementById('update-profile-btn');
    const updatePasswordBtn = document.getElementById('update-password-btn');
    const deleteAccountBtn = document.getElementById('delete-account-btn');
    const themeSelect = document.getElementById('theme-select');

    // Load saved theme
    const savedTheme = localStorage.getItem('theme') || 'dark';
    if (themeSelect) {
        themeSelect.value = savedTheme;
        applyTheme(savedTheme);

        themeSelect.addEventListener('change', (e) => {
            const newTheme = e.target.value;
            localStorage.setItem('theme', newTheme);
            applyTheme(newTheme);
        });
    }

    // Adjust dropdown visibility and behavior based on authentication state
    if (logoutBtn) {
        if (accessToken) {
            logoutBtn.style.display = 'block';
            logoutBtn.textContent = 'Çıkış Yap';
            logoutBtn.onclick = (e) => {
                e.stopPropagation();
                if (confirm('Çıkış yapmak istediğinize emin misiniz?')) {
                    handleLogout();
                }
            };
        } else {
            logoutBtn.style.display = 'block'; // show login option in dropdown for guests
            logoutBtn.textContent = 'Giriş Yap';
            logoutBtn.onclick = (e) => {
                e.stopPropagation();
                authModal.classList.add('active');
            };
        }
    }

    if (updateProfileBtn) {
        updateProfileBtn.addEventListener('click', async () => {
            const newName = document.getElementById('settings-name').value.trim();
            if (!newName) return alert('Lütfen bir isim girin.');

            try {
                const res = await fetch(`${API_BASE}assistant/auth/update-profile/`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${accessToken}`
                    },
                    body: JSON.stringify({ first_name: newName })
                });

                const text = await res.text();
                let data;
                try {
                    data = JSON.parse(text);
                } catch (e) {
                    console.error('JSON parse error:', e);
                    console.error('Response text:', text);
                    throw new Error('Sunucudan geçersiz yanıt alındı: ' + text.substring(0, 50));
                }

                if (res.ok) {
                    alert(data.message);
                    // Update UI – show the new display name
                    const authStatus = document.getElementById('auth-status');
                    if (authStatus) authStatus.textContent = data.first_name || data.username;
                    // Persist first name for future loads
                    localStorage.setItem('first_name', data.first_name);
                } else {
                    alert(data.error || 'Güncelleme başarısız.');
                }
            } catch (err) {
                console.error(err);
                alert('Bir hata oluştu: ' + err.message);
            }
        });
    }

    if (updatePasswordBtn) {
        updatePasswordBtn.addEventListener('click', async () => {
            const currentPassword = document.getElementById('settings-current-password').value.trim();
            const newPassword = document.getElementById('settings-new-password').value.trim();
            const confirmPassword = document.getElementById('settings-confirm-password').value.trim();

            if (!currentPassword) return alert('Lütfen mevcut şifrenizi girin.');
            if (!newPassword) return alert('Lütfen yeni şifreyi girin.');
            if (newPassword !== confirmPassword) return alert('Yeni şifreler eşleşmiyor.');

            try {
                const res = await fetch(`${API_BASE}assistant/auth/update-profile/`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${accessToken}`
                    },
                    body: JSON.stringify({
                        password: newPassword,
                        current_password: currentPassword
                    })
                });

                const text = await res.text();
                let data;
                try {
                    data = JSON.parse(text);
                } catch (e) {
                    console.error('JSON parse error:', e);
                    console.error('Response text:', text);
                    throw new Error('Sunucudan geçersiz yanıt alındı: ' + text.substring(0, 50));
                }

                if (res.ok) {
                    alert('Şifre güncellendi. Lütfen tekrar giriş yapın.');
                    handleLogout();
                } else {
                    alert(data.error || 'Güncelleme başarısız.');
                }
            } catch (err) {
                console.error(err);
                alert('Bir hata oluştu: ' + err.message);
            }
        });
    }

    if (deleteAccountBtn) {
        deleteAccountBtn.addEventListener('click', async () => {
            if (confirm('HESABINIZI SİLMEK İSTEDİĞİNİZE EMİN MİSİNİZ? Bu işlem geri alınamaz!')) {
                try {
                    const res = await fetch(`${API_BASE}assistant/auth/delete-account/`, {
                        method: 'DELETE',
                        headers: {
                            'Authorization': `Bearer ${accessToken}`
                        }
                    });

                    const text = await res.text();
                    let data;
                    try {
                        data = JSON.parse(text);
                    } catch (e) {
                        console.error('JSON parse error:', e);
                        console.error('Response text:', text);
                        throw new Error('Sunucudan geçersiz yanıt alındı: ' + text.substring(0, 50));
                    }

                    if (res.ok) {
                        alert(data.message);
                        handleLogout();
                    } else {
                        alert(data.error || 'Silme işlemi başarısız.');
                    }
                } catch (err) {
                    console.error(err);
                    alert('Bir hata oluştu: ' + err.message);
                }
            }
        });
    }
});

function applyTheme(theme) {
    if (theme === 'light') {
        document.documentElement.style.setProperty('--bg-primary', '#ffffff');
        document.documentElement.style.setProperty('--bg-secondary', '#f3f4f6');
        document.documentElement.style.setProperty('--bg-tertiary', '#e5e7eb');
        document.documentElement.style.setProperty('--bg-hover', '#e5e7eb'); // Light hover color
        document.documentElement.style.setProperty('--text-primary', '#1f2937');
        document.documentElement.style.setProperty('--text-secondary', '#4b5563');
        document.documentElement.style.setProperty('--border-color', '#d1d5db');
    } else {
        // Dark theme (default)
        document.documentElement.style.removeProperty('--bg-primary');
        document.documentElement.style.removeProperty('--bg-secondary');
        document.documentElement.style.removeProperty('--bg-tertiary');
        document.documentElement.style.removeProperty('--bg-hover');
        document.documentElement.style.removeProperty('--text-primary');
        document.documentElement.style.removeProperty('--text-secondary');
        document.documentElement.style.removeProperty('--border-color');
    }
}

