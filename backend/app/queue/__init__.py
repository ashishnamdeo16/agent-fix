"""Job queue abstraction.

``JobQueue`` interface with an in-memory ``asyncio.Queue`` backend for the MVP
and a Redis backend for horizontal scale (Phase 2).
"""
