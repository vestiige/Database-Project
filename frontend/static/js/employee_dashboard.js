const assignedTicketList = document.getElementById("assigned_ticket_list");
const closedTicketList = document.getElementById("closed_tickets");
const availableTicketList = document.getElementById("available_ticket_list");

const totalCount = document.getElementById("total_count");
const openCount = document.getElementById("open_count");
const inProgressCount = document.getElementById("in_progress_count");
const closedCount = document.getElementById("closed_count");

function displayTickets(ticketArray, container, showJoinButton = false) {
    container.replaceChildren();

    if (ticketArray.length === 0) {
        container.textContent = "No tickets found.";
        return;
    }

    ticketArray.forEach(ticket => {
        const article = document.createElement("article");

        const heading = document.createElement("h3");
        heading.textContent = `Ticket #${ticket.ticket_id}`;

        const category = document.createElement("p");
        category.textContent = `Category: ${ticket.category}`;

        const priority = document.createElement("p");
        priority.textContent = `Priority: ${ticket.priority}`;

        const status = document.createElement("p");
        status.textContent = `Status: ${ticket.status}`;

        const viewLink = document.createElement("a");
        viewLink.href = `view_ticket.html?ticket_id=${ticket.ticket_id}`;
        viewLink.textContent = "View Ticket";

        article.append(heading, category, priority, status, viewLink);

        if (showJoinButton) {
            const joinButton = document.createElement("button");
            joinButton.type = "button";
            joinButton.textContent = "Join Ticket";

            joinButton.addEventListener("click", async function() {
                joinButton.disabled = true;
                joinButton.textContent = "Joining...";

                try {
                    const result = await apiRequest(
                        `/api/tickets/${ticket.ticket_id}/join`,
                        { method: "POST" }
                    );

                    alert(result.detail);
                    await loadDashboard();

                } catch (error) {
                    alert(`Unable to join ticket: ${error.message}`);
                    joinButton.disabled = false;
                    joinButton.textContent = "Join Ticket";
                }
            });

            article.appendChild(joinButton);
        }

        container.appendChild(article);
    });
}

async function loadAssignedTickets() {
    try {
        const tickets = await apiRequest("/api/staff/tickets");

        const open = tickets.filter(ticket => ticket.status === "open");
        const inProgress = tickets.filter(ticket => ticket.status === "in progress");
        const closed = tickets.filter(ticket => ticket.status === "closed");

        totalCount.textContent = tickets.length;
        openCount.textContent = open.length;
        inProgressCount.textContent = inProgress.length;
        closedCount.textContent = closed.length;

        // Show active tickets
        displayTickets(
            tickets.filter(ticket => ticket.status !== "closed"),
            assignedTicketList
        );

        displayTickets(closed, closedTicketList);

    } catch (error) {
        console.error("Unable to load assigned tickets:", error);
        assignedTicketList.textContent =
            `Unable to load tickets: ${error.message}`;
    }
}

async function loadAvailableTickets() {
    try {
        const tickets = await apiRequest("/api/staff/tickets/available");
        displayTickets(tickets, availableTicketList, true);

    } catch (error) {
        console.error("Unable to load available tickets:", error);
        availableTicketList.textContent =
            `Unable to load available tickets: ${error.message}`;
    }
}


async function loadDashboard() {
    await Promise.all([
        loadAssignedTickets(),
        loadAvailableTickets()
    ]);
}

loadDashboard();