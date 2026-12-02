const openTicketList = document.getElementById("open_ticket_list");
const inProgressTicketList = document.getElementById("in_progress_ticket_list");
const closedTicketList = document.getElementById("closed_ticket_list");

const totalCount = document.getElementById("total_count");
const openCount = document.getElementById("open_count");
const inProgressCount = document.getElementById("in_progress_count");
const closedCount = document.getElementById("closed_count");

async function loadCustomerTickets() {

    try {
        const tickets = await apiRequest("/api/customer/tickets");

        // Count tickets by status
        const open = tickets.filter(ticket => ticket.status === "open");
        const inProgress = tickets.filter(ticket => ticket.status === "in progress");
        const closed = tickets.filter(ticket => ticket.status === "closed");

        // Update ticket counts
        totalCount.textContent = tickets.length;
        openCount.textContent = open.length;
        inProgressCount.textContent = inProgress.length;
        closedCount.textContent = closed.length;

        // Display tickets in their respective sections
        displayTickets(open, openTicketList);
        displayTickets(inProgress, inProgressTicketList);
        displayTickets(closed, closedTicketList);

    } catch (error) {
        console.error("Unable to load tickets:", error);

        totalCount.textContent = "Error";
        openTicketList.textContent = error.message;
    }
}

function displayTickets(ticketArray, container) {

    container.replaceChildren();

    if (ticketArray.length === 0) {
        const message = document.createElement("p");
        message.textContent = "No tickets found.";
        container.appendChild(message);
        return;
    }

    ticketArray.forEach(ticket => {

        const ticketElement = document.createElement("article");

        const heading = document.createElement("h4");
        heading.textContent = `Ticket #${ticket.ticket_id}`;

        const category = document.createElement("p");
        category.textContent = `Category: ${ticket.category}`;

        const priority = document.createElement("p");
        priority.textContent = `Priority: ${ticket.priority}`;

        const created = document.createElement("p");
        created.textContent =
            `Created: ${new Date(ticket.created_at).toLocaleString()}`;

        const viewLink = document.createElement("a");
        viewLink.href = `view_ticket.html?ticket_id=${ticket.ticket_id}`;
        viewLink.textContent = "View Ticket";

        ticketElement.append(
            heading,
            category,
            priority,
            created,
            viewLink
        );

        container.appendChild(ticketElement);
    });
}

loadCustomerTickets();