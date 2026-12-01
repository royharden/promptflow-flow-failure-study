# Promptflow flow failure study

This study checks how the Promptflow executor records a failure in a one-node flow.
The Python fixture returns `stub-ok` for the `OK` input and raises a synthetic
`ValueError` for `FAIL`. The tests check the resulting flow and node statuses,
verify that `raise_ex=True` surfaces the error, and use negative controls to check
that the assertions reject incorrect results.

## Run locally

Use Linux, Python 3.10, and `libseccomp.so.2`. In an isolated virtual environment,
install the core and tracing packages from the
[pinned Microsoft Promptflow source](https://github.com/microsoft/promptflow/tree/33a68c9d3cf349d7fdfad1f41969af27543c0406).
Both package manifests at that revision declare version 1.18.0. The commands
below assume the pinned checkout is available at `../promptflow`.

```sh
git -C ../promptflow rev-parse HEAD
python -m pip install ../promptflow/src/promptflow-tracing ../promptflow/src/promptflow-core
python test_flow_failure.py
```

Confirm that the first command prints
`33a68c9d3cf349d7fdfad1f41969af27543c0406` before installing. Dependency setup
may require network access. The test runner is designed to run offline. It
clears the process environment, disables tracing, and verifies network denial
before importing Promptflow. The fixtures use in-memory storage and require no
cloud account, credentials, or model service.

## Attribution

The study and shared Linux network gate are by royharden. The gate originated
in the mypy typed-boundary study. Promptflow is a separate dependency from
Microsoft Corporation under the [MIT license at the pinned revision](https://github.com/microsoft/promptflow/blob/33a68c9d3cf349d7fdfad1f41969af27543c0406/LICENSE).
