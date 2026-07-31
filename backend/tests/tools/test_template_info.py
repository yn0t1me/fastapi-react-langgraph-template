"""Tests for the deterministic template-information tool."""

from app.tools.template_info import TEMPLATE_INFO, get_template_info


def test_template_info_tool_is_deterministic_and_argument_free() -> None:
    """The example tool cannot consume ambient state or require user arguments."""

    assert get_template_info.invoke({}) == TEMPLATE_INFO
    assert get_template_info.invoke({}) == TEMPLATE_INFO
    assert get_template_info.args_schema is not None
    assert get_template_info.args_schema.model_json_schema()["properties"] == {}
