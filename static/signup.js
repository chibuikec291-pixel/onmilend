document.addEventListener('DOMContentLoaded', () => {
    const switchButtons = document.querySelectorAll('.switch-btn');
    const lenderFields = document.getElementById('lender-fields');
    const borrowerFields = document.getElementById('borrower-fields');
    const submitBtnText = document.querySelector('#submit-action span');

    switchButtons.forEach(button => {
        button.addEventListener('click', () => {
            // Remove active status from other buttons
            switchButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            const selectedRole = button.getAttribute('data-role');

            if (selectedRole === 'lender') {
                // Show Lender, Hide Borrower
                borrowerFields.classList.add('hidden');
                lenderFields.classList.remove('hidden');
                submitBtnText.textContent = 'Initialize Investor Profile';
            } else {
                // Show Borrower, Hide Lender
                lenderFields.classList.add('hidden');
                borrowerFields.classList.remove('hidden');
                submitBtnText.textContent = 'Setup Borrower Dashboard';
            }
        });
    });

    // Optional: Submit logic wrapper
    document.getElementById('unified-signup-form').addEventListener('submit', (e) => {
        e.preventDefault();
        const activeRole = document.querySelector('.switch-btn.active').getAttribute('data-role');
        console.log(`Submitting onboarding profile registration as: ${activeRole}`);
        // Handle your backend signup routing or smart contract payload initiation here
    });
});