const DETAIL_API = "http://localhost:5000/api";
const DETAIL_COLORS = ["#d6a84f", "#f2b6c6", "#7b1e3a", "#fff2df", "#6b3f2a"];

document.addEventListener("DOMContentLoaded", loadMovieDetail);

async function loadMovieDetail() {
    const id = new URLSearchParams(window.location.search).get("id");
    if (!id) {
        showError("缺少电影 ID");
        return;
    }

    try {
        const [movie, comments, wordcloudResult, sentiment] = await Promise.all([
            getJson(`/movie/${id}`),
            getJson(`/movie/${id}/comments`),
            getRaw(`/movie/${id}/wordcloud`),
            getJson(`/movie/${id}/sentiment`),
        ]);
        renderMovie(movie);
        renderComments(comments.slice(0, 20));
        renderWordCloud(wordcloudResult, movie.title || "");
        renderSentiment(sentiment.summary || {});
    } catch (error) {
        showError(error.message);
    }
}

async function getRaw(path) {
    const response = await fetch(`${DETAIL_API}${path}`);
    const result = await response.json();
    if (!result.success) throw new Error(result.message || "加载失败");
    return result;
}

async function getJson(path) {
    const result = await getRaw(path);
    return result.data;
}

function renderMovie(movie) {
    document.title = `Grand Movie Hotel - ${movie.title || "电影详情"}`;
    document.getElementById("detailTitle").textContent = movie.title || "电影详情";
    document.getElementById("detailSubtitle").textContent = `${movie.year || "-"} · ${movie.genre || "-"} · ${movie.country || "-"}`;
    document.getElementById("doubanLink").href = movie.douban_url || "#";
    document.getElementById("agentLink").href = `jiangwen.html?movie=${encodeURIComponent(movie.title || "")}`;
    document.getElementById("movieMeta").innerHTML = `
        <div><span class="meta-label">评分</span><span class="rating-badge">${movie.rating || "-"}</span></div>
        <div><span class="meta-label">热度</span><span>${formatNumber(movie.vote_count)}</span></div>
        <div><span class="meta-label">导演</span><span>${escapeHtml(movie.director || "-")}</span></div>
        <div><span class="meta-label">编剧</span><span>${escapeHtml(movie.writer || "-")}</span></div>
        <div><span class="meta-label">主演</span><span>${escapeHtml(movie.actors || "-")}</span></div>
        <div><span class="meta-label">类型</span><span>${escapeHtml(movie.genre || "-")}</span></div>
        <div><span class="meta-label">地区</span><span>${escapeHtml(movie.country || "-")}</span></div>
    `;
}

function renderComments(comments) {
    const target = document.getElementById("detailComments");
    if (!comments.length) {
        target.innerHTML = "<p class='empty'>暂无评论数据</p>";
        return;
    }
    target.innerHTML = comments.map((comment) => {
        const star = Math.max(0, Math.min(5, Math.round(Number(comment.star || comment.comment_rating) || 0)));
        return `
            <div class="comment-item">
                <div class="comment-head">
                    <span class="comment-username">${escapeHtml(comment.username || "匿名用户")}</span>
                    <span class="stars">${"★".repeat(star)}${"☆".repeat(5 - star)}</span>
                </div>
                <p class="comment-content">${escapeHtml(comment.content || comment.comment_text || "")}</p>
                <div class="comment-meta">
                    <span>${escapeHtml(comment.created_at || comment.comment_time || "")}</span>
                    <span>${sourceLabel(comment.source)}</span>
                </div>
            </div>
        `;
    }).join("");
}

function renderWordCloud(result, fallbackTitle) {
    const words = (result.data || []).slice(0, 100);
    const movieTitle = (result.movie && result.movie.title) || fallbackTitle || "当前电影";
    const heading = document.getElementById("wordcloudHeading");
    const target = document.getElementById("detailWordCloud");
    heading.textContent = `《${movieTitle}》专属评论关键词词云`;

    if (!words.length) {
        target.innerHTML = `<p class="empty">${escapeHtml(result.message || "暂无该电影评论数据，无法生成词云。")}</p>`;
        return;
    }

    target.innerHTML = "";
    if (window.echarts) {
        const chart = echarts.init(target);
        const option = {
            color: DETAIL_COLORS,
            tooltip: {
                backgroundColor: "rgba(75, 16, 36, 0.9)",
                borderColor: "rgba(214, 168, 79, 0.72)",
                textStyle: { color: "#fff2df" },
                formatter: (params) => `${escapeHtml(params.name)}：${params.value}`,
            },
            series: [{
                type: "wordCloud",
                shape: "circle",
                gridSize: 8,
                sizeRange: [14, 46],
                rotationRange: [-18, 18],
                textStyle: {
                    color: () => DETAIL_COLORS[Math.floor(Math.random() * DETAIL_COLORS.length)],
                },
                data: words,
            }],
        };
        try {
            chart.setOption(option);
            window.addEventListener("resize", () => chart.resize());
            return;
        } catch (error) {
            chart.dispose();
        }
    }

    renderWordBarFallback(target, words.slice(0, 30));
}

function renderWordBarFallback(target, words) {
    const max = Math.max(...words.map((item) => Number(item.value) || 0), 1);
    target.innerHTML = `
        <div class="keyword-bars">
            ${words.map((word) => {
                const value = Number(word.value) || 0;
                const width = Math.max(6, Math.round(value / max * 100));
                return `
                    <div class="keyword-bar" title="${escapeHtml(word.name)}：${value}">
                        <span class="keyword-name">${escapeHtml(word.name)}</span>
                        <span class="keyword-track"><i style="width:${width}%"></i></span>
                        <span class="keyword-value">${value}</span>
                    </div>
                `;
            }).join("")}
        </div>
    `;
}

function renderSentiment(summary) {
    const chartEl = document.getElementById("sentimentChart");
    if (!window.echarts || !chartEl) return;
    const chart = echarts.init(chartEl);
    chart.setOption({
        color: ["#d6a84f", "#f2b6c6", "#7b1e3a"],
        tooltip: {
            backgroundColor: "rgba(75, 16, 36, 0.9)",
            borderColor: "rgba(214, 168, 79, 0.72)",
            textStyle: { color: "#fff2df" },
        },
        legend: { bottom: 0, textStyle: { color: "#fff2df" } },
        series: [{
            type: "pie",
            radius: ["42%", "70%"],
            center: ["50%", "44%"],
            label: { color: "#fff2df" },
            data: [
                { name: "正向", value: summary.positive || summary["正面"] || 0 },
                { name: "中性", value: summary.neutral || summary["中性"] || 0 },
                { name: "负向", value: summary.negative || summary["负面"] || 0 },
            ],
        }],
    });
    window.addEventListener("resize", () => chart.resize());
}

function showError(message) {
    document.getElementById("detailTitle").textContent = "加载失败";
    document.getElementById("detailSubtitle").textContent = message;
}

function formatNumber(num) {
    const value = Number(num) || 0;
    if (value >= 100000000) return `${(value / 100000000).toFixed(1)}亿`;
    if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
    return String(value);
}

function sourceLabel(source) {
    if (source === "douban" || source === "douban-hot") return "豆瓣";
    if (source === "douban-generated-csv") return "豆瓣评论 CSV";
    if (source === "movielens-tags") return "MovieLens 标签";
    if (source === "generated-demo") return "本地演示评论";
    if (source === "generated") return "本地生成";
    return escapeHtml(source || "本地");
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
}
