/* =====================================================
   Prime Wash VIP — Main JavaScript
   Theme Toggle | Language Toggle | Scroll Effects
   ===================================================== */

// ===== THEME =====
const html = document.documentElement;

function applyTheme(t) {
  html.setAttribute('data-theme', t);
  document.querySelectorAll('[data-theme-icon]').forEach(el => {
    el.textContent = t === 'light' ? '🌙' : '☀️';
  });
}

function toggleTheme() {
  const cur = html.getAttribute('data-theme') || 'dark';
  applyTheme(cur === 'dark' ? 'light' : 'dark');
}

// ===== LANGUAGE =====
const langKey = 'pw-lang';
let currentLang = localStorage.getItem(langKey) || 'ar';

function applyLang(lang) {
  currentLang = lang;
  document.querySelectorAll('[data-ar]').forEach(el => {
    el.textContent = lang === 'ar' ? el.dataset.ar : el.dataset.en;
  });
  document.querySelectorAll('[data-lang-btn]').forEach(btn => {
    btn.textContent = lang === 'ar' ? 'EN' : 'عربي';
  });
  html.setAttribute('lang', lang);
  html.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
}

function toggleLang() {
  const next = currentLang === 'ar' ? 'en' : 'ar';
  localStorage.setItem(langKey, next);
  applyLang(next);
}

// ===== NAVBAR SCROLL =====
function handleScroll() {
  const nav = document.querySelector('.navbar');
  if (nav) {
    nav.classList.toggle('scrolled', window.scrollY > 50);
  }
}

// ===== MOBILE NAV =====
function initMobileNav() {
  const toggle = document.getElementById('mobile-nav-toggle');
  const links = document.querySelector('.nav-links');
  if (toggle && links) {
    toggle.addEventListener('click', () => links.classList.toggle('open'));
  }
}

// ===== ADMIN SIDEBAR =====
function initSidebar() {
  const toggle = document.getElementById('sidebar-toggle');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebar-overlay');
  if (!toggle || !sidebar) return;
  toggle.addEventListener('click', () => {
    sidebar.classList.toggle('open');
    overlay && overlay.classList.toggle('open');
  });
  overlay && overlay.addEventListener('click', () => {
    sidebar.classList.remove('open');
    overlay.classList.remove('open');
  });
}

// ===== MODALS =====
function openModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.add('open');
}
function closeModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.remove('open');
}
function initModals() {
  document.querySelectorAll('[data-modal]').forEach(btn => {
    btn.addEventListener('click', () => openModal(btn.dataset.modal));
  });
  document.querySelectorAll('[data-close-modal]').forEach(btn => {
    btn.addEventListener('click', () => closeModal(btn.dataset.closeModal || btn.closest('.modal-overlay')?.id));
  });
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', e => {
      if (e.target === overlay) overlay.classList.remove('open');
    });
  });
}

// ===== TOAST =====
function showToast(msg, type = 'success', duration = 3000) {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = msg;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), duration);
}

// ===== CONFIRM DELETE =====
function confirmAction(msg, formId) {
  if (confirm(msg || 'هل أنت متأكد؟')) {
    if (formId) document.getElementById(formId)?.submit();
    return true;
  }
  return false;
}

// ===== SCROLL ANIMATIONS =====
function initScrollAnim() {
  if (!window.IntersectionObserver) return;
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        e.target.style.opacity = '1';
        e.target.style.transform = 'translateY(0)';
        observer.unobserve(e.target);
      }
    });
  }, { threshold: 0.1 });
  document.querySelectorAll('.anim-up').forEach(el => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(30px)';
    el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
    observer.observe(el);
  });
}

// ===== COPY TO CLIPBOARD =====
function copyText(text, label) {
  navigator.clipboard.writeText(text).then(() => {
    showToast((label || 'تم النسخ') + ' ✓');
  }).catch(() => {
    showToast('فشل النسخ', 'error');
  });
}

// ===== COUNTDOWN / TIMER =====
function initCountdowns() {
  document.querySelectorAll('[data-countdown]').forEach(el => {
    const target = new Date(el.dataset.countdown);
    function update() {
      const diff = target - new Date();
      if (diff <= 0) { el.textContent = 'منتهي'; return; }
      const d = Math.floor(diff / 86400000);
      const h = Math.floor((diff % 86400000) / 3600000);
      const m = Math.floor((diff % 3600000) / 60000);
      el.textContent = `${d}د ${h}س ${m}د`;
    }
    update();
    setInterval(update, 60000);
  });
}

// ===== INIT =====
document.addEventListener('DOMContentLoaded', () => {
  // Theme — use server-rendered data-theme as source of truth (set by admin in settings)
  const serverTheme = html.getAttribute('data-theme') || 'dark';
  applyTheme(serverTheme);

  // Lang
  const savedLang = localStorage.getItem(langKey) || 'ar';
  applyLang(savedLang);

  // Theme toggle buttons
  document.querySelectorAll('[data-toggle-theme]').forEach(btn => {
    btn.addEventListener('click', toggleTheme);
  });

  // Lang toggle buttons
  document.querySelectorAll('[data-toggle-lang]').forEach(btn => {
    btn.addEventListener('click', toggleLang);
  });

  // Scroll
  window.addEventListener('scroll', handleScroll, { passive: true });
  handleScroll();

  initMobileNav();
  initSidebar();
  initModals();
  initScrollAnim();
  initCountdowns();

  // Auto-dismiss alerts
  document.querySelectorAll('[data-auto-dismiss]').forEach(el => {
    setTimeout(() => {
      el.style.transition = 'opacity 0.4s';
      el.style.opacity = '0';
      setTimeout(() => el.remove(), 400);
    }, parseInt(el.dataset.autoDismiss) || 4000);
  });
});

// ===== EXPOSE GLOBALS =====
window.PW = { openModal, closeModal, showToast, confirmAction, copyText, toggleTheme, toggleLang };
