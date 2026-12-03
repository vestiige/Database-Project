const staffForm = document.getElementById("create_staff_form");
const staffMessage = document.getElementById("staff_message");
const managerSelect = document.getElementById("manager");
const departmentSelect = document.getElementById("department");

async function loadDepartments() {
    try {
        const departments = await apiRequest("/api/departments");
        departmentSelect.replaceChildren(new Option("Select a department", ""));

        departments.forEach(department => {
            departmentSelect.add(new Option(
                department.department_name,
                department.department_id
            ));
        });

        if (departments.length === 0) {
            departmentSelect.replaceChildren(new Option("No departments available", ""));
        }
    } catch (error) {
        departmentSelect.replaceChildren(new Option("Unable to load departments", ""));
        staffMessage.textContent = `Unable to load departments: ${error.message}`;
    }
}

async function loadManagers() {
    try {
        const managers = await apiRequest("/api/admin/managers");
        managerSelect.replaceChildren(new Option("No Manager", ""));

        managers.forEach(manager => {
            managerSelect.add(new Option(
                `${manager.username} (${manager.department})`,
                manager.user_id
            ));
        });
    } catch (error) {
        staffMessage.textContent = `Unable to load managers: ${error.message}`;
    }
}

async function initializeStaffForm() {
    await Promise.all([loadDepartments(), loadManagers()]);
}

initializeStaffForm();

staffForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const username = document.getElementById("username").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const role = document.getElementById("role").value;
    const departmentId = departmentSelect.value;
    const managerId = managerSelect.value;

    if (!username || !email || !password || !role || !departmentId) {
        staffMessage.textContent = "Please complete all required fields.";
        return;
    }

    if (password.length < 8 || password.length > 64) {
        staffMessage.textContent = "Password must be between 8 and 64 characters.";
        return;
    }

    const staffData = {
        username,
        email,
        password,
        role,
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
        staffMessage.textContent = `Unable to create account: ${error.message}`;
    }
});
