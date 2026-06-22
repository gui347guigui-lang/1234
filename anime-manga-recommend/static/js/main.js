// ─── Image Proxy Helper ───
function proxyImage(url) {
    if (!url) return '';
    return '/api/image_proxy?url=' + encodeURIComponent(url);
}

// ─── Theme Toggle ───
function toggleTheme() {
    const body = document.body;
    const isLight = body.classList.toggle('light-theme');
    localStorage.setItem('theme', isLight ? 'light' : 'dark');
    updateThemeIcon();
}

function updateThemeIcon() {
    const isLight = document.body.classList.contains('light-theme');
    const btn = document.getElementById('themeToggle');
    if (btn) {
        btn.innerHTML = isLight
            ? '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" stroke="none"><path d="M12 2 C12 2 9.5 8 7 10 C4.5 12 2 12.5 2 12.5 C2 12.5 5 13 7 15 C9 17 12 22 12 22 C12 22 15 17 17 15 C19 13 22 12.5 22 12.5 C22 12.5 19.5 12 17 10 C14.5 8 12 2 12 2Z" opacity="0.9"/></svg>'
            : '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2 C12 2 9.5 8 7 10 C4.5 12 2 12.5 2 12.5 C2 12.5 5 13 7 15 C9 17 12 22 12 22 C12 22 15 17 17 15 C19 13 22 12.5 22 12.5 C22 12.5 19.5 12 17 10 C14.5 8 12 2 12 2Z" opacity="0.8"/><path d="M12 6 C12 6 11 10 10 12" stroke-width="0.8" opacity="0.4"/><path d="M12 6 C12 6 13 10 14 12" stroke-width="0.8" opacity="0.4"/><path d="M8 11 C8 11 11 12 12 13" stroke-width="0.8" opacity="0.4"/><path d="M16 11 C16 11 13 12 12 13" stroke-width="0.8" opacity="0.4"/><path d="M12 18 C12 18 10 15 11 14" stroke-width="0.8" opacity="0.4"/><path d="M12 18 C12 18 14 15 13 14" stroke-width="0.8" opacity="0.4"/></svg>';
    }
}

function loadTheme() {
    const saved = localStorage.getItem('theme');
    if (saved === 'light') {
        document.body.classList.add('light-theme');
    }
    updateThemeIcon();
}

// ─── Auth Module ───
let currentUser = null;

async function checkAuth() {
    try {
        const res = await fetch('/api/me');
        const data = await res.json();
        if (data.user) {
            currentUser = data.user;
            document.getElementById('loginBtn').style.display = 'none';
            const userMenu = document.getElementById('userMenu');
            userMenu.style.display = 'flex';
            document.getElementById('usernameDisplay').textContent = data.user.username;
        }
    } catch(e) { console.error('Auth check failed:', e); }
}

async function handleLogin(e) {
    e.preventDefault();
    const username = document.getElementById('loginUsername').value;
    const password = document.getElementById('loginPassword').value;
    const errEl = document.getElementById('loginError');

    try {
        const res = await fetch('/api/login', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({username, password})
        });
        const data = await res.json();
        if (res.ok) {
            currentUser = data.user;
            document.getElementById('loginBtn').style.display = 'none';
            document.getElementById('userMenu').style.display = 'flex';
            document.getElementById('usernameDisplay').textContent = data.user.username;
            hideAuthModal();
            document.getElementById('loginForm').reset();
            errEl.textContent = '';
        } else {
            errEl.textContent = data.error || '登录失败';
        }
    } catch(e) {
        errEl.textContent = '网络错误';
    }
}

async function handleRegister(e) {
    e.preventDefault();
    const username = document.getElementById('registerUsername').value;
    const password = document.getElementById('registerPassword').value;
    const errEl = document.getElementById('registerError');

    if (password.length < 4) {
        errEl.textContent = '密码至少4位';
        return;
    }

    try {
        const res = await fetch('/api/register', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({username, password})
        });
        const data = await res.json();
        if (res.ok) {
            currentUser = data.user;
            document.getElementById('loginBtn').style.display = 'none';
            document.getElementById('userMenu').style.display = 'flex';
            document.getElementById('usernameDisplay').textContent = data.user.username;
            hideAuthModal();
            document.getElementById('registerForm').reset();
            errEl.textContent = '';
        } else {
            errEl.textContent = data.error || '注册失败';
        }
    } catch(e) {
        errEl.textContent = '网络错误';
    }
}

async function logout() {
    try {
        await fetch('/api/logout', {method: 'POST'});
        currentUser = null;
        document.getElementById('loginBtn').style.display = '';
        document.getElementById('userMenu').style.display = 'none';
    } catch(e) { console.error('Logout failed:', e); }
}

function showAuthModal() {
    switchAuthTab('login');
    const loginForm = document.getElementById('loginForm');
    const registerForm = document.getElementById('registerForm');
    if (loginForm) loginForm.reset();
    if (registerForm) registerForm.reset();
    document.getElementById('authModal').classList.add('active');
    document.body.style.overflow = 'hidden';
}

function hideAuthModal() {
    document.getElementById('authModal').classList.remove('active');
    document.getElementById('loginError').textContent = '';
    document.getElementById('registerError').textContent = '';
    document.body.style.overflow = '';
}

function switchAuthTab(tab) {
    document.querySelectorAll('.auth-tab').forEach(t => t.classList.toggle('active', t.dataset.tab === tab));
    document.getElementById('loginForm').style.display = tab === 'login' ? '' : 'none';
    document.getElementById('registerForm').style.display = tab === 'register' ? '' : 'none';
}

// ─── Rating Module ───
let ratingData = {};

function showRatingModal(itemType, itemId, itemName) {
    if (!currentUser) {
        showAuthModal();
        return;
    }
    ratingData = {item_type: itemType, item_id: itemId};
    document.getElementById('ratingTitle').textContent = '为《' + itemName + '》评分';
    document.getElementById('ratingValue').textContent = '0 / 10';
    document.querySelectorAll('.star').forEach(s => s.classList.remove('active'));
    document.getElementById('ratingModal').classList.add('active');
    document.body.style.overflow = 'hidden';
}

function hideRatingModal() {
    document.getElementById('ratingModal').classList.remove('active');
    document.body.style.overflow = '';
}

document.addEventListener('DOMContentLoaded', () => {
    const stars = document.querySelectorAll('.star');
    stars.forEach(star => {
        star.addEventListener('click', () => {
            const val = parseInt(star.dataset.value);
            stars.forEach(s => s.classList.toggle('active', parseInt(s.dataset.value) <= val));
            document.getElementById('ratingValue').textContent = val + ' / 10';
            ratingData.rating = val;
        });
        star.addEventListener('mouseenter', () => {
            const val = parseInt(star.dataset.value);
            stars.forEach(s => s.classList.toggle('active', parseInt(s.dataset.value) <= val));
        });
        star.addEventListener('mouseleave', () => {
            const activeVal = ratingData.rating || 0;
            stars.forEach(s => s.classList.toggle('active', parseInt(s.dataset.value) <= activeVal));
        });
    });
});

async function submitRating() {
    if (!ratingData.rating) {
        alert('请先选择评分');
        return;
    }
    try {
        const res = await fetch('/api/rate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                item_id: ratingData.item_id,
                item_type: ratingData.item_type,
                rating: ratingData.rating
            })
        });
        if (res.ok) {
            hideRatingModal();
            alert('评分成功！感谢你的评价 🎉');
        } else {
            const data = await res.json();
            alert(data.error || '评分失败');
        }
    } catch(e) {
        alert('网络错误');
    }
}

// ─── Card Creator ───
function createCard(item, itemType) {
    const coverUrl = item.cover_url || '';
    const name = item.name || '未知';
    const rating = item.rating || '';
    const detailUrl = '/' + itemType + '/' + item.id;
    const typeLabel = itemType === 'anime' ? '动画' : '漫画';
    const proxiedCover = proxyImage(coverUrl);

    let infoLine = '';
    if (itemType === 'anime') {
        infoLine = item.plays || '';
    } else {
        infoLine = item.author || item.region || '';
    }

    const metaHtml = itemType === 'anime'
        ? '<span class="card-rating">⭐ ' + (rating || '暂无') + '</span>' + (infoLine ? '<span>' + infoLine.substring(0, 20) + '</span>' : '')
        : (infoLine ? '<span>' + infoLine.substring(0, 28) + '</span>' : '');

    return '<div class="card" onclick="window.location.href=\'' + detailUrl + '\'">'
        + '<div class="card-type-badge">' + typeLabel + '</div>'
        + '<img class="card-cover" src="' + proxiedCover + '" alt="' + name + '" loading="lazy" '
        + 'onerror="this.src=\'data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 200 280%22><rect fill=%22%231a1a3e%22 width=%22200%22 height=%22280%22/><text x=%22100%22 y=%22140%22 text-anchor=%22middle%22 fill=%22%23606080%22 font-size=%2214%22>暂无图片</text></svg>\'" '
        + 'loading="lazy">'
        + '<div class="card-body">'
        + '<div class="card-title">' + name + '</div>'
        + '<div class="card-meta">'
        + metaHtml
        + '</div></div></div>';
}

// ─── Pagination ───
function renderPagination(containerId, total, page, perPage, callback) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const totalPages = Math.ceil(total / perPage);
    if (totalPages <= 1) { container.innerHTML = ''; return; }

    let html = '';
    const range = 3;
    const start = Math.max(1, page - range);
    const end = Math.min(totalPages, page + range);

    if (page > 1) html += '<button class="page-btn" onclick="' + callback.name + '(' + (page-1) + ')">上一页</button>';
    if (start > 1) html += '<button class="page-btn" onclick="' + callback.name + '(1)">1</button>';
    if (start > 2) html += '<span class="page-btn" style="border:none;cursor:default">...</span>';

    for (let i = start; i <= end; i++) {
        html += '<button class="page-btn ' + (i === page ? 'active' : '') + '" onclick="' + callback.name + '(' + i + ')">' + i + '</button>';
    }

    if (end < totalPages - 1) html += '<span class="page-btn" style="border:none;cursor:default">...</span>';
    if (end < totalPages) html += '<button class="page-btn" onclick="' + callback.name + '(' + totalPages + ')">' + totalPages + '</button>';
    if (page < totalPages) html += '<button class="page-btn" onclick="' + callback.name + '(' + (page+1) + ')">下一页</button>';

    container.innerHTML = html;
}

// ─── Homepage Data Loaders ───
async function loadFeaturedAnime() {
    try {
        const res = await fetch('/api/anime/popular?limit=12');
        const items = await res.json();
        const grid = document.getElementById('featuredAnime');
        grid.innerHTML = items.map(item => createCard(item, 'anime')).join('');
    } catch(e) { console.error(e); }
}

async function loadFeaturedManga() {
    try {
        const res = await fetch('/api/manga/featured?limit=12');
        const items = await res.json();
        const grid = document.getElementById('featuredManga');
        grid.innerHTML = items.map(item => createCard(item, 'manga')).join('');
    } catch(e) { console.error(e); }
}

async function loadTopRated() {
    try {
        const res = await fetch('/api/anime/top_random?limit=12');
        const items = await res.json();
        const grid = document.getElementById('topRatedAnime');
        grid.innerHTML = items.map(item => createCard(item, 'anime')).join('');
    } catch(e) { console.error(e); }
}

// ─── Init ───
document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
    loadTheme();
});

// Close modals on escape key
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        hideAuthModal();
        hideRatingModal();
    }
});
