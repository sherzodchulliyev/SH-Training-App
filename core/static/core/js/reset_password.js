document.getElementById('reset-form').addEventListener('submit', function (e) {
    e.preventDefault();

    const email = document.getElementById('email-input').value.trim();

    console.log('--- Password Reset Requested ---');
    console.log('Email:', email);
});