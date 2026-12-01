from dataclasses import replace
from threading import Event
from time import monotonic, sleep

import pytest

from app.core import RunLimit, Trace
from app.engine import JobStore, execute
from app.registry import REGISTRY


@pytest.mark.parametrize("exhibit_id", list(REGISTRY))
def test_default_run_and_presets_keep_finite_json_and_contiguous_steps(exhibit_id):
    exhibit = REGISTRY[exhibit_id]
    for index, params in enumerate(({}, *exhibit.presets.values())):
        run = execute(exhibit, params, 42, "contract")
        events = run["events"]
        assert run["run_id"] == "contract"
        assert [frame["step"] for frame in events] == list(range(len(events)))
        kinds = {view["kind"] for frame in events for view in frame["state"].get("views", [])}
        assert kinds
        if index == 0:
            assert exhibit.preview in kinds
        assert all(evt["code_reference"]["line"] > 0 and evt["explanation"] for evt in events)
        assert run["result"]["metrics"]


def test_trace_snapshots_are_independent_and_capped():
    trace = Trace(7)
    array = [1]
    trace.emit("test", "snapshot", {"array": array})
    array.append(2)
    assert trace.events[0]["state"]["array"] == [1]
    with pytest.raises(RunLimit):
        trace.emit("test", "limit", {"text": "x" * 8_000_000})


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
        other = store.submit(exhibit, [{}], 42)
        queued = [store.submit(exhibit, [{}], 42) for _ in range(4)]
        assert queued[-1]["status"] == "queued"
        with pytest.raises(RunLimit):
            store.submit(exhibit, [{}], 42)
        store.get(running["run_id"], cancel=True)
        store.get(queued[-1]["run_id"], cancel=True)
        release.set()
        end = monotonic() + 2
        while monotonic() < end:
            if all(store.get(item["run_id"])["status"] == "cancelled" for item in (running, queued[-1])):
                break
            sleep(.003)
        assert store.get(running["run_id"])["status"] == "cancelled"
        assert store.get(queued[-1]["run_id"])["status"] == "cancelled"
    finally:
        release.set()
        store.pool.shutdown(wait=True, cancel_futures=True)
