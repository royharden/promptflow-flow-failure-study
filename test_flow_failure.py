"""Record a Prompt Flow line failure from the pinned FlowExecutor and a stub tool.

The executor, run status, and node error are the library's. This file does not
replace them and does not monkeypatch them. Network denial is installed before
those imports.
"""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures"
SUCCESS_TOKEN = "stub-ok"
FAILURE_TEXT = "synthetic stub failure for marker FAIL"


def isolate_process_env():
    local = ROOT / ".local" / "tmp"
    local.mkdir(parents=True, exist_ok=True)
    os.environ.clear()
    os.environ.update({
        "HOME": str(local),
        "TMPDIR": str(local),
        "TMP": str(local),
        "TEMP": str(local),
        "PATH": os.defpath,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "PF_DISABLE_TRACING": "true",
        "OTEL_SDK_DISABLED": "true",
    })


def install_network_denial():
    if sys.platform != "linux":
        raise RuntimeError("the network gate only runs on Linux")
    sys.path.insert(0, str(ROOT))
    from network_gate import verify_tree
    verify_tree()


def load_rows():
    rows = []
    for line in (FIXTURE / "lines.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    if [row["marker"] for row in rows] != ["OK", "FAIL"]:
        raise AssertionError("fixture markers drifted")
    return rows


def make_executor(raise_ex):
    from promptflow.executor.flow_executor import FlowExecutor
    from promptflow.storage._run_storage import DummyRunStorage
    return FlowExecutor.create(
        flow_file=FIXTURE / "flow.dag.yaml",
        connections={},
        working_dir=FIXTURE,
        storage=DummyRunStorage(),
        raise_ex=raise_ex,
        line_timeout_sec=30,
        env_exporter_setup=False,
    )


def run_marker(marker, raise_ex=False):
    executor = make_executor(raise_ex=raise_ex)
    return executor.exec_line({"marker": marker}, index=0, validate_inputs=True)


def error_message(error):
    if not error:
        return ""
    if isinstance(error, dict):
        return str(error.get("message", ""))
    return str(error)


def require_recorded_failure(result):
    """Fail unless the real line result records the stub failure."""
    from promptflow.contracts.run_info import Status
    status = result.run_info.status
    message = error_message(result.run_info.error)
    node = result.node_run_infos.get("stub_tool")
    output = result.output or {}
    if status != Status.Failed:
        raise AssertionError(f"flow status {status} is not Failed")
    if FAILURE_TEXT not in message:
        raise AssertionError(f"flow error missing stub text: {message}")
    if node is None or node.status != Status.Failed:
        raise AssertionError("stub_tool node was not Failed")
    if FAILURE_TEXT not in error_message(node.error):
        raise AssertionError("stub_tool node error missing stub text")
    if output.get("echoed") == SUCCESS_TOKEN:
        raise AssertionError("failed line returned the success token")


def require_recorded_success(result):
    from promptflow.contracts.run_info import Status
    status = result.run_info.status
    node = result.node_run_infos.get("stub_tool")
    output = result.output or {}
    if status != Status.Completed:
        raise AssertionError(f"flow status {status} is not Completed")
    if result.run_info.error:
        raise AssertionError(f"successful line carried an error: {result.run_info.error}")
    if node is None or node.status != Status.Completed:
        raise AssertionError("stub_tool node was not Completed")
    if output.get("echoed") != SUCCESS_TOKEN:
        raise AssertionError(f"success output was {output!r}")


class FlowFailureTests(unittest.TestCase):
    def test_fixture_lines_hit_real_executor(self):
        from promptflow.contracts.run_info import Status
        rows = load_rows()
        executor = make_executor(raise_ex=False)
        results = {}
        for index, row in enumerate(rows):
            results[row["marker"]] = executor.exec_line(
                {"marker": row["marker"]}, index=index, validate_inputs=True,
            )
        require_recorded_success(results["OK"])
        require_recorded_failure(results["FAIL"])
        self.assertEqual(results["OK"].run_info.status, Status.Completed)
        self.assertEqual(results["FAIL"].run_info.status, Status.Failed)
        self.assertNotEqual(
            results["OK"].run_info.run_id, results["FAIL"].run_info.run_id,
        )

    def test_raise_ex_surfaces_stub_text(self):
        with self.assertRaises(Exception) as caught:
            run_marker("FAIL", raise_ex=True)
        self.assertIn(FAILURE_TEXT, str(caught.exception))
        self.assertNotIn("connection", str(caught.exception).lower())

    def test_negative_control_success_claim_on_failed_line(self):
        """A swallowed failure (Completed, no error) must not satisfy this claim."""
        from promptflow.contracts.run_info import Status
        result = run_marker("FAIL", raise_ex=False)
        with self.assertRaises(AssertionError):
            self.assertTrue(
                result.run_info.status == Status.Completed and not result.run_info.error
            )

    def test_negative_control_checker_rejects_swallowed_failure(self):
        """A no-op checker would accept this fabricated success and fail the control."""
        from promptflow.contracts.run_info import Status
        swallowed = type("Swallowed", (), {})()
        swallowed.run_info = type("Run", (), {
            "status": Status.Completed,
            "error": None,
        })()
        swallowed.node_run_infos = {
            "stub_tool": type("Node", (), {"status": Status.Completed, "error": None})(),
        }
        swallowed.output = {"echoed": SUCCESS_TOKEN}
        with self.assertRaises(AssertionError):
            require_recorded_failure(swallowed)

    def test_negative_control_checker_rejects_success_as_failure(self):
        result = run_marker("OK", raise_ex=False)
        with self.assertRaises(AssertionError):
            require_recorded_failure(result)


if __name__ == "__main__":
    isolate_process_env()
    install_network_denial()
    unittest.main(verbosity=2)
