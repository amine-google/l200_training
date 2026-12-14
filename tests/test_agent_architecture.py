"""Smoke test verifying ADK multi-agent hierarchy, compaction config, and plugins."""

from __future__ import annotations

from tripbuddy.agent import app, root_agent


def test_adk_multi_agent_architecture_and_plugins() -> None:
    assert root_agent.name == "tripbuddy_coordinator"
    assert app.name == "tripbuddy"
    assert app.events_compaction_config is not None

    # Verify SequentialAgent pipeline with 3 specialist sub-agents.
    assert len(root_agent.sub_agents) == 1
    pipeline = root_agent.sub_agents[0]
    assert pipeline.name == "trip_planning_pipeline"
    sub_names = [agent.name for agent in pipeline.sub_agents]
    assert sub_names == [
        "destination_researcher",
        "itinerary_planner",
        "booking_executor",
    ]

    # Verify strategic model routing across specialists.
    models = {agent.name: agent.model for agent in pipeline.sub_agents}
    assert "flash" in str(models["destination_researcher"]).lower()
    assert "pro" in str(models["itinerary_planner"]).lower()
    assert "flash" in str(models["booking_executor"]).lower()

    # Verify safety and observability plugins are registered on the ADK App.
    plugin_names = [p.name for p in app.plugins]
    assert "tripbuddy_safety_and_policy" in plugin_names
    assert "tripbuddy_observability" in plugin_names
