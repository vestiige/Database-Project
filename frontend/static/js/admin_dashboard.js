const totalTickets = document.getElementById("total_tickets");
const openTickets = document.getElementById("open_tickets");
const inProgressTickets = document.getElementById("in_progress_tickets");
const closedTickets = document.getElementById("closed_tickets");

async function loadTicketCounts() {
    try {
        const counts = await apiRequest("/api/admin/ticket-counts");

        // Count for each status
        openTickets.textContent = counts.open;
        inProgressTickets.textContent = counts["in progress"];
        closedTickets.textContent = counts.closed;

        // Total tickets
        const total =
            counts.open +
            counts["in progress"] +
            counts.closed;

        totalTickets.textContent = total;

    } catch (error) {
        console.error("Unable to load ticket counts:", error);
        totalTickets.textContent = "Error";
    }
}

loadTicketCounts();

const allTicketList = document.getElementById("all_ticket_list");

async function loadAllTickets() {
    try {
        const tickets = await apiRequest("/api/admin/tickets");

        allTicketList.replaceChildren();

        if (tickets.length === 0) {
            allTicketList.textContent = "No tickets found.";
            return;
        }

        tickets.forEach(ticket => {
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
            allTicketList.appendChild(article);
        });

    } catch (error) {
        console.error("Unable to load tickets:", error);
        allTicketList.textContent =
            `Unable to load tickets: ${error.message}`;
    }
}

loadAllTickets();