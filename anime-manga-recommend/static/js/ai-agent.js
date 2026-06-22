// Global AI functions (available for inline onclick)
var isAIChatOpen = false;
var isAIThinking = false;
var dragMoved = false;

function toggleAIChat() {
    isAIChatOpen = !isAIChatOpen;
    var chat = document.getElementById("aiChat");
    if (!chat) return;
    chat.style.display = isAIChatOpen ? "flex" : "none";
    if (isAIChatOpen) {
        var inp = document.getElementById("aiInput");
        if (inp) setTimeout(function(){inp.focus();}, 100);
    }
}

function addMsg(text, isUser) {
    var m = document.getElementById("aiMessages");
    if (!m) return;
    var d = document.createElement("div");
    d.className = "ai-message " + (isUser ? "ai-user" : "ai-bot");
    d.textContent = text;
    m.appendChild(d);
    m.scrollTop = m.scrollHeight;
}

function showTyping() {
    var m = document.getElementById("aiMessages");
    if (!m) return;
    var el = document.getElementById("aiTyping");
    if (el) el.remove();
    var d = document.createElement("div");
    d.className = "typing-indicator";
    d.id = "aiTyping";
    d.innerHTML = "<span></span><span></span><span></span>";
    m.appendChild(d);
    m.scrollTop = m.scrollHeight;
}

function hideTyping() {
    var el = document.getElementById("aiTyping");
    if (el) el.remove();
}

async function askAI() {
    var input = document.getElementById("aiInput");
    if (!input) return;
    var q = input.value.trim();
    if (!q || isAIThinking) return;
    if (!isAIChatOpen) toggleAIChat();
    addMsg(q, true);
    input.value = "";
    isAIThinking = true;
    showTyping();
    try {
        var res = await fetch("/api/ai/ask", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({question: q})
        });
        var data = await res.json();
        hideTyping();
        addMsg(data.answer || "抱歉，没有找到相关信息。", false);
    } catch(e) {
        hideTyping();
        addMsg("网络错误，请稍后再试。", false);
    }
    isAIThinking = false;
}

// Settings
var AI_PRESETS = {
    openai: {url: "https://api.openai.com/v1/chat/completions", model: "gpt-3.5-turbo"},
    deepseek: {url: "https://api.deepseek.com/v1/chat/completions", model: "deepseek-chat"},
    moonshot: {url: "https://api.moonshot.cn/v1/chat/completions", model: "moonshot-v1-8k"},
    qwen: {url: "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", model: "qwen-turbo"},
    zhipu: {url: "https://open.bigmodel.cn/api/paas/v4/chat/completions", model: "glm-4-flash"}
};

function showAISettings() {
    var m = document.getElementById("aiSettingsModal");
    if (m) { m.classList.add("active"); loadAISettings(); }
}
function hideAISettings() {
    var m = document.getElementById("aiSettingsModal");
    if (m) m.classList.remove("active");
}

async function loadAISettings() {
    try {
        var r = await fetch("/api/ai/settings");
        var d = await r.json();
        document.getElementById("aiApiUrl").value = d.api_url || "";
        document.getElementById("aiModel").value = d.model || "";
        var keyInput = document.getElementById("aiApiKey");
        keyInput.value = "";
        keyInput.placeholder = d.api_key_prefix ? "已设置: " + d.api_key_prefix + "（输入新 Key 可替换）" : "输入 API Key";
        var clearInput = document.getElementById("aiClearApiKey");
        if (clearInput) clearInput.checked = false;
    } catch(e) {}
}

function applyAIPreset() {
    var sel = document.getElementById("aiPreset");
    if (!sel) return;
    var p = AI_PRESETS[sel.value];
    if (!p) return;
    document.getElementById("aiApiUrl").value = p.url;
    document.getElementById("aiModel").value = p.model;
}

async function saveAISettings() {
    var btn = document.getElementById("aiSettingsSave");
    if (!btn) return;
    btn.disabled = true;
    var origText = btn.textContent;
    btn.textContent = "保存中...";
    try {
        var config = {
            api_url: document.getElementById("aiApiUrl").value.trim(),
            model: document.getElementById("aiModel").value.trim(),
            clear_api_key: document.getElementById("aiClearApiKey") && document.getElementById("aiClearApiKey").checked
        };
        var key = document.getElementById("aiApiKey").value.trim();
        if (key) config.api_key = key;
        var r = await fetch("/api/ai/settings", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(config)
        });
        var d = await r.json();
        if (r.ok) {
            var keyInput = document.getElementById("aiApiKey");
            keyInput.value = "";
            keyInput.placeholder = d.config && d.config.api_key_prefix ? "已设置: " + d.config.api_key_prefix + "（输入新 Key 可替换）" : "输入 API Key";
            var clearInput = document.getElementById("aiClearApiKey");
            if (clearInput) clearInput.checked = false;
            alert(d.message || "设置已保存！");
            hideAISettings();
        }
        else { alert(d.error || "保存失败"); }
    } catch(e) { alert("网络错误"); }
    btn.disabled = false;
    btn.textContent = origText;
}

// Drag functionality
(function() {
    var ball = document.getElementById("aiBall");
    var agent = document.getElementById("aiAgent");
    if (!ball || !agent) return;

    var startX, startY, offsetX, offsetY;
    dragMoved = false;

    ball.addEventListener("mousedown", function(e) {
        var rect = ball.getBoundingClientRect();
        offsetX = e.clientX - rect.left;
        offsetY = e.clientY - rect.top;
        startX = e.clientX;
        startY = e.clientY;
        dragMoved = false;

        function onMove(ev) {
            if (Math.abs(ev.clientX - startX) > 5 || Math.abs(ev.clientY - startY) > 5) {
                dragMoved = true;
            }
            if (dragMoved) {
                var l = ev.clientX - offsetX;
                var t = ev.clientY - offsetY;
                var mx = window.innerWidth - rect.width;
                var my = window.innerHeight - rect.height;
                agent.style.left = Math.max(0, Math.min(l, mx)) + "px";
                agent.style.right = "auto";
                agent.style.top = Math.max(0, Math.min(t, my)) + "px";
                agent.style.bottom = "auto";
            }
        }
        function onUp() {
            document.removeEventListener("mousemove", onMove);
            document.removeEventListener("mouseup", onUp);
        }
        document.addEventListener("mousemove", onMove);
        document.addEventListener("mouseup", onUp);
    });

    // Touch
    ball.addEventListener("touchstart", function(e) {
        var touch = e.touches[0];
        var rect = ball.getBoundingClientRect();
        offsetX = touch.clientX - rect.left;
        offsetY = touch.clientY - rect.top;
        startX = touch.clientX;
        startY = touch.clientY;
        dragMoved = false;

        function onMove(ev) {
            ev.preventDefault();
            var t = ev.touches[0];
            if (Math.abs(t.clientX - startX) > 5 || Math.abs(t.clientY - startY) > 5) {
                dragMoved = true;
            }
            if (dragMoved) {
                var l = t.clientX - offsetX;
                var t2 = t.clientY - offsetY;
                var mx = window.innerWidth - rect.width;
                var my = window.innerHeight - rect.height;
                agent.style.left = Math.max(0, Math.min(l, mx)) + "px";
                agent.style.right = "auto";
                agent.style.top = Math.max(0, Math.min(t2, my)) + "px";
                agent.style.bottom = "auto";
            }
        }
        function onEnd() {
            document.removeEventListener("touchmove", onMove);
            document.removeEventListener("touchend", onEnd);
        }
        document.addEventListener("touchmove", onMove, {passive: false});
        document.addEventListener("touchend", onEnd);
    }, {passive: true});

    // Close chat when clicking outside
    document.addEventListener("click", function(e) {
        if (isAIChatOpen && !dragMoved) {
            var chat = document.getElementById("aiChat");
            if (chat && ball && !chat.contains(e.target) && !ball.contains(e.target)) {
                toggleAIChat();
            }
        }
    });

    // Enter key for input
    var input = document.getElementById("aiInput");
    if (input) {
        input.addEventListener("keydown", function(e) {
            if (e.key === "Enter") askAI();
        });
    }
})();
