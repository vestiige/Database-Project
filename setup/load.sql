-- PostgreSQL
-- Requires PostgreSQL Command Line Tools

\set ON_ERROR_STOP on
BEGIN;

\copy Member(user_id, email, username, password_hash) FROM 'setup/data/member.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy Customer(user_id) FROM 'setup/data/customer.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy Staff(user_id, department_id, reports_to) FROM 'setup/data/staff.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy CustomerSupport(user_id) FROM 'setup/data/customersupport.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy Administrator(user_id) FROM 'setup/data/administrator.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy Department(department_id, department_name, manager_id) FROM 'setup/data/department.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy Ticket(ticket_id, category, priority, status, created_at, updated_at, closed_at, customer_id) FROM 'setup/data/ticket.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy Message(ticket_id, message_id, content, created_at, sender_id) FROM 'setup/data/message.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy AssignedTo(ticket_id, support_id) FROM 'setup/data/assignedto.csv' WITH (FORMAT csv, HEADER true, NULL '')

-- set sequences
-- if the table has rows (not null), start from the number after the max number
-- else start from 1

SELECT setval(
    pg_get_serial_sequence('member', 'user_id'),
    COALESCE(MAX(user_id), 1),
    MAX(user_id) IS NOT NULL
)
FROM member;

SELECT setval(
    pg_get_serial_sequence('department', 'department_id'),
    COALESCE(MAX(department_id), 1),
    MAX(department_id) IS NOT NULL
)
FROM department;

SELECT setval(
    pg_get_serial_sequence('ticket', 'ticket_id'),
    COALESCE(MAX(ticket_id), 1),
    MAX(ticket_id) IS NOT NULL
)
FROM ticket;

SELECT setval(
    pg_get_serial_sequence('message', 'message_id'),
    COALESCE(MAX(message_id), 1),
    MAX(message_id) IS NOT NULL
)
FROM message;

COMMIT;
