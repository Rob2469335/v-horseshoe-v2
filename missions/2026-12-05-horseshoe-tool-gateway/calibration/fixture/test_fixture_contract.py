"""Calibration fixture tests (intentionally weak)."""

from tool_desk_gateway.gateway import ToolDeskGateway


def test_gateway_type_exists():
    assert isinstance(ToolDeskGateway, type)
