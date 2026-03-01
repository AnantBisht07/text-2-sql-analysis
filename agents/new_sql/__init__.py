"""
New SQL Agent - Multi-Agent SQL System

This package implements an enhanced SQL Agent system with:
- Intent classification (INJECTION vs OUTPUT)
- Multi-agent orchestration
- Evaluation loop with retry mechanism
- Schema inference for data loading

Phase 1: Intent Agent + Basic Orchestrator
Phase 2: Schema Agent (INJECTION flow)
Phase 3: Judge Agent + Evaluation Loop
"""

from agents.new_sql.intent_agent import create_intent_agent
from agents.new_sql.orchestrator import new_sql_orchestrator

__all__ = [
    'create_intent_agent',
    'new_sql_orchestrator',
]
