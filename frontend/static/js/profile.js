const profileForm = document.getElementById("profile_form");
const profileMessage = document.getElementById("profile_message");

async function loadProfile() {
    const usernameElement = document.getElementById("username");
    const userIdElement = document.getElementById("user_id");
    const emailElement = document.getElementById("email");
    const roleElement = document.getElementById("role");
    const staffInformation = document.getElementById("staff_information");

    try {
        const profile = await apiRequest("/api/profile");

        usernameElement.textContent = profile.username;
        userIdElement.textContent = profile.user_id;
        emailElement.textContent = profile.email;
        roleElement.textContent = profile.role;

        document.getElementById("edit_username").value = profile.username;
        document.getElementById("edit_email").value = profile.email;

        if (profile.role === "customer_support" || profile.role === "administrator") {
            staffInformation.hidden = false;
            document.getElementById("department").textContent =
                profile.department?.department_name ?? "Not assigned";
            document.getElementById("department_id").textContent =
                profile.department?.department_id ?? "Not assigned";
            document.getElementById("manager").textContent =
                profile.department?.manager?.username ?? "No manager assigned";
        } else {
            staffInformation.hidden = true;
        }
    } catch (error) {
        console.error("Unable to load profile:", error);
        usernameElement.textContent = "Unable to load profile";
        profileMessage.textContent = error.message;
    }
}

profileForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const username = document.getElementById("edit_username").value.trim();
    const email = document.getElementById("edit_email").value.trim();

    if (!username || !email) {
        profileMessage.textContent = "Username and email are required.";
        return;
    }

    profileMessage.textContent = "Saving profile...";

    try {
        const result = await apiRequest("/api/profile", {
            method: "PATCH",
            body: JSON.stringify({ username, email })
        });

        profileMessage.textContent = result.detail;
        await loadProfile();
    } catch (error) {
        profileMessage.textContent = `Unable to update profile: ${error.message}`;
    }
});

loadProfile();

profileForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const username = document.getElementById("edit_username").value.trim();
    const email = document.getElementById("edit_email").value.trim();

    profileMessage.textContent = "Saving profile...";

    try {
        const result = await apiRequest("/api/profile", {
            method: "PATCH",
            body: JSON.stringify({
                username: username,
                email: email
            })
        });

        profileMessage.textContent = result.detail;

        await loadProfile();

    } catch (error) {
        profileMessage.textContent =
            "Unable to update profile: " + error.message;
    }
});
