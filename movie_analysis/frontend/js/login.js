const API_BASE = "http://localhost:5000";

document.getElementById("loginForm").addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = document.getElementById("message");
    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value.trim();
    message.textContent = "";

    try {
        const response = await fetch(`${API_BASE}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password }),
        });
        const result = await response.json();

        if (result.success) {
            localStorage.setItem("movie_user", result.username || username);
            window.location.href = "index.html";
        } else {
            message.textContent = result.message || "登录失败";
        }
    } catch (error) {
        message.textContent = "无法连接后端服务，请先启动 Flask。";
    }
});
