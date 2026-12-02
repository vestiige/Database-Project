const API_BASE_URL = "http://localhost:8000";

// Reusable function for communicating with the backend
async function apiRequest(endpoint, options = {}) {

    // Get the saved authentication token
    const token = localStorage.getItem("access_token");

    // Set up the request
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers: {
            "Accept": "application/json",
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...(token ? { "Authorization": `Bearer ${token}` } : {}),
            ...options.headers
        }
    });

    // Read the response
    const contentType = response.headers.get("content-type");

    let data = null;

    if (contentType && contentType.includes("application/json")) {
        data = await response.json();
    } else {
        data = await response.text();
    }

    // Handle unsuccessful responses
    if (!response.ok) {
        const errorMessage =
            data?.detail ||
            data?.error ||
            "Something went wrong.";

        throw new Error(
            typeof errorMessage === "string"
                ? errorMessage
                : JSON.stringify(errorMessage)
        );
    }

    // Return the backend response to the page
    return data;
}

// Log out the current user
function logout() {

    // Remove the saved authentication token
    localStorage.removeItem("access_token");

    // Return to the login page
    window.location.href = "login.html";
}

// Require users to be logged in before viewing a page
function requireAuth() {

    const token = localStorage.getItem("access_token");

    if (!token) {
        window.location.href = "login.html";
    }
}

// Return the user to the correct dashboard based on their role
async function goToDashboard() {
    try {
        const profile = await apiRequest("/api/profile");

        if (profile.role === "customer") {
            window.location.href = "customer_dashboard.html";
        } else if (profile.role === "customer_support") {
            window.location.href = "employee_dashboard.html";
        } else if (profile.role === "administrator") {
            window.location.href = "admin_dashboard.html";
        } else {
            alert("Unable to determine your dashboard.");
        }

    } catch (error) {
        alert(`Unable to open dashboard: ${error.message}`);
    }
}