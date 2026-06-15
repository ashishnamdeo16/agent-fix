"""Assemble the LangGraph state machine from the nodes.

Linear backbone with two loops:
  * the success/exhaustion decision after each test run, and
  * the retry loop back to root-cause analysis.

Every decision is bounded by ``max_retries`` and the abort flag, so the graph is
guaranteed to terminate at the report node.
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from app.agents.graph.nodes import GraphNodes
from app.agents.graph.state import AgentState


def _route_after_baseline(state: AgentState) -> str:
    if state.aborted or state.resolved:
        return "report"
    return "failure_extract"


def _route_after_validate(state: AgentState) -> str:
    if state.aborted:
        return "report"
    if state.critic is not None and state.critic.approved:
        return "retest"
    return "retry_plan"


def _route_after_retest(state: AgentState) -> str:
    if state.resolved or state.aborted:
        return "report"
    if (state.retry_count + 1) < state.max_retries:
        return "retry_plan"
    return "report"


def _route_after_retry(state: AgentState) -> str:
    if state.aborted or state.retry_count >= state.max_retries:
        return "report"
    if state.retry_decision is not None and not state.retry_decision.should_continue:
        return "report"
    return "root_cause"


def build_graph(nodes: GraphNodes):
    """Compile the workflow graph for a given (per-job) set of bound nodes."""
    g: StateGraph = StateGraph(AgentState)

    g.add_node("intake", nodes.intake)
    g.add_node("analysis", nodes.analysis)
    g.add_node("env_detect", nodes.env_detect)
    g.add_node("deps_install", nodes.deps_install)
    g.add_node("baseline_test", nodes.baseline_test)
    g.add_node("failure_extract", nodes.failure_extract)
    g.add_node("root_cause", nodes.root_cause)
    g.add_node("fix_plan", nodes.fix_plan)
    g.add_node("patch_gen", nodes.patch_gen)
    g.add_node("patch_validate", nodes.patch_validate)
    g.add_node("retest", nodes.retest)
    g.add_node("retry_plan", nodes.retry_plan)
    g.add_node("report", nodes.report)

    g.set_entry_point("intake")
    g.add_edge("intake", "analysis")
    g.add_edge("analysis", "env_detect")
    g.add_edge("env_detect", "deps_install")
    g.add_edge("deps_install", "baseline_test")

    g.add_conditional_edges(
        "baseline_test", _route_after_baseline,
        {"failure_extract": "failure_extract", "report": "report"},
    )
    g.add_edge("failure_extract", "root_cause")
    g.add_edge("root_cause", "fix_plan")
    g.add_edge("fix_plan", "patch_gen")
    g.add_edge("patch_gen", "patch_validate")

    g.add_conditional_edges(
        "patch_validate", _route_after_validate,
        {"retest": "retest", "retry_plan": "retry_plan", "report": "report"},
    )
    g.add_conditional_edges(
        "retest", _route_after_retest,
        {"retry_plan": "retry_plan", "report": "report"},
    )
    g.add_conditional_edges(
        "retry_plan", _route_after_retry,
        {"root_cause": "root_cause", "report": "report"},
    )
    g.add_edge("report", END)

    return g.compile()
