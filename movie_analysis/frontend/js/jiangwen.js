const API_BASE = "http://localhost:5000";
const STORAGE_KEY = "jiangwen_chat_history";
let messages = [];

document.addEventListener("DOMContentLoaded", function() {
    const messageInput = document.getElementById("messageInput");
    const sendBtn = document.getElementById("sendBtn");

    loadHistory();
    addClearButton();

    sendBtn.addEventListener("click", sendMessage);

    messageInput.addEventListener("keydown", function(e) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    document.querySelectorAll(".quick-question").forEach(btn => {
        btn.addEventListener("click", function() {
            messageInput.value = this.textContent;
            sendMessage();
        });
    });

    const logoutBtn = document.getElementById("logoutBtn");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", function() {
            if (confirm("确定要退出吗？")) {
                window.location.href = "login.html";
            }
        });
    }
});

function sendMessage() {
    const messageInput = document.getElementById("messageInput");
    const sendBtn = document.getElementById("sendBtn");
    const errorMessage = document.getElementById("errorMessage");

    const message = messageInput.value.trim();
    if (!message) return;

    errorMessage.style.display = "none";
    addMessage(message, "user");
    messages.push({ role: "user", content: message });
    saveHistory();

    messageInput.value = "";
    sendBtn.disabled = true;
    const typingDiv = showTyping();

    fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: message, history: messages.slice(-20) })
    })
    .then(response => response.json())
    .then(data => {
        typingDiv.remove();
        if (data.success) {
            addMessage(data.response, "ai");
            messages.push({ role: "assistant", content: data.response });
            saveHistory();
        } else {
            showError("姜文出错了：" + (data.message || "未知错误"));
        }
    })
    .catch(error => {
        typingDiv.remove();
        showError("网络错误：" + error.message + "（请确认后端服务正在运行）");
    })
    .finally(() => {
        sendBtn.disabled = false;
        messageInput.focus();
    });
}

function addMessage(text, sender) {
    const chatMessages = document.getElementById("chatMessages");
    const messageDiv = document.createElement("div");
    messageDiv.className = "message " + sender;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.textContent = sender === "user" ? "你" : "姜";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = text;

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(bubble);
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function showTyping() {
    const chatMessages = document.getElementById("chatMessages");
    const typingDiv = document.createElement("div");
    typingDiv.className = "message ai";
    typingDiv.innerHTML = `
        <div class="message-avatar">姜</div>
        <div class="message-bubble">
            <div class="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
            </div>
        </div>
    `;
    chatMessages.appendChild(typingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return typingDiv;
}

function showError(msg) {
    const errorMessage = document.getElementById("errorMessage");
    errorMessage.textContent = msg;
    errorMessage.style.display = "block";
}

function saveHistory() {
    const safeMessages = messages.filter(isValidMessage).slice(-100);
    messages = safeMessages;

    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(safeMessages));
    } catch {}

    fetch(`${API_BASE}/api/chat/history`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages: safeMessages })
    }).catch(() => {});
}

async function loadHistory() {
    let loaded = [];

    try {
        const response = await fetch(`${API_BASE}/api/chat/history`);
        const data = await response.json();
        if (data.success && Array.isArray(data.messages)) {
            loaded = data.messages;
        }
    } catch {}

    if (!loaded.length) {
        try {
            loaded = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
        } catch {
            loaded = [];
        }
    }

    messages = Array.isArray(loaded) ? loaded.filter(isValidMessage).slice(-100) : [];
    renderHistory();
}

function renderHistory() {
    if (!messages.length) return;

    const chatMessages = document.getElementById("chatMessages");
    chatMessages.innerHTML = "";
    messages.forEach(msg => {
        addMessage(msg.content, msg.role === "assistant" ? "ai" : "user");
    });
}

function isValidMessage(msg) {
    return msg && typeof msg === "object" &&
        (msg.role === "user" || msg.role === "assistant") &&
        typeof msg.content === "string" &&
        msg.content.trim();
}

function addClearButton() {
    const inputArea = document.querySelector(".chat-input");
    if (!inputArea) return;

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.id = "clearHistoryBtn";
    clearBtn.textContent = "清空";
    clearBtn.addEventListener("click", function() {
        if (!confirm("确定清空聊天记录吗？")) return;

        try {
            localStorage.removeItem(STORAGE_KEY);
        } catch {}

        fetch(`${API_BASE}/api/chat/history`, { method: "DELETE" }).finally(() => {
            messages = [];
            window.location.reload();
        });
    });
    inputArea.appendChild(clearBtn);
}
