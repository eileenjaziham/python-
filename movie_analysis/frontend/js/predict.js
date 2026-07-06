const PREDICT_API = "http://localhost:5000";

document.getElementById("predictForm").addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = document.getElementById("message");
    const resultTitle = document.getElementById("resultTitle");
    const resultProb = document.getElementById("resultProb");
    let progress = document.getElementById("predictProgress");
    if (!progress) {
        progress = document.createElement("div");
        progress.id = "predictProgress";
        progress.className = "predict-progress";
        progress.innerHTML = "<span></span>";
        resultProb.parentElement.appendChild(progress);
    }
    message.textContent = "";

    const payload = {
        year: Number(document.getElementById("year").value),
        genre: document.getElementById("genre").value.trim(),
        country: document.getElementById("country").value.trim(),
        vote_count: Number(document.getElementById("voteCount").value),
    };

    try {
        const response = await fetch(`${PREDICT_API}/api/predict`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const result = await response.json();

        if (!result.success) {
            message.textContent = result.message || "预测失败";
            return;
        }

        const percent = (Number(result.probability || 0) * 100).toFixed(2);
        resultTitle.textContent = result.result;
        resultTitle.classList.toggle("ordinary", !String(result.result).includes("高分"));
        resultProb.textContent = `预测概率：${percent}%`;
        progress.querySelector("span").style.width = `${Math.max(0, Math.min(100, Number(percent)))}%`;
    } catch (error) {
        message.textContent = "无法连接后端服务，请先启动 Flask。";
    }
});
