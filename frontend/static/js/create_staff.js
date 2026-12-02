const staffForm = document.getElementById("create_staff_form");
const staffMessage = document.getElementById("staff_message");
const managerSelect = document.getElementById("manager");

// Get managers and put them in dropdown menu
async function loadManagers() {
    try {
        const managers = await apiRequest("/api/admin/managers");

        console.log("Managers:", managers);

        managers.forEach(manager => {
            const option = document.createElement("option");
            option.value = manager.user_id;
            option.textContent = `${manager.username} (${manager.department})`;
            managerSelect.appendChild(option);
        });

    } catch (error) {
        console.error("Unable to load managers:", error);
    }
}

loadManagers();

staffForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const username = document.getElementById("username").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const role = document.getElementById("role").value;
    const departmentId = document.getElementById("department").value;

    if (!username || !email || !password || !role || !departmentId) {
        staffMessage.textContent = "Please complete all fields.";
        return;
    }

    if (password.length < 8 || password.length > 64) {
        staffMessage.textContent =
            "Password must be between 8 and 64 characters.";
        return;
    }

    const managerId = managerSelect.value;

    const staffData = {
        username: username,
        email: email,
        password: password,
        role: role,
        department_id: Number(departmentId),
        manager_id: managerId ? Number(managerId) : null
    };

    staffMessage.textContent = "Creating account...";

    try {
        const result = await apiRequest("/api/admin/staff", {
            method: "POST",
            body: JSON.stringify(staffData)
        });

        staffMessage.textContent =
            `Account created successfully! User ID: ${result.user_id}`;

        staffForm.reset();

    } catch (error) {
        staffMessage.textContent =
            `Unable to create account: ${error.message}`;
    }
});