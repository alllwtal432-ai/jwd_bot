"use strict";

const TOP4 = ["ADA", "AVAX", "BTC", "DOGE", "ETH", "GTC", "GWEI", "LINK", "LOBSTER", "NEAR", "PEPE", "RESOLV", "SOL", "SUI", "XRP", "ZKP"];
const TOP8 = ["BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "LINK", "AVAX", "NEAR", "SUI", "PEPE", "TON"];
let mode = 4;
let allShown = false;
const byId = (id) => document.getElementById(id);

async function api(path, options = {}) {
    const response = await fetch(path, {
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        ...options,
    });
    const data = await response.json();
    if (!response.ok) {
        const error = new Error(data.error || "Request failed");
        error.status = response.status;
        throw error;
    }
    return data;
}

function showExpired() {
    byId("login").hidden = true;
    byId("main").hidden = true;
    byId("expired").hidden = false;
}

function showError(message) {
    const result = byId("res");
    result.replaceChildren(document.createTextNode(message));
    result.hidden = false;
}

function setMode(nextMode) {
    mode = nextMode;
    byId("tab4").classList.toggle("active", mode === 4);
    byId("tab8").classList.toggle("active", mode === 8);
    byId("allBtns").replaceChildren();
    allShown = false;
    byId("allBtn").textContent = "كل العملات - اضغط للعرض";
    makeTopButtons();
    showNextFunding();
}

async function login() {
    byId("wrong").style.display = "none";
    try {
        await api("/api/login", {
            method: "POST",
            body: JSON.stringify({ password: byId("pass").value.trim() }),
        });
        byId("login").hidden = true;
        byId("main").hidden = false;
        makeTopButtons();
        showNextFunding();
    } catch (error) {
        if (error.status === 403 || error.message === "EXPIRED") {
            showExpired();
        } else {
            byId("wrong").style.display = "block";
        }
    }
}

function makeTopButtons() {
    const box = byId("topBtns");
    box.replaceChildren();
    const list = (mode === 4 ? TOP4 : TOP8).slice().sort();
    list.forEach((coin) => {
        const button = document.createElement("button");
        button.className = "coin-btn";
        button.textContent = coin === "LOBSTER" ? "🦞龙虾" : coin;
        button.addEventListener("click", () => {
            byId("coin").value = coin;
            getCoin();
        });
        box.appendChild(button);
    });
}

async function loadAll() {
    const box = byId("allBtns");
    const button = byId("allBtn");
    if (allShown) {
        box.replaceChildren();
        button.textContent = "كل العملات - اضغط للعرض";
        allShown = false;
        return;
    }

    box.textContent = "Loading...";
    button.textContent = "جاري التحميل...";
    try {
        const info = await api("/api/funding-info");
        const coins = info
            .filter((item) => Number.parseInt(item.fundingIntervalHours, 10) === mode)
            .map((item) => item.symbol.replace(/USDT$/, ""))
            .sort();
        box.replaceChildren();
        const count = document.createElement("div");
        count.style.cssText = "width:100%;font-size:13px;color:#aaa";
        count.textContent = `عدد عملات ${mode}H: ${coins.length} - مرتبة ابجدي A-Z`;
        box.appendChild(count);
        coins.forEach((coin) => {
            const coinButton = document.createElement("button");
            coinButton.className = "coin-btn";
            coinButton.textContent = coin;
            coinButton.addEventListener("click", () => {
                byId("coin").value = coin;
                getCoin();
                window.scrollTo(0, 0);
            });
            box.appendChild(coinButton);
        });
        button.textContent = "اخفاء - اضغط للاخفاء";
        allShown = true;
    } catch (error) {
        if (error.status === 401) {
            location.reload();
            return;
        }
        box.textContent = "Error loading coins";
        button.textContent = "كل العملات - اضغط للعرض";
    }
}

function showNextFunding() {
    const nowUtc = new Date(Date.now());
    const hours = mode === 4 ? [0, 4, 8, 12, 16, 20] : [0, 8, 16];
    let next;
    for (const hour of hours) {
        const candidate = new Date(nowUtc);
        candidate.setUTCHours(hour, 0, 0, 0);
        if (candidate > nowUtc) {
            next = candidate;
            break;
        }
    }
    if (!next) {
        next = new Date(nowUtc);
        next.setUTCDate(next.getUTCDate() + 1);
        next.setUTCHours(hours[0], 0, 0, 0);
    }

    const remaining = next - nowUtc;
    const hh = Math.floor(remaining / 3600000);
    const mm = Math.floor((remaining % 3600000) / 60000);
    const ss = Math.floor((remaining % 60000) / 1000);
    const localHours = String(next.getHours()).padStart(2, "0");
    const localMinutes = String(next.getMinutes()).padStart(2, "0");
    const utcHours = String(next.getUTCHours()).padStart(2, "0");
    byId("fundingBox").innerHTML =
        `Next Funding ${mode}H<br><b>Your Time: ${localHours}:${localMinutes}</b> ` +
        `| UTC: ${utcHours}:00<br>Left: ${hh}h ${mm}m ${ss}s`;
}

function drawChart(klines, entry, target, type) {
    const canvas = byId("chart");
    canvas.hidden = false;
    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, width, height);

    const highs = klines.map((candle) => Number.parseFloat(candle[2]));
    const lows = klines.map((candle) => Number.parseFloat(candle[3]));
    let maxPrice = Math.max(...highs, entry, target);
    let minPrice = Math.min(...lows, entry, target);
    const padding = (maxPrice - minPrice) * 0.1 || 1;
    maxPrice += padding;
    minPrice -= padding;
    const y = (price) => height - ((price - minPrice) / (maxPrice - minPrice)) * height;
    const barWidth = width / klines.length;

    klines.forEach((candle, index) => {
        const open = Number.parseFloat(candle[1]);
        const high = Number.parseFloat(candle[2]);
        const low = Number.parseFloat(candle[3]);
        const close = Number.parseFloat(candle[4]);
        const color = close >= open ? "#00ff88" : "#ff3b3b";
        const x = index * barWidth;
        ctx.strokeStyle = color;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.moveTo(x + barWidth / 2, y(high));
        ctx.lineTo(x + barWidth / 2, y(low));
        ctx.stroke();
        const top = y(Math.max(open, close));
        const bodyHeight = Math.max(1, Math.abs(y(open) - y(close)));
        ctx.fillRect(x + 2, top, Math.max(1, barWidth - 4), bodyHeight);
    });

    ctx.setLineDash([6, 4]);
    ctx.strokeStyle = "#f0b90b";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(0, y(entry));
    ctx.lineTo(width, y(entry));
    ctx.stroke();
    ctx.fillStyle = "#f0b90b";
    ctx.fillText(`Entry ${entry.toFixed(4)}`, 5, y(entry) - 5);
    ctx.setLineDash([]);
    ctx.strokeStyle = type === "UP" ? "#00ff88" : "#ff3b3b";
    ctx.beginPath();
    ctx.moveTo(0, y(target));
    ctx.lineTo(width, y(target));
    ctx.stroke();
    ctx.fillStyle = type === "UP" ? "#00ff88" : "#ff3b3b";
    ctx.fillText(`Target ${target.toFixed(4)} ${type}`, 5, y(target) - 5);
}

async function getCoin() {
    const rawCoin = byId("coin").value.trim().toUpperCase();
    if (!rawCoin) return;
    let coin = rawCoin.includes("龙虾") ? "LOBSTER" : rawCoin;
    if (!coin.endsWith("USDT")) coin += "USDT";
    if (!/^[A-Z0-9]{2,26}USDT$/.test(coin)) {
        showError("Invalid coin name");
        return;
    }

    const result = byId("res");
    result.textContent = "Loading...";
    result.hidden = false;
    byId("chart").hidden = true;
    try {
        const info = await api("/api/funding-info");
        const found = info.find((item) => item.symbol === coin);
        if (!found) {
            showError("Coin not found");
            return;
        }
        const hours = Number.parseInt(found.fundingIntervalHours, 10);
        if (hours !== mode) {
            showError(`This coin funding is ${hours}H not ${mode}H`);
            return;
        }

        const interval = mode === 4 ? "2h" : "4h";
        const klines = await api(
            `/api/klines?symbol=${encodeURIComponent(coin)}&interval=${interval}&limit=30`
        );
        if (klines.length < 2) {
            showError("Not enough candle data");
            return;
        }
        const candle = klines[klines.length - 2];
        const open = Number.parseFloat(candle[1]);
        const high = Number.parseFloat(candle[2]);
        const low = Number.parseFloat(candle[3]);
        const close = Number.parseFloat(candle[4]);
        const premium = await api(`/api/premium-index?symbol=${encodeURIComponent(coin)}`);
        const funding = Number.parseFloat(premium.lastFundingRate) * 100;
        let target;
        let net;
        let type;
        if (close >= open) {
            target = open + (close - low);
            net = target * (1 - funding / 100);
            type = "UP";
        } else {
            target = open - (high - close);
            net = target * (1 + funding / 100);
            type = "DOWN";
        }

        result.replaceChildren();
        const heading = document.createElement("div");
        heading.textContent = `${coin} - ${mode}H`;
        const direction = document.createElement("div");
        direction.className = type === "UP" ? "up" : "down";
        direction.textContent = type;
        const entry = document.createElement("div");
        entry.className = "entry";
        entry.append("Entry (Open): ");
        const entryValue = document.createElement("b");
        entryValue.textContent = open.toFixed(4);
        entry.appendChild(entryValue);
        const rate = document.createElement("div");
        rate.className = "funding-rate";
        rate.append("Funding: ");
        const rateValue = document.createElement("b");
        rateValue.textContent = `${funding.toFixed(4)}%`;
        rate.appendChild(rateValue);
        const intervalLabel = document.createElement("div");
        intervalLabel.style.cssText = "font-size:13px;color:#aaa";
        intervalLabel.textContent = `شمعة الحساب: ${interval} - اخر 4 ساعات قبل التمويل للـ 8H`;
        const targetLabel = document.createElement("div");
        targetLabel.style.cssText = "font-size:13px;color:#aaa";
        targetLabel.textContent = "Target";
        const targetValue = document.createElement("div");
        targetValue.className = "big";
        targetValue.textContent = net.toFixed(4);
        result.append(heading, direction, entry, rate, intervalLabel, targetLabel, targetValue);
        drawChart(klines, open, net, type);
    } catch (error) {
        if (error.status === 401) {
            location.reload();
            return;
        }
        showError("Error, check coin name or try again");
    }
}

byId("loginButton").addEventListener("click", login);
byId("pass").addEventListener("keydown", (event) => {
    if (event.key === "Enter") login();
});
byId("tab4").addEventListener("click", () => setMode(4));
byId("tab8").addEventListener("click", () => setMode(8));
byId("calculateButton").addEventListener("click", getCoin);
byId("allBtn").addEventListener("click", loadAll);
setInterval(() => {
    if (!byId("main").hidden) showNextFunding();
}, 1000);
api("/api/status")
    .then((status) => {
        if (!status.active) showExpired();
    })
    .catch(() => {
        byId("wrong").textContent = "Unable to contact server. Please try again.";
        byId("wrong").style.display = "block";
    });
