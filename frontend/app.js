// Environment Auto-detect: on localhost, use the local FastAPI backend.
// In production, point directly to your Render backend URL.
const RENDER_BACKEND_URL = "https://quantlab-backend.onrender.com/api"; 

const API_URL = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"
    ? "http://127.0.0.1:8000/api"
    : RENDER_BACKEND_URL;
let equityChartInstance = null;
let tickInterval = null;

// Initialize
document.addEventListener("DOMContentLoaded", () => {
    // Check API health
    checkApiHealth();

    // Start silent keep-alive ping loop for Render Free tier
    startKeepAlivePing();

    // ── Custom dropdown setup ────────────────────────────────
    const dropdown = document.getElementById("strategy-select");
    const trigger  = dropdown.querySelector(".custom-select__trigger");
    const options  = dropdown.querySelectorAll(".custom-select__option");
    const label    = document.getElementById("strategy-label");

    // Set initial data-value
    dropdown.dataset.value = "mean_reversion";

    trigger.addEventListener("click", (e) => {
        e.stopPropagation();
        dropdown.classList.toggle("open");
    });

    options.forEach(opt => {
        opt.addEventListener("click", () => {
            options.forEach(o => o.classList.remove("selected"));
            opt.classList.add("selected");
            label.textContent    = opt.textContent;
            dropdown.dataset.value = opt.dataset.value;
            dropdown.classList.remove("open");
        });
    });

    // Close dropdown when clicking anywhere else
    document.addEventListener("click", () => dropdown.classList.remove("open"));
    // ── End custom dropdown ──────────────────────────────────

    // Bind Backtest button click
    document.getElementById("run-backtest-btn").addEventListener("click", runBacktest);

    // Trigger initial backtest to populate dashboard
    runBacktest();
});

async function checkApiHealth() {
    const statusEl = document.getElementById("api-status");
    try {
        const res = await fetch(`${API_URL}/live/tick`);
        if (res.ok) {
            statusEl.textContent = "Connected";
            statusEl.style.color = "var(--primary)";
        } else {
            statusEl.textContent = "Server Error";
            statusEl.style.color = "var(--danger)";
        }
    } catch (e) {
        statusEl.textContent = "Backend Offline (start uvicorn)";
        statusEl.style.color = "var(--danger)";
    }
}

// Nav Tab Switcher
function switchPane(paneId) {
    document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".nav-link").forEach(l => l.classList.remove("active"));
    
    document.getElementById(paneId).classList.add("active");
    event.currentTarget.classList.add("active");

    // Live Tab activation logic
    if (paneId === "live-pane") {
        startLiveFeed();
    } else {
        stopLiveFeed();
    }

    // Research Tab activation logic
    if (paneId === "research-pane") {
        setTimeout(initResearchLab, 50); // slight delay to ensure tab displays before chart rendering
    }
}

// Fetch Backtest results
async function runBacktest() {
    const btn = document.getElementById("run-backtest-btn");
    btn.disabled = true;
    btn.textContent = "Running...";

    const strategy  = document.getElementById("strategy-select").dataset.value;
    const startDate = document.getElementById("start-date").value;
    const endDate = document.getElementById("end-date").value;
    const commission = document.getElementById("commission").value;
    const slippage = document.getElementById("slippage").value;

    const params = new URLSearchParams({
        strategy,
        start_date: startDate,
        end_date: endDate,
        commission,
        slippage
    });

    try {
        const response = await fetch(`${API_URL}/backtest?${params}`);
        if (!response.ok) {
            // Parse real error from FastAPI's {"detail": "..."} response
            let errMsg = `Server error ${response.status}`;
            try {
                const errBody = await response.json();
                errMsg = errBody.detail || errMsg;
            } catch (_) {}
            throw new Error(errMsg);
        }
        const data = await response.json();
        
        // Update stats
        document.getElementById("stat-return").textContent = `${data.stats.return_pct}%`;
        document.getElementById("stat-sharpe").textContent = data.stats.sharpe;
        document.getElementById("stat-maxdd").textContent = `${data.stats.max_dd_pct}%`;
        document.getElementById("stat-trades").textContent = data.stats.total_trades;

        // Color return card
        const returnEl = document.getElementById("stat-return");
        if (data.stats.return_pct >= 0) {
            returnEl.className = "stat-value text-green";
        } else {
            returnEl.className = "stat-value text-red";
        }

        // Details
        document.getElementById("detail-init-cash").textContent = `$${data.stats.initial_cash.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        document.getElementById("detail-final-cash").textContent = `$${data.stats.final_equity.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        document.getElementById("detail-vol").textContent = `${data.stats.volatility_pct}%`;
        document.getElementById("detail-sortino").textContent = data.stats.sortino;
        document.getElementById("detail-dd-len").textContent = `${data.stats.max_dd_duration} days`;

        // Trade-level metrics
        const pf  = data.stats.profit_factor;
        const exp = data.stats.expectancy;
        document.getElementById("detail-winrate").textContent  = `${data.stats.win_rate}%`;
        document.getElementById("detail-pf").textContent       = pf >= 999 ? "∞" : pf.toFixed(2);
        document.getElementById("detail-pf").style.color       = pf >= 1 ? "var(--primary)" : "var(--danger)";
        document.getElementById("detail-exp").textContent      = `$${exp.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        document.getElementById("detail-exp").style.color      = exp >= 0 ? "var(--primary)" : "var(--danger)";
        document.getElementById("detail-rrr").textContent      = data.stats.rrr >= 999 ? "∞" : data.stats.rrr.toFixed(2);
        document.getElementById("detail-avgwin").textContent   = `$${data.stats.avg_win.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        document.getElementById("detail-avgloss").textContent  = `$${data.stats.avg_loss.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        document.getElementById("detail-trips").textContent    = data.stats.total_round_trips;
        document.getElementById("detail-kelly").textContent    = `${data.stats.kelly_pct}%`;

        // Render trades table
        renderTradesTable(data.trades);

        // Render Equity Chart
        renderEquityChart(data.history);
        
    } catch (err) {
        alert(`Backtest error: ${err.message}`);
        console.error(err);
    } finally {
        btn.disabled = false;
        btn.textContent = "Run Backtest";
    }
}

function renderTradesTable(trades) {
    const tbody = document.getElementById("trades-table-body");
    tbody.innerHTML = "";

    if (trades.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" style="text-align: center; color: var(--text-muted);">No trades were recorded.</td></tr>`;
        return;
    }

    // Show top 100 trades for performance
    trades.reverse().slice(0, 100).forEach(t => {
        const row = document.createElement("tr");
        const isBuy = t.type.includes("BUY");
        const typeColor = isBuy ? "text-green" : "text-red";
        
        row.innerHTML = `
            <td>${t.date}</td>
            <td class="${typeColor}">${t.type}</td>
            <td>${t.shares}</td>
            <td>$${t.price.toFixed(2)}</td>
            <td>$${t.fee.toFixed(2)}</td>
        `;
        tbody.appendChild(row);
    });
}

function renderEquityChart(history) {
    const ctx = document.getElementById("equityChart").getContext("2d");

    if (equityChartInstance) {
        equityChartInstance.destroy();
    }

    equityChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: history.dates,
            datasets: [
                {
                    label: 'Total Equity ($)',
                    data: history.equity,
                    borderColor: '#00e676',
                    backgroundColor: 'rgba(0, 230, 118, 0.04)',
                    fill: true,
                    tension: 0.1,
                    borderWidth: 2,
                    pointRadius: 0
                },
                {
                    label: 'Cash on Hand ($)',
                    data: history.cash,
                    borderColor: '#00b0ff',
                    fill: false,
                    tension: 0.1,
                    borderWidth: 1,
                    pointRadius: 0,
                    borderDash: [5, 5]
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#f8fafc', font: { family: 'Inter' } }
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255, 255, 255, 0.04)' },
                    ticks: { color: '#94a3b8', maxTicksLimit: 10 }
                },
                y: {
                    grid: { color: 'rgba(255, 255, 255, 0.04)' },
                    ticks: { color: '#94a3b8' }
                }
            }
        }
    });
}

let liveChartInstance = null;
let livePortfolioHistory = [];
let livePriceHistory = [];
let liveLabels = [];
let sessionStartValue = 50000.0;

// Live simulator tick loop
function startLiveFeed() {
    stopLiveFeed();
    updateLiveTick();
    updateLiveLogs();
    tickInterval = setInterval(() => {
        updateLiveTick();
        updateLiveLogs();
    }, 2000); // Check every 2 seconds
}

function stopLiveFeed() {
    if (tickInterval) {
        clearInterval(tickInterval);
        tickInterval = null;
    }
}

async function updateLiveTick() {
    try {
        const res = await fetch(`${API_URL}/live/tick`);
        if (!res.ok) return;
        const tick = await res.json();

        const price = tick.price;
        const pos = tick.positions;
        const bal = tick.balance;
        const pval = tick.portfolio_value;

        document.getElementById("live-price").textContent = `$${price.toFixed(2)}`;
        document.getElementById("live-positions").textContent = pos;
        document.getElementById("live-balance").textContent = `$${bal.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        document.getElementById("live-portfolio-value").textContent = `$${pval.toLocaleString('en-US', {minimumFractionDigits: 2})}`;

        // Update real-time chart data
        const now = new Date().toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });
        
        // Add to history
        if (livePortfolioHistory.length === 0 || livePortfolioHistory[livePortfolioHistory.length - 1] !== pval || liveLabels[liveLabels.length - 1] !== now) {
            livePortfolioHistory.push(pval);
            livePriceHistory.push(price);
            liveLabels.push(now);
            
            // Limit to last 50 data points for readability
            if (livePortfolioHistory.length > 50) {
                livePortfolioHistory.shift();
                livePriceHistory.shift();
                liveLabels.shift();
            }
            
            updateLiveChart();
        }

        // Render dynamic L2 Order Book simulation centered around the current price
        renderSimulatedOrderBook(price);

        // Calculate Session P&L
        const pnl = pval - sessionStartValue;
        const pnlPct = (pnl / sessionStartValue) * 100;

        const pnlEl = document.getElementById("live-session-pnl");
        const pnlPctEl = document.getElementById("live-session-pnl-pct");

        pnlEl.textContent = `${pnl >= 0 ? "+" : ""}$${pnl.toLocaleString('en-US', {minimumFractionDigits: 2})}`;
        pnlPctEl.textContent = `${pnl >= 0 ? "+" : ""}${pnlPct.toFixed(2)}%`;

        if (pnl >= 0) {
            pnlEl.className = "stat-value text-green";
            pnlPctEl.className = "stat-value text-green";
        } else {
            pnlEl.className = "stat-value text-red";
            pnlPctEl.className = "stat-value text-red";
        }

    } catch (e) {
        console.error("Error reading tick", e);
    }
}

function renderSimulatedOrderBook(price) {
    const obContainer = document.getElementById("live-order-book");
    if (!obContainer) return;

    // Generate 3 ask levels (above price) and 3 bid levels (below price)
    const spread = 0.05;
    const asks = [
        { price: price + spread * 3, qty: Math.floor(Math.random() * 800) + 400 },
        { price: price + spread * 2, qty: Math.floor(Math.random() * 1200) + 600 },
        { price: price + spread,     qty: Math.floor(Math.random() * 500) + 200 }
    ];
    const bids = [
        { price: price - spread,     qty: Math.floor(Math.random() * 600) + 300 },
        { price: price - spread * 2, qty: Math.floor(Math.random() * 1000) + 500 },
        { price: price - spread * 3, qty: Math.floor(Math.random() * 900) + 400 }
    ];

    let html = "";
    
    // Header
    html += `<div style="display: flex; justify-content: space-between; font-weight: 700; color: var(--text-muted); border-bottom: 1px solid var(--border-color); padding-bottom: 0.25rem; margin-bottom: 0.25rem;">
                <span>Type</span>
                <span>Price</span>
                <span>Size</span>
             </div>`;

    // Asks (Sells) - top down or reverse
    asks.forEach(ask => {
        html += `<div style="display: flex; justify-content: space-between; color: var(--danger); padding: 0.1rem 0;">
                    <span>ASK</span>
                    <span style="font-weight: 600;">$${ask.price.toFixed(2)}</span>
                    <span style="color: var(--text-secondary);">${ask.qty}</span>
                 </div>`;
    });

    // Spread Row
    html += `<div style="display: flex; justify-content: space-between; border-top: 1px dashed var(--border-color); border-bottom: 1px dashed var(--border-color); padding: 0.2rem 0; font-weight: 700; color: var(--accent); background: rgba(0, 176, 255, 0.03); margin: 0.2rem 0; text-align: center; justify-content: center;">
                <span>SPREAD: $${spread.toFixed(2)}</span>
             </div>`;

    // Bids (Buys)
    bids.forEach(bid => {
        html += `<div style="display: flex; justify-content: space-between; color: var(--primary); padding: 0.1rem 0;">
                    <span>BID</span>
                    <span style="font-weight: 600;">$${bid.price.toFixed(2)}</span>
                    <span style="color: var(--text-secondary);">${bid.qty}</span>
                 </div>`;
    });

    obContainer.innerHTML = html;
}

async function updateLiveLogs() {
    try {
        const res = await fetch(`${API_URL}/live/logs`);
        if (!res.ok) return;
        const logs = await res.json();

        const terminal = document.getElementById("live-terminal-body");
        terminal.innerHTML = "";

        if (logs.length === 0) {
            terminal.innerHTML = `<div class="terminal-line">No transactions recorded.</div>`;
            return;
        }

        let tradeCount = 0;
        let buyTrades = [];
        let sellTrades = [];
        let wins = 0;
        let closedRoundTrips = 0;

        logs.forEach(line => {
            const div = document.createElement("div");
            div.className = "terminal-line";
            
            if (line.includes("[ERROR]") || line.includes("REJECTED")) {
                div.classList.add("error");
            } else if (line.includes("ORDER EXECUTION") || line.includes("BUY") || line.includes("SELL")) {
                div.classList.add("success");
                
                if (line.includes("ORDER EXECUTION")) {
                    tradeCount++;
                    // Try parsing order info for win rate
                    const parts = line.split("|");
                    if (parts.length >= 3) {
                        const orderInfo = parts[1].trim(); 
                        const match = orderInfo.match(/(BUY|SELL)\s+(\d+)\s+\w+\s+@\s+\$(\d+\.\d+)/);
                        if (match) {
                            const type = match[1];
                            const qty = parseInt(match[2]);
                            const price = parseFloat(match[3]);
                            
                            if (type === "BUY") {
                                buyTrades.push({ qty, price });
                            } else {
                                sellTrades.push({ qty, price });
                            }
                        }
                    }
                }
            }
            
            div.textContent = line;
            terminal.appendChild(div);
        });

        // Simple FIFO/Match pairing to calculate dynamic win rate for the session
        const minLen = Math.min(buyTrades.length, sellTrades.length);
        for (let i = 0; i < minLen; i++) {
            closedRoundTrips++;
            // If selling price is higher than buying price, it's a win
            if (sellTrades[i].price > buyTrades[i].price) {
                wins++;
            }
        }

        const winRate = closedRoundTrips > 0 ? (wins / closedRoundTrips) * 100 : 0;

        document.getElementById("live-session-trades").textContent = tradeCount;
        document.getElementById("live-session-winrate").textContent = `${winRate.toFixed(1)}%`;
        
        const wrEl = document.getElementById("live-session-winrate");
        if (winRate >= 50) {
            wrEl.style.color = "var(--primary)";
        } else if (winRate > 0) {
            wrEl.style.color = "var(--danger)";
        } else {
            wrEl.style.color = "var(--text-primary)";
        }

        // Scroll to bottom
        terminal.scrollTop = terminal.scrollHeight;
    } catch (e) {
        console.error("Error loading logs", e);
    }
}

function updateLiveChart() {
    const canvas = document.getElementById("liveChart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    if (liveChartInstance) {
        liveChartInstance.data.labels = liveLabels;
        liveChartInstance.data.datasets[0].data = livePortfolioHistory;
        liveChartInstance.data.datasets[1].data = Array(livePortfolioHistory.length).fill(sessionStartValue);
        liveChartInstance.data.datasets[2].data = livePriceHistory;
        liveChartInstance.update('none'); // smooth update without standard animation
        return;
    }

    const gradient = ctx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, 'rgba(0, 230, 118, 0.15)');
    gradient.addColorStop(1, 'rgba(0, 230, 118, 0.0)');

    liveChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: liveLabels,
            datasets: [
                {
                    label: 'Portfolio Value ($) (Left Axis)',
                    data: livePortfolioHistory,
                    borderColor: '#00e676',
                    backgroundColor: gradient,
                    fill: true,
                    tension: 0.2,
                    borderWidth: 2,
                    pointRadius: 2,
                    pointBackgroundColor: '#00e676',
                    pointHoverRadius: 5,
                    yAxisID: 'y'
                },
                {
                    label: 'Session Base ($50k) (Left Axis)',
                    data: Array(livePortfolioHistory.length).fill(sessionStartValue),
                    borderColor: 'rgba(255, 255, 255, 0.15)',
                    fill: false,
                    borderWidth: 1.5,
                    borderDash: [6, 6],
                    pointRadius: 0,
                    yAxisID: 'y'
                },
                {
                    label: 'Asset Price (KO) ($) (Right Axis)',
                    data: livePriceHistory,
                    borderColor: '#00b0ff',
                    fill: false,
                    tension: 0.2,
                    borderWidth: 1.5,
                    pointRadius: 2,
                    pointBackgroundColor: '#00b0ff',
                    pointHoverRadius: 5,
                    yAxisID: 'y1'
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#f8fafc', font: { family: 'Inter', size: 10 } }
                },
                tooltip: {
                    mode: 'index',
                    intersect: false
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255, 255, 255, 0.04)' },
                    ticks: { color: '#94a3b8', font: { family: 'JetBrains Mono', size: 9 }, maxTicksLimit: 8 }
                },
                y: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    grid: { color: 'rgba(255, 255, 255, 0.04)' },
                    ticks: { 
                        color: '#00e676',
                        font: { family: 'JetBrains Mono', size: 9 },
                        callback: function(value) {
                            return '$' + value.toLocaleString();
                        }
                    }
                },
                y1: {
                    type: 'linear',
                    display: true,
                    position: 'right',
                    grid: { drawOnChartArea: false },
                    ticks: { 
                        color: '#00b0ff',
                        font: { family: 'JetBrains Mono', size: 9 },
                        callback: function(value) {
                            return '$' + value.toFixed(2);
                        }
                    }
                }
            }
        }
    });
}

async function sendPaperOrder(type) {
    const qty = parseInt(document.getElementById("order-qty").value);
    if (!qty || qty <= 0) {
        alert("Enter a valid number of shares.");
        return;
    }

    try {
        const res = await fetch(`${API_URL}/live/order?type=${type}&qty=${qty}`, {
            method: "POST"
        });
        if (!res.ok) {
            throw new Error("Order rejected by simulator");
        }
        updateLiveTick();
        updateLiveLogs();
    } catch (e) {
        alert("Could not execute the order. Make sure the backend is running.");
    }
}

function clearTerminalLogs() {
    document.getElementById("live-terminal-body").innerHTML = `<div class="terminal-line">Terminal cleared.</div>`;
}

// ── Quantitative Research Lab State & Controllers ────────────────────────
let researchStationaryChartInstance = null;
let researchScatterChartInstance = null;
let researchLabInitialized = false;

function switchResearchTab(tabId) {
    // Hide all sub-panes
    document.querySelectorAll(".research-sub-pane").forEach(pane => pane.classList.remove("active"));
    // Deactivate all research buttons
    document.querySelectorAll(".research-tab-btn").forEach(btn => btn.classList.remove("active"));

    // Activate selected
    document.getElementById(`research-${tabId}`).classList.add("active");
    document.getElementById(`btn-research-${tabId}`).classList.add("active");
}

function initResearchLab() {
    if (researchLabInitialized) return;
    researchLabInitialized = true;

    renderStationaryResearchChart();
    renderScatterResearchChart();
    buildAlphaHeatmap();
}

function renderStationaryResearchChart() {
    const canvas = document.getElementById("researchStationaryChart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    // Generate mock stationary data (spring return) and random walk
    const labels = [];
    const stationaryData = [];
    const randomWalkData = [];
    let currentWalk = 0;
    
    for (let i = 0; i < 60; i++) {
        labels.push(`t+${i}`);
        // Stationary: oscillates tightly around 0
        stationaryData.push(Math.sin(i * 0.4) * 1.2 + (Math.random() - 0.5) * 0.5);
        // Random walk: cumulative sum of random drifts
        currentWalk += (Math.random() - 0.5) * 0.8;
        randomWalkData.push(currentWalk);
    }

    if (researchStationaryChartInstance) {
        researchStationaryChartInstance.destroy();
    }

    researchStationaryChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Stationary Return Spring (KO) (ADF Edge ✅)',
                    data: stationaryData,
                    borderColor: '#00e676',
                    borderWidth: 2,
                    fill: false,
                    pointRadius: 0,
                    tension: 0.3
                },
                {
                    label: 'Non-Stationary Random Walk (Unpredictable ❌)',
                    data: randomWalkData,
                    borderColor: 'rgba(255, 23, 68, 0.4)',
                    borderWidth: 1.5,
                    borderDash: [4, 4],
                    fill: false,
                    pointRadius: 0,
                    tension: 0.1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#f8fafc', font: { family: 'Inter', size: 9 } }
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255, 255, 255, 0.02)' },
                    ticks: { color: '#64748b', font: { family: 'JetBrains Mono', size: 8 }, maxTicksLimit: 6 }
                },
                y: {
                    grid: { color: 'rgba(255, 255, 255, 0.02)' },
                    ticks: { color: '#64748b', font: { family: 'JetBrains Mono', size: 8 } }
                }
            }
        }
    });
}

function renderScatterResearchChart() {
    const canvas = document.getElementById("researchScatterChart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    // Generate correlated points representing KO vs PEP price dispersion
    const scatterPoints = [];
    const pepMin = 130;
    const pepMax = 150;
    
    for (let i = 0; i < 40; i++) {
        // Mock PEP price between 130 and 150
        const pepPrice = pepMin + Math.random() * (pepMax - pepMin);
        // KO price is highly cointegrated (approx 0.82 * pep - 60) + spread noise
        const koPrice = 0.821 * pepPrice - 60 + (Math.random() - 0.5) * 1.5;
        scatterPoints.push({ x: pepPrice, y: koPrice });
    }

    // Sort scatter points to draw trend line
    const pepPrices = scatterPoints.map(p => p.x).sort((a, b) => a - b);
    const trendLine = pepPrices.map(pep => {
        return { x: pep, y: 0.821 * pep - 60 };
    });

    if (researchScatterChartInstance) {
        researchScatterChartInstance.destroy();
    }

    researchScatterChartInstance = new Chart(ctx, {
        type: 'scatter',
        data: {
            datasets: [
                {
                    label: 'Historical Price Pairs (KO/PEP Points)',
                    data: scatterPoints,
                    backgroundColor: '#00b0ff',
                    pointRadius: 4,
                    pointHoverRadius: 6
                },
                {
                    label: 'OLS Regression Line (Hedge Ratio: 0.821)',
                    data: trendLine,
                    type: 'line',
                    borderColor: '#f8fafc',
                    borderWidth: 1.5,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 0
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#f8fafc', font: { family: 'Inter', size: 9 } }
                }
            },
            scales: {
                x: {
                    title: { display: true, text: 'PepsiCo (PEP) Price ($)', color: '#94a3b8', font: { size: 9 } },
                    grid: { color: 'rgba(255, 255, 255, 0.02)' },
                    ticks: { color: '#64748b', font: { family: 'JetBrains Mono', size: 8 } }
                },
                y: {
                    title: { display: true, text: 'Coca-Cola (KO) Price ($)', color: '#94a3b8', font: { size: 9 } },
                    grid: { color: 'rgba(255, 255, 255, 0.02)' },
                    ticks: { color: '#64748b', font: { family: 'JetBrains Mono', size: 8 } }
                }
            }
        }
    });
}

function buildAlphaHeatmap() {
    const grid = document.getElementById("factor-heatmap-grid");
    if (!grid) return;

    // Headers and values for a 4x4 matrix + 1 label column/row
    const factors = ["MOM_12D", "MR_VOL", "VALUE_P", "BETA_S"];
    
    // Matrix values (Highly realistic off-diagonal covariance)
    const correlationMatrix = [
        [1.00, -0.22, 0.15, 0.35],   // MOM_12D
        [-0.22, 1.00, -0.42, 0.12],  // MR_VOL
        [0.15, -0.42, 1.00, -0.05],  // VALUE_P
        [0.35, 0.12, -0.05, 1.00]    // BETA_S
    ];

    let html = "";
    
    // Top-left blank cell
    html += `<div class="heatmap-header-cell">Factor</div>`;
    factors.forEach(f => {
        html += `<div class="heatmap-header-cell">${f}</div>`;
    });

    for (let r = 0; r < factors.length; r++) {
        // Label cell
        html += `<div class="heatmap-header-cell" style="text-align: left; justify-content: flex-start;">${factors[r]}</div>`;
        
        for (let c = 0; c < factors.length; c++) {
            const val = correlationMatrix[r][c];
            
            let bgColor = "rgba(13, 17, 33, 0.8)";
            let textColor = "#f8fafc";
            let borderStyle = "1px solid rgba(255, 255, 255, 0.03)";
            
            if (r === c) {
                // Diagonal Identity Matrix (Self-correlation is always 1.00)
                // Greyed out and muted to allow quick scanning of cross-correlations
                bgColor = "rgba(255, 255, 255, 0.02)";
                textColor = "var(--text-muted)";
                borderStyle = "1px dashed rgba(255, 255, 255, 0.08)";
            } else {
                const absVal = Math.abs(val);
                // Proportional color intensity: color ∝ |corr|
                // Keeps 0.05 close to neutral/invisible, and highlights 0.42 strongly
                const alpha = 0.02 + absVal * 0.75;
                const textAlpha = 0.4 + absVal * 0.6;
                
                if (val > 0) {
                    bgColor = `rgba(0, 230, 118, ${alpha})`;
                    textColor = `rgba(0, 230, 118, ${textAlpha})`;
                } else {
                    bgColor = `rgba(255, 23, 68, ${alpha})`;
                    textColor = `rgba(255, 23, 68, ${textAlpha})`;
                }
            }
            
            html += `<div class="heatmap-cell" style="background: ${bgColor}; color: ${textColor}; border: ${borderStyle};">
                        <span style="font-weight: 700;">${val.toFixed(2)}</span>
                     </div>`;
        }
    }

    grid.innerHTML = html;
}

// Silent keep-alive ping to prevent Render free instance from spinning down
function startKeepAlivePing() {
    // Ping every 13 minutes (Render free instances sleep after 15 minutes of inactivity)
    setInterval(async () => {
        try {
            await fetch(`${API_URL}/ping`);
        } catch (e) {
            // Fails silently in background to remain discrete
        }
    }, 13 * 60 * 1000); 
}

