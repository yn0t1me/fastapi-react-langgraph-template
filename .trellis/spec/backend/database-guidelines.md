# Database Guidelines

## Current Contract

The first milestone intentionally has no database, repository, migration
directory, server-side conversation store, or LangGraph checkpointer. A chat
request carries all browser-memory history and graph state lasts only for that
request.

## Good / Base / Bad Cases

- Good: a refresh starts a new empty conversation and a follow-up request sends
  its completed prior messages again.
- Base: add `db/`, repositories, migrations, PostgreSQL Compose services, and
  a checkpointer together in a separately reviewed persistence module.
- Bad: introduce a process-global list/dict as an implicit session store. It
  produces non-durable, cross-user state and hides future migration work.

## Future Trigger

Before adding persistence, define the database schema, transaction boundary,
repository interface, migration command, retention/privacy policy, and how a
session identifier changes the existing chat request contract. Update this
document before implementation.
