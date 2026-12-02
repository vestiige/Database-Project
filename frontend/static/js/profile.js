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

        // Display additional information for staff
        if (profile.role === "customer_support" ||
            profile.role === "administrator") {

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
    }
}

loadProfile();