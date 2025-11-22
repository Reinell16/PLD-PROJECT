let lastScroll = 0;
const navbar = document.querySelector('.navbar');
const backToTop = document.getElementById('backToTop');

// Scroll functions
window.addEventListener('scroll', () => {
    let currentScroll = window.pageYOffset;
    
    // Navbar hide/show
    if (currentScroll > lastScroll && currentScroll > 100) {
        navbar.style.top = '-100px';
    } else {
        navbar.style.top = '0';
    }
    lastScroll = currentScroll;
    
    // Back to top button
    backToTop.style.display = currentScroll > 300 ? 'block' : 'none';
    
    // Navbar background on scroll
    if (currentScroll > 50) {
        navbar.classList.add('scrolled');
    } else {
        navbar.classList.remove('scrolled');
    }
    
    // Scroll animations
    animateOnScroll();
});

// Back to top
backToTop.addEventListener('click', () => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
});

// Scroll animations
function animateOnScroll() {
    const cards = document.querySelectorAll('.feature-card');
    const sections = document.querySelectorAll('.description-section');
    
    cards.forEach(card => {
        const cardTop = card.getBoundingClientRect().top;
        if (cardTop < window.innerHeight - 100) {
            card.classList.add('visible');
        }
    });
    
    sections.forEach(section => {
        const sectionTop = section.getBoundingClientRect().top;
        if (sectionTop < window.innerHeight - 100) {
            section.classList.add('visible');
        }
    });
}

// Initialize animations on load
document.addEventListener('DOMContentLoaded', () => {
    animateOnScroll();
});