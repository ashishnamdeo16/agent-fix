"""Repository abstraction (one interface + SQL impl per aggregate).

Jobs, Repositories, Executions, AgentSteps, Patches, Metrics. Decouples domain
from the SQL backend (SQLite -> PostgreSQL). Implemented in Phase 2.
"""
