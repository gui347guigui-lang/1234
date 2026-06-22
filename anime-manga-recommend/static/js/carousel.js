// ─── Homepage 3-Image Carousel ───
let carouselItems = [];
let currentSlide = 0;
let carouselTimer = null;
const CAROUSEL_VISIBLE = 3; // left, center, right

function proxyImage(url) {
    if (!url) return '';
    return '/api/image_proxy?url=' + encodeURIComponent(url);
}

async function initCarousel() {
    try {
        const res = await fetch('/api/anime/carousel?limit=10');
        carouselItems = await res.json();

        if (!carouselItems || carouselItems.length === 0) {
            document.getElementById('heroCarousel').innerHTML = '<div class="carousel-overlay"><div class="carousel-content"><h1 class="hero-title">探索动漫世界</h1><p class="hero-subtitle">基于Bilibili海量数据的智能推荐系统</p><div class="hero-actions"><a href="/anime" class="btn btn-primary btn-lg">浏览动画</a><a href="/manga" class="btn btn-outline btn-lg">浏览漫画</a></div></div></div>';
            return;
        }

        const track = document.getElementById('carouselTrack');
        const dots = document.getElementById('carouselDots');

        track.innerHTML = carouselItems.map((item, i) => `
            <div class="carousel-item ${i === 0 ? 'active' : ''}" data-index="${i}" onclick="window.location.href='/anime/${item.id}'">
                <div class="carousel-img-wrap" style="background-image: url('${proxyImage(item.cover_url)}')">
                    <img src="${proxyImage(item.cover_url)}" alt="${item.name}" loading="lazy" 
                         onerror="this.parentElement.innerHTML='<div class=\\'carousel-img-fallback\\'></div>'">
                </div>
                <div class="carousel-item-overlay">
                    <h3>${item.name}</h3>
                    <span>⭐ ${item.rating || '暂无'}</span>
                </div>
            </div>
        `).join('');

        dots.innerHTML = carouselItems.map((_, i) => `
            <span class="carousel-dot ${i === 0 ? 'active' : ''}" onclick="goToSlide(${i})"></span>
        `).join('');

        updateCarouselLayout();
        startCarouselAuto();
    } catch(e) { console.error('Carousel init failed:', e); }
}

function startCarouselAuto() {
    if (carouselTimer) clearInterval(carouselTimer);
    carouselTimer = setInterval(() => moveCarousel(1), 5000);
}

function moveCarousel(direction) {
    const total = carouselItems.length;
    if (total === 0) return;
    currentSlide = ((currentSlide + direction) % total + total) % total;
    updateCarouselLayout();
    startCarouselAuto();
}

function goToSlide(index) {
    currentSlide = index;
    updateCarouselLayout();
    startCarouselAuto();
}

function updateCarouselLayout() {
    const track = document.getElementById('carouselTrack');
    if (!track) return;

    const total = carouselItems.length;
    const items = document.querySelectorAll('.carousel-item');

    // Calculate which 3 items to show: left, center (main), right
    const centerIdx = currentSlide;
    const leftIdx = ((centerIdx - 1) % total + total) % total;
    const rightIdx = (centerIdx + 1) % total;

    items.forEach((el, i) => {
        el.classList.remove('active', 'left', 'right', 'hidden');
        if (i === centerIdx) {
            el.classList.add('active');
        } else if (i === leftIdx) {
            el.classList.add('left');
        } else if (i === rightIdx) {
            el.classList.add('right');
        } else {
            el.classList.add('hidden');
        }
    });

    document.querySelectorAll('.carousel-dot').forEach((el, i) => {
        el.classList.toggle('active', i === currentSlide);
    });
}

document.addEventListener('DOMContentLoaded', initCarousel);
