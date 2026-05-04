'use strict';

/* ─────────────────────────────────────────
HAMBURGER / MOBILE MENU
───────────────────────────────────────── */
const ham        = document.getElementById('ham');
const mobileMenu = document.getElementById('mobileMenu');

ham.addEventListener('click', () => {
ham.classList.toggle('open');
mobileMenu.classList.toggle('open');
});

// Close on any link tap
mobileMenu.querySelectorAll('a').forEach(a =>
a.addEventListener('click', () => {
    ham.classList.remove('open');
    mobileMenu.classList.remove('open');
})
);

/* ─────────────────────────────────────────
HERO CAROUSEL
───────────────────────────────────────── */
const track  = document.getElementById('cTrack');
const dots   = [...document.querySelectorAll('.c-dot')];
const slides = document.querySelectorAll('.carousel-slide');
const TOTAL  = slides.length;
let cur      = 0;
let timer;

function goTo(idx) {
cur = (idx + TOTAL) % TOTAL;
track.style.transform = `translateX(-${cur * 100}%)`;
dots.forEach((d, i) => d.classList.toggle('active', i === cur));
}

dots.forEach(d => d.addEventListener('click', () => { reset(); goTo(+d.dataset.i); }));

// Touch / swipe
let tx = 0;
track.addEventListener('touchstart', e => { tx = e.touches[0].clientX; }, { passive: true });
track.addEventListener('touchend',   e => {
const dx = e.changedTouches[0].clientX - tx;
if (Math.abs(dx) > 48) { reset(); goTo(dx < 0 ? cur + 1 : cur - 1); }
}, { passive: true });

// Auto-advance every 5 s
function startAuto() { timer = setInterval(() => goTo(cur + 1), 5000); }
function reset()      { clearInterval(timer); startAuto(); }
startAuto();

/* ─────────────────────────────────────────
KEYBOARD ACCESSIBILITY — arrow keys on carousel
───────────────────────────────────────── */
document.querySelector('.hero').addEventListener('keydown', e => {
if (e.key === 'ArrowLeft')  { reset(); goTo(cur - 1); }
if (e.key === 'ArrowRight') { reset(); goTo(cur + 1); }
});