const ticketForm = document.getElementById("ticket_form");
const ticketMessage = document.getElementById("ticket_message");

ticketForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const category = document.getElementById("category_select").value;
    const priority = document.getElementById("priority_select").value;
    const description = document.getElementById("description").value.trim();

    ticketMessage.textContent = "";

    // Make sure all fields are completed
    if (!category || !priority || !description) {
        ticketMessage.textContent = "Please complete all fields.";
        return;
    }

    // Check description length
    if (description.length > 2000) {
        ticketMessage.textContent = "Description cannot exceed 2000 characters.";
        return;
    }

    // Create an object containing the ticket information
    const ticketData = {
        category: category,
        priority: priority,
        description: description
    };


// Send ticket information to the backend
ticketMessage.textContent = "Submitting ticket...";

try {
    const data = await apiRequest("/api/customer/tickets", {
        method: "POST",
        body: JSON.stringify(ticketData)
    });

    ticketMessage.textContent =`Ticket #${data.ticket_id} created successfully!`;

    ticketForm.reset();

} catch (error) {
    ticketMessage.textContent = `Unable to submit ticket: ${error.message}`;
}

});