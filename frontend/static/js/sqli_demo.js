// Assignment 5: SQL injection demo page.
// Part (a) sends the form to the vulnerable endpoint, part (b) to the prepared statement one.
// All text from the server is added with textContent, so nothing typed into the forms
// is ever interpreted as HTML on this page.

// Examples that fill in both forms. The sample data has customer "user1" with
// one ticket (category "test", status "open").
const EXAMPLES = [
    {
        label: "1. Normal search",
        username: "user1",
        category: "test",
        status: "open",
        description:
            "All three fields are correct, so both forms return user1's ticket."
    },
    {
        label: "2. Skip category and status (--)",
        username: "user1' --",
        category: "this is wrong",
        status: "this is wrong too",
        description:
            "The ' closes the username string and -- turns the rest of the line into a comment, " +
            "so the category and status conditions are never checked. The ticket is returned " +
            "even though two of the three fields are wrong."
    },
    {
        label: "3. Return every ticket (OR 1=1)",
        username: "' OR 1=1 --",
        category: "x",
        status: "x",
        description:
            "The WHERE clause becomes true for every row, so all tickets are returned " +
            "without knowing a single username, category or status."
    },
    {
        label: "4. Always-true in the last field",
        username: "user1",
        category: "test",
        status: "' OR '1'='1",
        description:
            "No comment symbol needed: the injected OR '1'='1' makes the whole condition true."
    },
    {
        label: "5. UNION: read another table",
        username:
            "' UNION SELECT user_id, email, username, password_hash, NULL FROM Member --",
        category: "x",
        status: "x",
        description:
            "UNION adds the rows of a different query. The five columns must match the original " +
            "query's types (slides on union compatibility), so this reads the Member table " +
            "(emails, usernames, password hashes) through a ticket search form."
    },
    {
        label: "6. Syntax error (probing)",
        username: "'",
        category: "x",
        status: "x",
        description:
            "A single quote breaks the SQL. The vulnerable form shows the database error " +
            "(useful to an attacker); the prepared statement just treats it as text and finds nothing."
    }
];

// Fill both forms with an example
function loadExample(example) {
    for (const mode of ["vulnerable", "safe"]) {
        document.getElementById(`${mode}_username`).value = example.username;
        document.getElementById(`${mode}_category`).value = example.category;
        document.getElementById(`${mode}_status`).value = example.status;
    }
    document.getElementById("example_description").textContent = example.description;
}

const exampleButtons = document.getElementById("example_buttons");
for (const example of EXAMPLES) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = example.label;
    button.addEventListener("click", () => loadExample(example));
    exampleButtons.appendChild(button);
}

// Show the rows returned by the database in a table
function showResults(mode, data) {
    const container = document.getElementById(`${mode}_results`);
    container.replaceChildren();

    if (data.error) {
        return;
    }

    const heading = document.createElement("h3");
    heading.textContent = `Results (${data.rows.length} row${data.rows.length === 1 ? "" : "s"})`;
    container.appendChild(heading);

    if (data.rows.length === 0) {
        const none = document.createElement("p");
        none.textContent = "No rows returned.";
        container.appendChild(none);
        return;
    }

    const table = document.createElement("table");
    const headerRow = table.insertRow();
    for (const column of data.columns) {
        const th = document.createElement("th");
        th.textContent = column;
        headerRow.appendChild(th);
    }
    for (const row of data.rows) {
        const tr = table.insertRow();
        for (const value of row) {
            const td = tr.insertCell();
            td.textContent = value === null ? "NULL" : String(value);
        }
    }
    const wrap = document.createElement("div");
    wrap.className = "table-wrap";
    wrap.appendChild(table);
    container.appendChild(wrap);
}

// Show the SQL, with the text the user typed highlighted (vulnerable version)
function showQueryParts(parts) {
    const pre = document.getElementById("vulnerable_query");
    pre.replaceChildren();
    for (const part of parts) {
        if (part.user_input) {
            const mark = document.createElement("mark");
            mark.textContent = part.text;
            pre.appendChild(mark);
        } else {
            pre.appendChild(document.createTextNode(part.text));
        }
    }
}

async function runSearch(mode) {
    const errorBox = document.getElementById(`${mode}_error`);
    errorBox.textContent = "";

    const body = JSON.stringify({
        username: document.getElementById(`${mode}_username`).value,
        category: document.getElementById(`${mode}_category`).value,
        status: document.getElementById(`${mode}_status`).value
    });

    try {
        const data = await apiRequest(`/api/sqli/${mode}`, { method: "POST", body: body });

        if (mode === "vulnerable") {
            showQueryParts(data.query_parts);
        } else {
            document.getElementById("safe_query").textContent = data.query;
            document.getElementById("safe_params").textContent = JSON.stringify(data.params, null, 2);
        }

        if (data.error) {
            errorBox.textContent = `Database error: ${data.error}`;
        }
        showResults(mode, data);

    } catch (error) {
        errorBox.textContent = error.message;
    }
}

for (const mode of ["vulnerable", "safe"]) {
    document.getElementById(`${mode}_form`).addEventListener("submit", function(event) {
        event.preventDefault();
        runSearch(mode);
    });
}
