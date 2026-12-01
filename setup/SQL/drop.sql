BEGIN;

DROP TABLE IF EXISTS
    AssignedTo,
    Message,
    Ticket,
    Administrator,
    CustomerSupport,
    Department,
    Staff,
    Customer,
    Member
CASCADE;

COMMIT;
