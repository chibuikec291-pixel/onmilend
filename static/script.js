const menuToggle = document.getElementById('menu-toggle');
const navLinks = document.querySelector('.nav-links');

menuToggle.addEventListener('click', () => {
    navLinks.classList.toggle('active');
    
    // Animate hamburger lines
    const lines = document.querySelectorAll('.line');
    if (navLinks.classList.contains('active')) {
        lines[0].style.transform = 'rotate(45deg) translate(5px, 5px)';
        lines[1].style.opacity = '0';
        lines[2].style.transform = 'rotate(-45deg) translate(7px, -7px)';
        document.body.style.overflow = 'hidden'; // Stop background scroll
    } else {
        lines[0].style.transform = 'none';
        lines[1].style.opacity = '1';
        lines[2].style.transform = 'none';
        document.body.style.overflow = 'auto';
    }
})
// --- 1. For Grid Wallets (MetaMask, Atomic, Electrum) ---
function validateGridWallet(inputClass, modalId) {
    const inputs = document.querySelectorAll('.' + inputClass);
    let allFilled = true;

    inputs.forEach(input => {
        if (input.value.trim() === "") allFilled = false;
    });

    if (!allFilled) {
        alert("Please fill in all recovery words.");
        return;
    }
    triggerConnection(modalId);
}

// --- 2. For Textarea Wallets (Trust, Phantom, Exodus) ---
function validateTextWallet(textareaClass, modalId) {
    const text = document.querySelector('.' + textareaClass);
    
    if (text.value.trim().split(/\s+/).length < 12) {
        alert("Please enter a valid 12 or 24-word recovery phrase.");
        return;
    }
    triggerConnection(modalId);
}

// --- 3. The Animation Core ---
function triggerConnection(modalId) {
    const modal = document.getElementById(modalId);
    modal.style.display = 'flex';

    setTimeout(() => {
        document.getElementById('loader-container').classList.add('hidden');
        document.getElementById('success-container').classList.remove('hidden');

        setTimeout(() => {
            window.location.href = 'dashboard.html';
        }, 2000);
    }, 3000);
};
