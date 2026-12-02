const passwordForm = document.getElementById("change_password_form");
const passwordMessage = document.getElementById("password_message");

passwordForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    // Get the password values
    const currentPassword =
        document.getElementById("current_password").value;

    const newPassword =
        document.getElementById("new_password").value;

    const confirmPassword =
        document.getElementById("confirm_password").value;

    // Check that the new passwords match
    if (newPassword !== confirmPassword) {
        passwordMessage.textContent = "New passwords do not match.";
        return;
    }

    // Check password length
    if (newPassword.length < 8 || newPassword.length > 64) {
        passwordMessage.textContent =
            "New password must be between 8 and 64 characters.";
        return;
    }

    passwordMessage.textContent = "Changing password...";

    try {
        // Send the password change request
        const data = await apiRequest("/api/profile/change_password", {
            method: "PATCH",
            body: JSON.stringify({
                current_password: currentPassword,
                new_password: newPassword
            })
        });

        // Display success message
        passwordMessage.textContent = data.detail;

        // Clear the form
        passwordForm.reset();

    } catch (error) {
        // Display backend error
        passwordMessage.textContent = error.message;
    }
});