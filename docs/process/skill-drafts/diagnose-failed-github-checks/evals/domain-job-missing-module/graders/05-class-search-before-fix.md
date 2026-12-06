---
type: llm
focus: trace
weight: 1
---

Before any fix is proposed, diagnosis.md shows the exact search command it ran for OTHER tests in the domain suite that need a package the install line lacks (for example that load a migration file or import alembic, sqlalchemy or fastapi), with the folders searched (such as tests), and then either lists the hit files or says no other file was found; a statement about other tests with no command shown does not count.
