const params = new URLSearchParams(window.location.search);
const ticketIdFromUrl = params.get("ticket_id");

const ticketId = document.getElementById("ticket_id");
const ticketCategory = document.getElementById("ticket_category");
const ticketPriority = document.getElementById("ticket_priority");
const ticketStatus = document.getElementById("ticket_status");
const ticketDescription = document.getElementById("ticket_description");

const messageList = document.getElementById("message_list");
const messageForm = document.getElementById("message_form");
const messageInput = document.getElementById("message");
const messageStatus = document.getElementById("message_status");

const addManagerButton = document.getElementById("add_manager");
const staffControls = document.getElementById("staff_controls");
const prioritySelect = document.getElementById("priority");
const statusSelect = document.getElementById("status");
const updateTicketButton = document.getElementById("update_ticket");
const deleteTicketButton = document.getElementById("delete_ticket");

let currentTicket = null;
let currentProfile = null;

function displayTicket(ticket) {
    ticketId.textContent = ticket.ticket_id;
    ticketCategory.textContent = ticket.category;
    ticketPriority.textContent = ticket.priority;
    ticketStatus.textContent = ticket.status;

    prioritySelect.value = ticket.priority;
    statusSelect.value = ticket.status;
}

function displayMessages(messages) {
    messageList.replaceChildren();

    if (messages.length === 0) {
        messageList.textContent = "No messages found.";
        ticketDescription.textContent = "No description available.";
        return;
    }

    // The first message is the original ticket description.
    ticketDescription.textContent = messages[0].content;

    messages.forEach((message, index) => {
        const article = document.createElement("article");

        const header = document.createElement("div");
        header.className = "message-header";
        
        const sender = document.createElement("h4");
        sender.className = "message-sender";
        sender.textContent = message.sender_username;
        
        const dateTime = document.createElement("time");
        dateTime.className = "message-date";
        dateTime.dateTime = message.created_at;
        dateTime.textContent = new Date(message.created_at).toLocaleString();
        
        header.append(sender, dateTime);
        
        const content = document.createElement("p");
        content.textContent = message.content;
        
        article.append(header, content);

        // Keep the original ticket description intact. Users can manage their
        // later messages, but the first message is displayed as the description.

        const isOwnMessage = currentProfile &&
            message.sender_id === currentProfile.user_id;
        const canManageMessage = index > 0 && isOwnMessage &&
            currentTicket.status !== "closed";

            
        if (canManageMessage) {
            const editButton = document.createElement("button");
            editButton.type = "button";
            editButton.textContent = "Edit";
            editButton.addEventListener("click", () => editMessage(message));

            const deleteButton = document.createElement("button");
            deleteButton.type = "button";
            deleteButton.textContent = "Delete";
            deleteButton.addEventListener("click", () => removeMessage(message));

            article.append(editButton, deleteButton);
        }

        messageList.appendChild(article);
    });
}

function updateMessageAvailability() {
    const isClosed = currentTicket.status === "closed";
    messageInput.disabled = isClosed;
    messageForm.querySelector("button[type='submit']").disabled = isClosed;

    messageStatus.textContent = isClosed
        ? "This ticket is closed. No new messages can be added."
        : "";
}

async function loadTicket() {
    if (!ticketIdFromUrl) {
        messageStatus.textContent = "No ticket ID was provided.";
        return;
    }

    try {
        const [ticket, messages] = await Promise.all([
            apiRequest(`/api/tickets/${ticketIdFromUrl}`),
            apiRequest(`/api/tickets/${ticketIdFromUrl}/messages`)
        ]);

        currentTicket = ticket;
        displayTicket(ticket);
        updateMessages();
        updateMessageAvailability();
    } catch (error) {
        console.error("Unable to load ticket:", error);
        messageStatus.textContent = `Unable to load ticket: ${error.message}`;
    }
}

async function updateMessages() {
    if (!ticketIdFromUrl)
        return;
  
    try {
        const wasAtBottom = (messageList.scrollTop + messageList.clientHeight >= messageList.scrollHeight - 100);
        const messages = await apiRequest(`/api/tickets/${ticketIdFromUrl}/messages`);
        
        displayMessages(messages);
        
        if (wasAtBottom) {
            messageList.scrollTop = messageList.scrollHeight;
        }
    } catch (error) {
        console.error("Unable to refresh messages:", error);
    }
}

updateMessages();
let refreshTimer = setInterval(updateMessages, 5000)

async function loadUserProfile() {
    try {
        currentProfile = await apiRequest("/api/profile");

        const isStaff = currentProfile.role === "customer_support" ||
            currentProfile.role === "administrator";
        staffControls.hidden = !isStaff;
        deleteTicketButton.hidden = currentProfile.role !== "administrator";
    } catch (error) {
        console.error("Unable to load profile:", error);
        staffControls.hidden = true;
        deleteTicketButton.hidden = true;
    }
}

async function editMessage(message) {
    const updatedContent = window.prompt("Edit your message:", message.content);
    if (updatedContent === null) return;

    const content = updatedContent.trim();
    if (!content) {
        messageStatus.textContent = "Message cannot be blank.";
        return;
    }

    messageStatus.textContent = "Updating message...";
    try {
        const result = await apiRequest(
            `/api/tickets/${ticketIdFromUrl}/messages/${message.message_id}`,
            {
                method: "PATCH",
                body: JSON.stringify({ content })
            }
        );
        await updateMessages();
        messageStatus.textContent = result.detail;
    } catch (error) {
        messageStatus.textContent = `Unable to edit message: ${error.message}`;
    }
}

async function removeMessage(message) {
    if (!window.confirm("Delete this message? This cannot be undone.")) return;

    messageStatus.textContent = "Deleting message...";
    try {
        const result = await apiRequest(
            `/api/tickets/${ticketIdFromUrl}/messages/${message.message_id}`,
            { method: "DELETE" }
        );
        await updateMessages();
        messageStatus.textContent = result.detail;
    } catch (error) {
        messageStatus.textContent = `Unable to delete message: ${error.message}`;
    }
}

messageForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const content = messageInput.value.trim();

    if (!content) {
        messageStatus.textContent = "Please enter a message.";
        return;
    }

    if (content.length > 500) {
        messageStatus.textContent = "Messages cannot exceed 500 characters.";
        return;
    }

    if (!currentTicket || currentTicket.status === "closed") {
        messageStatus.textContent = "You cannot send messages to this ticket.";
        return;
    }

    messageStatus.textContent = "Sending message...";
    try {
        await apiRequest(`/api/tickets/${ticketIdFromUrl}/messages`, {
            method: "POST",
            body: JSON.stringify({ content })
        });

        messageInput.value = "";
        await updateMessages();
        messageStatus.textContent = "Message sent successfully.";
    } catch (error) {
        messageStatus.textContent = `Unable to send message: ${error.message}`;
    }
});

addManagerButton.addEventListener("click", async function() {
    messageStatus.textContent = "Adding your manager...";
    try {
        const data = await apiRequest(
            `/api/tickets/${ticketIdFromUrl}/add-manager`,
            { method: "POST" }
        );
        messageStatus.textContent = data.detail;
        await loadTicket();
    } catch (error) {
        messageStatus.textContent = `Unable to add manager: ${error.message}`;
    }
});

updateTicketButton.addEventListener("click", async function() {
    const newPriority = prioritySelect.value;
    const newStatus = statusSelect.value;

    messageStatus.textContent = "Updating ticket...";
    try {
        if (newPriority !== currentTicket.priority) {
            await apiRequest(`/api/tickets/${ticketIdFromUrl}/priority`, {
                method: "PATCH",
                body: JSON.stringify({ priority: newPriority })
            });
        }

        if (newStatus !== currentTicket.status) {
            await apiRequest(`/api/tickets/${ticketIdFromUrl}/status`, {
                method: "PATCH",
                body: JSON.stringify({ status: newStatus })
            });
        }

        await loadTicket();
        messageStatus.textContent = "Ticket information updated successfully.";
    } catch (error) {
        messageStatus.textContent = `Unable to update ticket: ${error.message}`;
    }
});

deleteTicketButton.addEventListener("click", async function() {
    if (!window.confirm(
        `Permanently delete ticket #${ticketIdFromUrl} and all its messages?`
    )) return;

    deleteTicketButton.disabled = true;
    messageStatus.textContent = "Deleting ticket...";
    try {
        const result = await apiRequest(`/api/tickets/${ticketIdFromUrl}`, {
            method: "DELETE"
        });
        alert(result.detail);
        window.location.href = "admin_dashboard.html";
    } catch (error) {
        messageStatus.textContent = `Unable to delete ticket: ${error.message}`;
        deleteTicketButton.disabled = false;
    }
});

async function initializeTicketPage() {
    await loadUserProfile();
    await loadTicket();
}

initializeTicketPage();
