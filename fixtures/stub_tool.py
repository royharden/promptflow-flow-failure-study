from promptflow.core import tool


@tool(name="stub_tool")
def stub_tool(marker: str) -> str:
    """Local stub. FAIL is a synthetic fixture; there is no connection or network."""
    if marker == "FAIL":
        raise ValueError("synthetic stub failure for marker FAIL")
    if marker == "OK":
        return "stub-ok"
    raise ValueError("unexpected marker")
