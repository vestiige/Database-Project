const departmentList = document.getElementById("department_list");
const staffDepartmentSelect = document.getElementById("edit_staff_department");

async function ensureAdministrator() {
    try {
        const profile = await apiRequest("/api/profile");
        if (profile.role !== "administrator") {
            alert("Administrator access is required.");
            await goToDashboard();
            return false;
        }
        return true;
    } catch (error) {
        alert(`Unable to verify account: ${error.message}`);
        window.location.href = "login.html";
        return false;
    }
}

async function loadDepartments() {
    try {
        const departments = await apiRequest("/api/departments");

        staffDepartmentSelect.replaceChildren(
            new Option("Keep current department", "")
        );

        departmentList.replaceChildren();
        if (departments.length === 0) {
            departmentList.textContent = "No departments found.";
        } else {
            departments.forEach(department => {
                staffDepartmentSelect.add(new Option(
                    `${department.department_name} (ID: ${department.department_id})`,
                    department.department_id
                ));

                const item = document.createElement("p");
                item.textContent =
                    `${department.department_name} — Department ID: ${department.department_id}`;
                departmentList.appendChild(item);
            });
        }
    } catch (error) {
        departmentList.textContent = `Unable to load departments: ${error.message}`;
    }
}

async function loadManagers() {
    const managerList = document.getElementById("manager_list");

    try {
        const managers = await apiRequest("/api/admin/managers");
        managerList.replaceChildren();

        if (managers.length === 0) {
            managerList.textContent = "No department managers found.";
            return;
        }

        managers.forEach(manager => {
            const item = document.createElement("p");
            item.textContent =
                `${manager.username} — User ID: ${manager.user_id} — ${manager.department}`;
            managerList.appendChild(item);
        });
    } catch (error) {
        managerList.textContent = `Unable to load managers: ${error.message}`;
    }
}

document.getElementById("refresh_departments").addEventListener("click", loadDepartments);

document.getElementById("create_department_form").addEventListener("submit", async event => {
    event.preventDefault();

    const department_name = document.getElementById("new_department_name").value.trim();
    const managerValue = document.getElementById("new_department_manager").value.trim();
    const message = document.getElementById("create_department_message");

    if (!department_name) {
        message.textContent = "Department name is required.";
        return;
    }

    const body = { department_name };
    if (managerValue) body.manager_id = Number(managerValue);

    message.textContent = "Creating department...";
    try {
        const result = await apiRequest("/api/admin/departments", {
            method: "POST",
            body: JSON.stringify(body)
        });
        message.textContent = `Department created. ID: ${result.department_id}`;
        event.target.reset();
        await loadDepartments();
    } catch (error) {
        message.textContent = `Unable to create department: ${error.message}`;
    }
});

document.getElementById("update_department_form").addEventListener("submit", async event => {
    event.preventDefault();

    const departmentId = document.getElementById("edit_department_id").value;
    const departmentName = document.getElementById("edit_department_name").value.trim();
    const managerValue = document.getElementById("edit_department_manager").value.trim();
    const message = document.getElementById("update_department_message");

    const body = {};
    if (departmentName) body.department_name = departmentName;
    if (managerValue) body.manager_id = Number(managerValue);

    if (Object.keys(body).length === 0) {
        message.textContent = "Enter a new name or manager user ID.";
        return;
    }

    message.textContent = "Updating department...";
    try {
        const result = await apiRequest(`/api/admin/departments/${departmentId}`, {
            method: "PATCH",
            body: JSON.stringify(body)
        });
        message.textContent = result.detail;
        event.target.reset();
        await loadDepartments();
    } catch (error) {
        message.textContent = `Unable to update department: ${error.message}`;
    }
});

document.getElementById("delete_department_form").addEventListener("submit", async event => {
    event.preventDefault();

    const departmentId = document.getElementById("delete_department_id").value;
    const message = document.getElementById("delete_department_message");

    if (!confirm(`Delete department #${departmentId}?`)) return;

    message.textContent = "Deleting department...";
    try {
        const result = await apiRequest(`/api/admin/departments/${departmentId}`, {
            method: "DELETE"
        });
        message.textContent = result.detail;
        event.target.reset();
        await loadDepartments();
    } catch (error) {
        message.textContent = `Unable to delete department: ${error.message}`;
    }
});

document.getElementById("update_staff_form").addEventListener("submit", async event => {
    event.preventDefault();

    const staffId = document.getElementById("edit_staff_id").value;
    const departmentValue = staffDepartmentSelect.value;
    const managerValue = document.getElementById("edit_staff_manager").value.trim();
    const message = document.getElementById("update_staff_message");

    const body = {};
    if (departmentValue) body.department_id = Number(departmentValue);
    if (managerValue) body.reports_to = Number(managerValue);

    if (Object.keys(body).length === 0) {
        message.textContent = "Select a new department or enter a reports-to user ID.";
        return;
    }

    message.textContent = "Updating staff member...";
    try {
        const result = await apiRequest(`/api/admin/staff/${staffId}`, {
            method: "PATCH",
            body: JSON.stringify(body)
        });
        message.textContent = result.detail;
        event.target.reset();
    } catch (error) {
        message.textContent = `Unable to update staff member: ${error.message}`;
    }
});

document.getElementById("delete_staff_form").addEventListener("submit", async event => {
    event.preventDefault();

    const staffId = document.getElementById("delete_staff_id").value;
    const message = document.getElementById("delete_staff_message");

    if (!confirm(`Permanently delete staff account #${staffId}?`)) return;

    message.textContent = "Deleting staff member...";
    try {
        const result = await apiRequest(`/api/admin/staff/${staffId}`, {
            method: "DELETE"
        });
        message.textContent = result.detail;
        event.target.reset();
    } catch (error) {
        message.textContent = `Unable to delete staff member: ${error.message}`;
    }
});

async function initializeAdminManagement() {
    if (!(await ensureAdministrator())) return;
    await Promise.all([loadDepartments(), loadManagers()]);
}

initializeAdminManagement();
