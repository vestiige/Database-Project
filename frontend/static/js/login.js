const loginForm = document.getElementById("login_form");
const loginMessage = document.getElementById("login_message");

loginForm.addEventListener("submit", async function(event) {

    event.preventDefault();

    // Get the username and password
    const identifier = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    // Check that both fields contain information
    if (!identifier || !password) {
        loginMessage.textContent =
            "Please enter your username and password.";
        return;
    }

    loginMessage.textContent = "Logging in...";

    try {
        const data = await apiRequest("/api/login", {
            method: "POST",
            body: JSON.stringify({
                identifier: identifier,
                password: password
            })
        });

        // Save the authentication token
        localStorage.setItem("access_token", data.access_token);

        const profile = await apiRequest("/api/profile");

        // Redirect based on the user's role
        if (profile.role === "customer") {
            window.location.href = "customer_dashboard.html";

        } else if (profile.role === "customer_support") {
            window.location.href = "employee_dashboard.html";

        } else if (profile.role === "administrator") {
            window.location.href = "admin_dashboard.html";

        } else {
            loginMessage.textContent = "Unable to determine account role.";
            localStorage.removeItem("access_token");
        }

    } catch (error) {
        loginMessage.textContent = error.message;
    }
});