// Find the registration form
const registerForm = document.getElementById("register_form");

// Find the message area
const registerMessage = document.getElementById("register_message");

// Listen for form submission
registerForm.addEventListener("submit", async function(event) {

    // Prevent the page from refreshing
    event.preventDefault();

    // Get the form values
    const email = document.getElementById("email").value.trim();
    const username = document.getElementById("createun").value.trim();
    const password = document.getElementById("createpw").value;
    const confirmPassword = document.getElementById("confirmpw").value;

    // Clear previous messages
    registerMessage.textContent = "";

    // Make sure all fields are filled in
    if (!email || !username || !password || !confirmPassword) {
        registerMessage.textContent = "Please complete all fields.";
        return;
    }

    // Check that passwords match
    if (password !== confirmPassword) {
        registerMessage.textContent = "Passwords do not match.";
        return;
    }

    // Check minimum password length
    if (password.length < 8) {
        registerMessage.textContent = "Password must be at least 8 characters.";
        return;
    }

    try {
        // Create the customer account
        await apiRequest("/api/create_customer", {
            method: "POST",
            body: JSON.stringify({
                email: email,
                username: username,
                password: password
            })
        });

        // Display success message
        registerMessage.textContent =
            "Account created successfully! Redirecting to login...";

        // Redirect to login after a short delay
        setTimeout(function() {
            window.location.href = "login.html";
        }, 1500);

    } catch (error) {
        // Display any backend errors
        registerMessage.textContent =
            `Unable to create account: ${error.message}`;
    }
});