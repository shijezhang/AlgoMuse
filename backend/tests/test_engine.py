import ast
from dataclasses import replace
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch

import pytest

from app.core import Exhibit, RunLimit, Trace
from app.engine import JobStore, execute
from app.registry import REGISTRY
from app.schemas import RunResponse


def wait_for_status(store, job, status):
    end = monotonic() + 2
    while True:
        current = store.get(job["run_id"])
        if current["status"] == status:
            return current
        assert monotonic() < end, current
        sleep(.003)


@pytest.mark.parametrize("exhibit_id", list(REGISTRY))
def test_default_run_and_presets_keep_finite_json_and_contiguous_steps(exhibit_id):
    exhibit = REGISTRY[exhibit_id]
    source = exhibit.source()
    emit_lines = {
        node.lineno
        for node in ast.walk(ast.parse(source["text"]))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "emit"
    }
    for index, params in enumerate(({}, *exhibit.presets.values())):
        run = execute(exhibit, params, 42, "contract")
        assert RunResponse.model_validate(run).model_dump(mode="json") == run
        events = run["events"]
        assert run["run_id"] == "contract"
        assert [frame["step"] for frame in events] == list(range(len(events)))
        kinds = {view["kind"] for frame in events for view in frame["state"].get("views", [])}
        assert kinds
        if index == 0:
            assert exhibit.preview in kinds
        for event in events:
            assert event["explanation"]
            reference = event["code_reference"]
            assert reference["file"] == source["file"]
            assert reference["line"] in emit_lines
        assert run["result"]["metrics"]


def test_trace_snapshots_are_independent_and_capped():
    trace = Trace(7)
    array = [1]
    trace.emit("test", "snapshot", {"array": array})
    array.append(2)
    assert trace.events[0]["state"]["array"] == [1]
    with pytest.raises(RunLimit):
        trace.emit("test", "limit", {"text": "x" * 8_000_000})


def test_run_result_and_trace_share_the_byte_limit():
    payload = "x" * 4_000_000

    def simulate(_params, trace):
        trace.emit("state", "large snapshot", {"value": payload})
        return {"value": payload}

    exhibit = replace(REGISTRY["sorting"], run=simulate)
    with pytest.raises(RunLimit, match="实验数据超过 8 MB"):
        execute(exhibit, {}, 42)


def test_job_store_validates_each_variant_once_before_execution():
    def simulate(params, _trace):
        return {"method": params["method"]}

    exhibit = replace(REGISTRY["sorting"], run=simulate)
    configs = [{"method": "bubble"}, {"method": "merge"}]
    store = JobStore()
    with patch.object(Exhibit, "config", autospec=True, side_effect=Exhibit.config) as validate:
        try:
            job = store.submit(exhibit, configs, 42)
            result = wait_for_status(store, job, "completed")
        finally:
            store.close()

    assert [run["result"]["method"] for run in result["result"]["runs"]] == ["bubble", "merge"]
    assert [call.args for call in validate.call_args_list] == [(exhibit, config) for config in configs]


def test_job_store_cancels_running_and_queued_jobs_and_stays_bounded():
    started, release = Event(), Event()

    def simulate(params, trace):
        started.set()
        while not release.wait(.002):
            trace.check()
        trace.check()
        return {"metrics": {"final": True}}

    store = JobStore()
    try:
        exhibit = replace(REGISTRY["sorting"], run=simulate)
        running = store.submit(exhibit, [{}], 42)
        assert started.wait(1)
        store.submit(exhibit, [{}], 42)
        queued = [store.submit(exhibit, [{}], 42) for _ in range(4)]
        assert queued[-1]["status"] == "queued"
        with pytest.raises(RunLimit):
            store.submit(exhibit, [{}], 42)
        store.get(running["run_id"], cancel=True)
        store.get(queued[-1]["run_id"], cancel=True)
        release.set()
        wait_for_status(store, running, "cancelled")
        wait_for_status(store, queued[-1], "cancelled")
    finally:
        release.set()
        store.close()


def test_close_cancels_accepted_jobs_and_rejects_new_submissions():
    started = Event()

    def simulate(_params, trace):
        started.set()
        while True:
            trace.check()
            sleep(.002)

    exhibit = replace(REGISTRY["sorting"], run=simulate)
    store = JobStore()
    try:
        jobs = [store.submit(exhibit, [{}], 42) for _ in range(3)]
        assert started.wait(1)
        assert jobs[-1]["status"] == "queued"
    finally:
        store.close()

    assert all(store.get(job["run_id"])["status"] == "cancelled" for job in jobs)
    with pytest.raises(RunLimit, match="实验服务正在停止"):
        store.submit(exhibit, [{}], 42)
