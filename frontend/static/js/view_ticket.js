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

function resizeMessageInput() {
    messageInput.style.height = "auto";
    messageInput.style.height = `${messageInput.scrollHeight}px`;
}

messageInput.addEventListener("input", resizeMessageInput);

// Store the current ticket
let currentTicket = null;

function displayTicket(ticket) {
    ticketId.textContent = ticket.ticket_id;
    ticketCategory.textContent = ticket.category;
    ticketPriority.textContent = ticket.priority;
    ticketStatus.textContent = ticket.status;
}

function displayMessages(messages) {
    messageList.replaceChildren();

    if (messages.length === 0) {
        messageList.textContent = "No messages found.";
        ticketDescription.textContent = "No description available.";
        return;
    }

    // The first message is the original ticket description
    ticketDescription.textContent = messages[0].content;

    messages.forEach(message => {
        const article = document.createElement("article");
        
        const messageHeader = document.createElement("div");
        messageHeader.className = "message-header";
        
        const sender = document.createElement("h4");
        sender.className = "message-sender";
        sender.textContent = message.sender_username;
        
        const dateTime = document.createElement("time");
        dateTime.className = "message-date";
        dateTime.dateTime = message.created_at;
        dateTime.textContent = new Date(message.created_at).toLocaleString();
        
        const content = document.createElement("p");
        content.textContent = message.content;
        
        messageHeader.append(sender, dateTime);
        article.append(messageHeader, content);
        messageList.appendChild(article);
    });
}


// Enable or disable messaging based on ticket status
function updateMessageAvailability() {
    const isClosed = currentTicket.status === "closed";

    messageInput.disabled = isClosed;
    messageForm.querySelector("button[type='submit']").disabled = isClosed;

    if (isClosed) {
        messageStatus.textContent = "This ticket is closed. No new messages can be added.";
    } else {
        messageStatus.textContent = "";
    }
}


async function loadTicket() {
    if (!ticketIdFromUrl) {
        messageStatus.textContent =  "No ticket ID was provided.";
        return;
    }

    try {
        const [ticket, messages] = await Promise.all([
            apiRequest(`/api/tickets/${ticketIdFromUrl}`),
            apiRequest(`/api/tickets/${ticketIdFromUrl}/messages`)
        ]);

        currentTicket = ticket;

        displayTicket(ticket);
        displayMessages(messages);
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

// Message submission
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
        await apiRequest(
            `/api/tickets/${ticketIdFromUrl}/messages`,
            {
                method: "POST",
                body: JSON.stringify({
                    content: content
                })
            }
        );

        messageInput.value = "";
        resizeMessageInput();

        // Reload messages from the database
        updateMessages();

        messageStatus.textContent = "Message sent successfully.";

    } catch (error) {
        messageStatus.textContent = `Unable to send message: ${error.message}`;
    }
});

// Find staff controls
const staffControls = document.getElementById("staff_controls");
const prioritySelect = document.getElementById("priority");
const statusSelect = document.getElementById("status");
const updateTicketButton = document.getElementById("update_ticket");

// Load the user's profile and configure staff controls
async function loadUserProfile() {
    try {
        const profile = await apiRequest("/api/profile");

        if (profile.role === "customer_support" || profile.role === "administrator") {
            staffControls.hidden = false;
        } else {
            staffControls.hidden = true;
        }
    } catch (error) {
        console.error("Unable to load profile:", error);
        staffControls.hidden = true;
    }
}

// Add the department manager to the ticket
addManagerButton.addEventListener("click", async function() {

    messageStatus.textContent = "Adding your manager...";

    try {
        const data = await apiRequest(
            `/api/tickets/${ticketIdFromUrl}/add-manager`,
            {
                method: "POST"
            }
        );

        messageStatus.textContent = data.detail;

    } catch (error) {
        messageStatus.textContent = `Unable to add manager: ${error.message}`;
    }
});

// Update ticket priority and status
updateTicketButton.addEventListener("click", async function() {
    const newPriority = prioritySelect.value;
    const newStatus = statusSelect.value;

    messageStatus.textContent = "Updating ticket...";

    try {
        // Update priority if it has changed
        if (newPriority !== currentTicket.priority) {
            await apiRequest(
                `/api/tickets/${ticketIdFromUrl}/priority`,
                {
                    method: "PATCH",
                    body: JSON.stringify({
                        priority: newPriority
                    })
                }
            );
        }

        // Update status if it has changed
        if (newStatus !== currentTicket.status) {
            await apiRequest(
                `/api/tickets/${ticketIdFromUrl}/status`,
                {
                    method: "PATCH",
                    body: JSON.stringify({
                        status: newStatus
                    })
                }
            );
        }

        // Reload ticket information from the backend
        const ticket = await apiRequest(
            `/api/tickets/${ticketIdFromUrl}`
        );

        currentTicket = ticket;
        displayTicket(ticket);
        updateMessageAvailability();

        messageStatus.textContent = "Ticket information updated successfully.";

    } catch (error) {
        messageStatus.textContent = `Unable to update ticket: ${error.message}`;
    }
});

loadUserProfile();

loadTicket();
