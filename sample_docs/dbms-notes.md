# DBMS — Semester Notes

## Relational model

A relational database stores data in tables (relations). Each row is a tuple and each column is an attribute. A primary key uniquely identifies a row. A foreign key is an attribute in one table that references the primary key of another table, enforcing referential integrity.

Candidate keys are minimal sets of attributes that uniquely identify a tuple. One candidate key is chosen as the primary key. A super key is any set of attributes that uniquely identifies a tuple, so every candidate key is also a super key.

## Normalization

Normalization reduces redundancy and update anomalies by organizing attributes into relations.

- First Normal Form (1NF): every attribute contains atomic values, and there are no repeating groups.
- Second Normal Form (2NF): the relation is in 1NF and every non-prime attribute is fully functionally dependent on the whole primary key. This mainly matters when the primary key is composite.
- Third Normal Form (3NF): the relation is in 2NF and no non-prime attribute is transitively dependent on the primary key.
- Boyce-Codd Normal Form (BCNF): for every non-trivial functional dependency X → Y, X is a super key.

Example: In a table `Student(student_id, course_id, student_name, instructor)`, if `student_id → student_name`, then `student_name` depends on part of the composite key `(student_id, course_id)`. This violates 2NF. Splitting student details into a separate `Student` table fixes it.

## ACID properties

- Atomicity: a transaction is all-or-nothing.
- Consistency: a transaction moves the database from one valid state to another.
- Isolation: concurrent transactions do not interfere with each other.
- Durability: committed changes survive crashes.

## Indexes

An index speeds up lookups at the cost of extra storage and slower writes. B+ trees are the standard index structure because they support range queries and keep all data pointers at the leaf level. A clustered index determines the physical order of rows; a non-clustered index stores a separate structure pointing to rows.

Indexes are most useful on columns used in `WHERE`, `JOIN`, and `ORDER BY` clauses. They are less useful on columns with very low selectivity, such as a boolean flag.

## Joins

- Inner join: returns rows with matching values in both tables.
- Left outer join: returns all rows from the left table and matching rows from the right.
- Right outer join: returns all rows from the right table and matching rows from the left.
- Full outer join: returns all rows from both tables, with `NULL` where there is no match.

```sql
SELECT s.name, c.title
FROM students s
JOIN enrollments e ON e.student_id = s.id
JOIN courses c ON c.id = e.course_id;
```

## Transactions and isolation

The SQL standard defines isolation levels: Read Uncommitted, Read Committed, Repeatable Read, and Serializable. Stronger isolation prevents anomalies such as dirty reads, non-repeatable reads, and phantom reads, but usually reduces concurrency.

Two-phase locking (2PL) has a growing phase where locks are acquired and a shrinking phase where locks are released. Strict 2PL holds all exclusive locks until commit, which prevents cascading rollbacks.

## Deadlock in databases

A database deadlock occurs when two or more transactions wait indefinitely for locks held by each other. A wait-for graph can detect deadlocks: a cycle in the graph means a deadlock exists. Common responses are prevention through lock ordering, detection followed by aborting a victim transaction, or timeout-based rollback.