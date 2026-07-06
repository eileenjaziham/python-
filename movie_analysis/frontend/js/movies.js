const API_BASE = "http://localhost:5000/api";

let currentPage = 1;
let totalPages = 1;
let currentMovies = [];
let selectedMovieTitle = "";

document.addEventListener("DOMContentLoaded", () => {
    loadFilters();
    bindEvents();
    searchMovies();
});

function bindEvents() {
    document.getElementById("searchButton").addEventListener("click", () => searchMovies(1));
    document.getElementById("resetButton").addEventListener("click", resetFilters);
    document.getElementById("prevPage").addEventListener("click", goToPrevPage);
    document.getElementById("nextPage").addEventListener("click", goToNextPage);
    document.getElementById("searchInput").addEventListener("keydown", (event) => {
        if (event.key === "Enter") searchMovies(1);
    });
    document.getElementById("genreMultiSelect").addEventListener("input", updateGenreTags);
    document.getElementById("countryMultiSelect").addEventListener("input", updateCountryTags);
}

async function loadFilters() {
    try {
        const result = await fetch(`${API_BASE}/movie_filters`).then((response) => response.json());
        if (result.success) populateYearSelects(result.data.years || []);
    } catch (error) {
        console.error("加载筛选数据失败", error);
    }
}

function populateYearSelects(years) {
    const yearStart = document.getElementById("yearStartFilter");
    const yearEnd = document.getElementById("yearEndFilter");
    years.forEach((year) => {
        yearStart.appendChild(new Option(year, year));
        yearEnd.appendChild(new Option(year, year));
    });
}

function updateGenreTags() {
    updateTags(document.getElementById("genreMultiSelect").value, document.getElementById("genreTags"), "genreMultiSelect");
}

function updateCountryTags() {
    updateTags(document.getElementById("countryMultiSelect").value, document.getElementById("countryTags"), "countryMultiSelect");
}

function updateTags(value, container, inputId) {
    container.innerHTML = "";
    value.split(",").map((item) => item.trim()).filter(Boolean).forEach((item) => {
        const tag = document.createElement("span");
        tag.className = "filter-tag";
        tag.textContent = item;

        const removeBtn = document.createElement("span");
        removeBtn.className = "tag-remove";
        removeBtn.textContent = "x";
        removeBtn.addEventListener("click", () => {
            const input = document.getElementById(inputId);
            input.value = input.value.split(",").map((i) => i.trim()).filter((i) => i && i !== item).join(", ");
            updateTags(input.value, container, inputId);
        });

        tag.appendChild(removeBtn);
        container.appendChild(tag);
    });
}

async function searchMovies(page = 1) {
    currentPage = page;
    const filters = {
        q: document.getElementById("searchInput").value.trim(),
        genres: document.getElementById("genreMultiSelect").value.trim(),
        countries: document.getElementById("countryMultiSelect").value.trim(),
        year_start: document.getElementById("yearStartFilter").value,
        year_end: document.getElementById("yearEndFilter").value,
        min_rating: document.getElementById("minRatingFilter").value,
        max_rating: document.getElementById("maxRatingFilter").value,
        page,
        page_size: 20,
    };

    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
        if (value) params.append(key, value);
    });

    try {
        const data = await fetch(`${API_BASE}/movies?${params}`).then((response) => response.json());
        if (!data.success) throw new Error(data.message || "查询失败");
        currentMovies = data.data || [];
        renderMovieTable(currentMovies);
        updatePagination(data.total || 0, data.page || page, data.page_size || 20);
        document.getElementById("filterStats").textContent = `共 ${data.total || 0} 部电影`;
    } catch (error) {
        document.getElementById("movieTableBody").innerHTML = `<tr><td colspan="9" class="error">${escapeHtml(error.message)}</td></tr>`;
    }
}

function renderMovieTable(movies) {
    const tbody = document.getElementById("movieTableBody");
    if (!movies.length) {
        tbody.innerHTML = `<tr><td colspan="9" class="empty">没有找到符合条件的电影</td></tr>`;
        return;
    }

    tbody.innerHTML = movies.map((movie) => {
        const title = escapeHtml(movie.title || "");
        const detailUrl = `movie_detail.html?id=${encodeURIComponent(movie.id)}`;
        return `
            <tr class="${movie.title === selectedMovieTitle ? "selected-row" : ""}">
                <td class="movie-title"><a href="${detailUrl}">${title}</a></td>
                <td>${movie.year || "-"}</td>
                <td>${escapeHtml(formatMulti(movie.genre))}</td>
                <td>${escapeHtml(formatMulti(movie.country))}</td>
                <td>${escapeHtml(movie.director || "-")}</td>
                <td>${escapeHtml(movie.actors || "-")}</td>
                <td><span class="rating ${ratingClass(movie.rating)}">${movie.rating || "-"}</span></td>
                <td>${formatNumber(movie.vote_count)}</td>
                <td class="actions-cell">
                    <button class="btn small" onclick="loadComments('${escapeJsString(movie.title || "")}', '${escapeJsString(movie.id || "")}')">查看评论</button>
                </td>
            </tr>
        `;
    }).join("");
}

function ratingClass(rating) {
    const value = Number(rating) || 0;
    if (value >= 8) return "high";
    if (value >= 7) return "medium";
    return "low";
}

function formatMulti(value) {
    if (!value) return "-";
    return String(value).split(/[\/,，、]/).map((item) => item.trim()).filter(Boolean).join(", ");
}

function formatNumber(num) {
    const value = Number(num) || 0;
    if (value >= 100000000) return `${(value / 100000000).toFixed(1)}亿`;
    if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
    return String(value);
}

function updatePagination(total, page, pageSize) {
    totalPages = Math.max(1, Math.ceil(total / pageSize));
    document.getElementById("paginationInfo").textContent = `第 ${page} / ${totalPages} 页，共 ${total} 条`;
    document.getElementById("prevPage").disabled = page <= 1;
    document.getElementById("nextPage").disabled = page >= totalPages;
    renderPageNumbers(page, totalPages);
}

function renderPageNumbers(current, total) {
    const container = document.getElementById("pageNumbers");
    let html = "";
    const addButton = (i) => {
        html += `<button class="page-btn ${i === current ? "active" : ""}" onclick="searchMovies(${i})">${i}</button>`;
    };

    if (total <= 7) {
        for (let i = 1; i <= total; i += 1) addButton(i);
    } else if (current <= 3) {
        for (let i = 1; i <= 5; i += 1) addButton(i);
        html += `<span class="page-dots">...</span>`;
        addButton(total);
    } else if (current >= total - 2) {
        addButton(1);
        html += `<span class="page-dots">...</span>`;
        for (let i = total - 4; i <= total; i += 1) addButton(i);
    } else {
        addButton(1);
        html += `<span class="page-dots">...</span>`;
        for (let i = current - 1; i <= current + 1; i += 1) addButton(i);
        html += `<span class="page-dots">...</span>`;
        addButton(total);
    }
    container.innerHTML = html;
}

function goToPrevPage() {
    if (currentPage > 1) searchMovies(currentPage - 1);
}

function goToNextPage() {
    if (currentPage < totalPages) searchMovies(currentPage + 1);
}

function resetFilters() {
    ["searchInput", "genreMultiSelect", "countryMultiSelect", "yearStartFilter", "yearEndFilter", "minRatingFilter", "maxRatingFilter"].forEach((id) => {
        document.getElementById(id).value = "";
    });
    document.getElementById("genreTags").innerHTML = "";
    document.getElementById("countryTags").innerHTML = "";
    searchMovies(1);
}

async function loadComments(title, movieId = "") {
    selectedMovieTitle = title;
    document.getElementById("commentsTitle").textContent = `${title} - 评论`;
    document.getElementById("wordcloudTitle").textContent = `《${title}》专属评论关键词词云`;
    document.getElementById("commentsList").innerHTML = "<p class='loading'>正在加载评论...</p>";
    document.getElementById("wordCloud").innerHTML = "<p class='loading'>正在分析词云...</p>";
    document.querySelector(".analysis-layout").scrollIntoView({ behavior: "smooth", block: "start" });
    renderMovieTable(currentMovies);

    try {
        const data = await fetch(`${API_BASE}/comments?title=${encodeURIComponent(title)}`).then((response) => response.json());
        renderComments(data.success ? data.data.slice(0, 15) : []);
    } catch (error) {
        document.getElementById("commentsList").innerHTML = "<p class='error'>加载评论失败</p>";
    }
    loadWordCloud(title, movieId);
}

function renderComments(comments) {
    if (!comments.length) {
        document.getElementById("commentsList").innerHTML = "<p class='empty'>暂无评论数据</p>";
        return;
    }
    document.getElementById("commentsList").innerHTML = comments.map((comment) => {
        const star = Math.max(0, Math.min(5, Math.round(Number(comment.star) || 0)));
        return `
            <div class="comment-item">
                <div class="comment-head">
                    <span class="comment-username">${escapeHtml(comment.username || "匿名用户")}</span>
                    <span class="stars">${"★".repeat(star)}${"☆".repeat(5 - star)}</span>
                </div>
                <p class="comment-content">${escapeHtml(comment.content || "")}</p>
                <div class="comment-meta">
                    <span>${escapeHtml(comment.created_at || "")}</span>
                    <span>${sourceLabel(comment.source)}</span>
                    <span>${formatHelpful(comment)}</span>
                </div>
            </div>
        `;
    }).join("");
}

async function loadWordCloud(title, movieId = "") {
    try {
        const url = movieId
            ? `${API_BASE}/movie/${encodeURIComponent(movieId)}/wordcloud`
            : `${API_BASE}/wordcloud?title=${encodeURIComponent(title)}`;
        const data = await fetch(url).then((response) => response.json());
        renderWordCloud(data.success ? data.data.slice(0, 48) : [], data.message);
    } catch (error) {
        document.getElementById("wordCloud").innerHTML = "<p class='error'>加载词云失败</p>";
    }
}

function renderWordCloud(words, message = "") {
    const target = document.getElementById("wordCloud");
    if (!words.length) {
        target.innerHTML = `<p class='empty'>${escapeHtml(message || "暂无该电影评论数据，无法生成词云。")}</p>`;
        return;
    }
    const values = words.map((word) => Number(word.value) || 0);
    const max = Math.max(...values, 1);
    const min = Math.min(...values, 0);
    const palette = ["#d6a84f", "#fff2df", "#f2b6c6", "#d86f89", "#7b1e3a", "#6b3f2a"];
    target.innerHTML = `<div class="word-container">${words.map((word, index) => {
        const value = Number(word.value) || 0;
        const weight = max === min ? 0.6 : (value - min) / (max - min);
        const size = Math.round(14 + weight * 28);
        const rotate = index % 7 === 0 ? -7 : index % 5 === 0 ? 6 : 0;
        return `<span class="word-item" title="${escapeHtml(word.name)}：${value}" style="font-size:${size}px;color:${palette[index % palette.length]};transform:rotate(${rotate}deg);">${escapeHtml(word.name)}</span>`;
    }).join("")}</div>`;
}

function sourceLabel(source) {
    if (source === "douban" || source === "douban-hot") return "豆瓣";
    if (source === "douban-generated-csv") return "豆瓣评论 CSV";
    if (source === "movielens-tags") return "MovieLens 标签";
    if (source === "generated-demo") return "本地演示评论";
    if (source === "generated") return "本地生成";
    return escapeHtml(source || "本地");
}

function formatHelpful(comment) {
    const useful = Number(comment.useful_count) || 0;
    const replies = Number(comment.reply_count) || 0;
    if (!useful && !replies) return "";
    return `${useful} 有用${replies ? ` · ${replies} 回复` : ""}`;
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
}

function escapeJsString(text) {
    return String(text).replace(/\\/g, "\\\\").replace(/'/g, "\\'");
}
