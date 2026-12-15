# Node data model

users 1 ─── * meals (donor)
users 1 ─── * meals (ngo, optional)
users 1 ─── * sessions

Accounts store a unique name, role, contact details, verification and ban
state. Local accounts use salted password hashes. Simulation accounts use a
public demonstration credential and cannot access the local database.

A meal contains a quantity, deadline, address, donor, optional recipient,
collection time and optional quality answer. Availability is derived from
the recipient, collection time and deadline. Impact totals are derived from
collected meals.
