const API_ROOT = "http://localhost:5000";

const HOTEL_COLORS = ["#7b1e3a", "#d6a84f", "#f2b6c6", "#fff2df", "#6b3f2a", "#d86f89"];
const HOTEL_TEXT = "#fff2df";
const HOTEL_GOLD = "#d6a84f";
const HOTEL_WINE = "#7b1e3a";

const baseTooltip = {
    backgroundColor: "rgba(75, 16, 36, 0.9)",
    borderColor: "rgba(214, 168, 79, 0.72)",
    textStyle: { color: HOTEL_TEXT },
};

const axisStyle = {
    axisLine: { lineStyle: { color: "rgba(255, 242, 223, 0.48)" } },
    axisTick: { lineStyle: { color: "rgba(255, 242, 223, 0.35)" } },
    axisLabel: { color: HOTEL_TEXT },
    splitLine: { lineStyle: { color: "rgba(255, 242, 223, 0.16)" } },
};

async function getJson(path) {
    const response = await fetch(`${API_ROOT}${path}`);
    const result = await response.json();
    if (!result.success) throw new Error(result.message || "数据加载失败");
    return result.data;
}

async function fetchStats() {
    return getJson("/api/stats");
}

function setText(id, value) {
    const node = document.getElementById(id);
    if (node) node.textContent = value == null || value === "" ? "--" : value;
}

function formatNumber(num) {
    const value = Number(num) || 0;
    if (value >= 100000000) return `${(value / 100000000).toFixed(1)}亿`;
    if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
    return String(value);
}

function initChart(id) {
    const el = document.getElementById(id);
    return el && window.echarts ? echarts.init(el) : null;
}

function barChart(id, names, values, options = {}) {
    const chart = initChart(id);
    if (!chart) return null;
    chart.setOption({
        color: [options.color || HOTEL_GOLD],
        tooltip: { ...baseTooltip, trigger: "axis" },
        grid: { left: options.left || 70, right: 24, top: 28, bottom: options.bottom || 54 },
        xAxis: options.horizontal ? { type: "value", ...axisStyle } : {
            type: "category",
            data: names,
            ...axisStyle,
            axisLabel: { color: HOTEL_TEXT, rotate: options.rotate || 0, width: 90, overflow: "truncate" },
        },
        yAxis: options.horizontal ? {
            type: "category",
            data: names,
            ...axisStyle,
            axisLabel: { color: HOTEL_TEXT, width: 110, overflow: "truncate" },
        } : { type: "value", ...axisStyle },
        series: [{
            type: "bar",
            data: values,
            barWidth: options.barWidth || 18,
            itemStyle: { borderRadius: options.horizontal ? [0, 8, 8, 0] : [8, 8, 0, 0] },
        }],
    });
    return chart;
}

function lineChart(id, rows) {
    const chart = initChart(id);
    if (!chart) return null;
    chart.setOption({
        color: [HOTEL_GOLD],
        tooltip: { ...baseTooltip, trigger: "axis" },
        grid: { left: 48, right: 24, top: 28, bottom: 44 },
        xAxis: { type: "category", data: rows.map((item) => item.year), ...axisStyle },
        yAxis: { type: "value", ...axisStyle },
        series: [{
            type: "line",
            smooth: true,
            data: rows.map((item) => item.count),
            areaStyle: { color: "rgba(214, 168, 79, 0.18)" },
            lineStyle: { width: 3 },
            symbolSize: 7,
        }],
    });
    return chart;
}

function pieChart(id, rows, nameKey, valueKey) {
    const chart = initChart(id);
    if (!chart) return null;
    chart.setOption({
        color: HOTEL_COLORS,
        tooltip: { ...baseTooltip, trigger: "item" },
        legend: { bottom: 0, textStyle: { color: HOTEL_TEXT } },
        series: [{
            type: "pie",
            radius: ["38%", "68%"],
            center: ["50%", "45%"],
            label: { color: HOTEL_TEXT },
            data: rows.map((item) => ({ name: item[nameKey], value: item[valueKey] })),
        }],
    });
    return chart;
}

function scatterChart(id, data) {
    const chart = initChart(id);
    if (!chart) return null;
    const groups = {};
    data.points.forEach((point) => {
        groups[point.quadrant] = groups[point.quadrant] || [];
        groups[point.quadrant].push([point.vote_count, point.rating, point.title, point.id]);
    });
    chart.setOption({
        color: HOTEL_COLORS,
        tooltip: {
            ...baseTooltip,
            formatter: (params) => `${params.data[2]}<br/>热度：${formatNumber(params.data[0])}<br/>评分：${params.data[1]}`,
        },
        legend: { top: 0, textStyle: { color: HOTEL_TEXT } },
        grid: { left: 62, right: 24, top: 44, bottom: 46 },
        xAxis: { type: "value", name: "评价人数", nameTextStyle: { color: HOTEL_TEXT }, ...axisStyle },
        yAxis: { type: "value", name: "评分", min: 0, max: 10, nameTextStyle: { color: HOTEL_TEXT }, ...axisStyle },
        series: Object.keys(groups).map((name) => ({
            name,
            type: "scatter",
            symbolSize: (value) => Math.max(8, Math.min(30, Math.log10(Number(value[0]) + 10) * 5)),
            data: groups[name],
        })),
    });
    chart.on("click", (params) => {
        const idValue = params.data && params.data[3];
        if (idValue) window.location.href = `movie_detail.html?id=${idValue}`;
    });
    return chart;
}

function directorChart(id, rows) {
    const chart = initChart(id);
    if (!chart) return null;
    const data = rows.slice().reverse();
    chart.setOption({
        color: [HOTEL_GOLD],
        tooltip: baseTooltip,
        grid: { left: 110, right: 24, top: 28, bottom: 28 },
        xAxis: { type: "value", ...axisStyle },
        yAxis: {
            type: "category",
            data: data.map((item) => item.director),
            ...axisStyle,
            axisLabel: { color: HOTEL_TEXT, width: 96, overflow: "truncate" },
        },
        series: [{
            type: "bar",
            data: data.map((item) => item.influence_score),
            itemStyle: { borderRadius: [0, 8, 8, 0] },
        }],
    });
    return chart;
}

function networkChart(id, data) {
    const chart = initChart(id);
    if (!chart) return null;
    chart.setOption({
        color: [HOTEL_GOLD, "#f2b6c6"],
        tooltip: baseTooltip,
        legend: [{ data: ["director", "actor"], textStyle: { color: HOTEL_TEXT } }],
        series: [{
            type: "graph",
            layout: "force",
            roam: true,
            categories: [{ name: "director" }, { name: "actor" }],
            data: data.nodes.map((node) => ({
                ...node,
                symbolSize: Math.max(12, Math.min(46, node.value * 3)),
                label: { show: node.value >= 3 },
            })),
            links: data.links,
            force: { repulsion: 120, edgeLength: 70 },
            lineStyle: { color: "rgba(255, 242, 223, 0.42)", width: 1 },
            label: { color: HOTEL_TEXT },
        }],
    });
    return chart;
}

function renderTable(id, rows) {
    const tbody = document.getElementById(id);
    if (!tbody) return;
    if (!rows || !rows.length) {
        tbody.innerHTML = `<tr><td colspan="3">暂无数据</td></tr>`;
        return;
    }
    tbody.innerHTML = rows.slice(0, 12).map((movie) => `
        <tr>
            <td><a class="link" href="movie_detail.html?id=${movie.id}">${escapeHtml(movie.title || "")}</a></td>
            <td><span class="rating-badge">${movie.rating || "-"}</span></td>
            <td>${formatNumber(movie.vote_count)}</td>
        </tr>
    `).join("");
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
}

async function loadHomeStats() {
    try {
        const [data, scatter] = await Promise.all([fetchStats(), getJson("/api/insights/scatter")]);
        setText("totalMovies", data.total_movies);
        setText("avgRating", data.avg_rating);
        setText("topMovie", data.top_movie ? `${data.top_movie.title} (${data.top_movie.rating})` : "--");
        setText("totalVotes", formatNumber(data.total_votes || data.total_vote_count));
        setText("commentCount", formatNumber(data.comment_count || data.total_comments));
        setText("genreCount", data.genre_count);

        const charts = [
            barChart("homeHotChart", data.top_hot_movies.map((m) => m.title).reverse(), data.top_hot_movies.map((m) => m.vote_count).reverse(), { horizontal: true, left: 118 }),
            barChart("homeTopChart", data.top_rating_movies.map((m) => m.title).reverse(), data.top_rating_movies.map((m) => m.rating).reverse(), { horizontal: true, left: 118 }),
            scatterChart("homeScatterChart", scatter),
            lineChart("homeYearTrendChart", data.year_trend),
        ].filter(Boolean);
        window.addEventListener("resize", () => charts.forEach((chart) => chart.resize()));
    } catch (error) {
        setText("totalMovies", "连接失败");
        console.error(error);
    }
}

async function loadCharts() {
    try {
        if (!window.echarts) throw new Error("ECharts 加载失败");
        const [data, scatter, hidden, controversial, directors, network] = await Promise.all([
            fetchStats(),
            getJson("/api/insights/scatter"),
            getJson("/api/insights/hidden-gems"),
            getJson("/api/insights/controversial"),
            getJson("/api/insights/directors"),
            getJson("/api/insights/network"),
        ]);

        const charts = [
            barChart("ratingDistributionChart", data.rating_distribution.map((i) => i.range), data.rating_distribution.map((i) => i.count), { color: HOTEL_WINE }),
            lineChart("yearTrendChart", data.year_trend),
            barChart("genreAvgChart", data.genre_avg_rating.map((i) => i.genre), data.genre_avg_rating.map((i) => i.avg_rating), { rotate: 30 }),
            pieChart("countryCountChart", data.country_count, "country", "count"),
            barChart("hotMoviesChart", data.top_hot_movies.map((m) => m.title).reverse(), data.top_hot_movies.map((m) => m.vote_count).reverse(), { horizontal: true, left: 118 }),
            barChart("topRatingChart", data.top_rating_movies.map((m) => m.title).reverse(), data.top_rating_movies.map((m) => m.rating).reverse(), { horizontal: true, left: 118 }),
            scatterChart("scatterChart", scatter),
            directorChart("directorChart", directors),
            networkChart("networkChart", network),
        ].filter(Boolean);

        renderTable("hiddenGemsTable", hidden);
        renderTable("controversialTable", controversial);
        window.addEventListener("resize", () => charts.forEach((chart) => chart.resize()));
    } catch (error) {
        const grid = document.querySelector(".charts-grid");
        if (grid) grid.innerHTML = `<div class="panel error">${escapeHtml(error.message)}</div>`;
        console.error(error);
    }
}
