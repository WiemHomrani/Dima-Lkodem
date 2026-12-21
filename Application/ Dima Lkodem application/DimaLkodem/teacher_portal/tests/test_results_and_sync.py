import json

import pytest

from teacher_portal.core import packager, protocol as P
from teacher_portal.core.results_import import import_results_text
from teacher_portal.core.sync import FrameTransport, SyncClient, SyncError
from teacher_portal.tests.conftest import result_line
from educational_box.simulator.box_sim import SimulatedBox


def line(p, **kw):
    d = dict(sid=p["sid"], ex=p["e1"], mod=p["mid"], sel=1, correct=1, pts=5)
    d.update(kw)
    return result_line(**d)


def test_import_results_and_statistics(populated):
    r = populated["repo"]
    text = "\n".join([line(populated, rid="RES-AAAAAAAA-00000001-0001"),
                      line(populated, rid="RES-AAAAAAAA-00000002-0001", sel=0, attempt=2),
                      result_line(populated["sid"], populated["e2"], populated["mid"], 0, 0, 3,
                                  rid="RES-AAAAAAAA-00000003-0001")])
    rep = import_results_text(r, text)
    assert (rep.imported, rep.duplicates, rep.ok) == (3, 0, True)
    s = r.summarize(r.list_results())
    assert s["count"] == 3 and round(s["success_rate"]) == 67 and s["average_score"] == pytest.approx(8 / 3)
    prog = r.student_progress(populated["sid"])
    assert prog["exercises_done"] == 2 and prog["completion_rate"] == 100.0
    assert r.dashboard_stats()["completed"] == 3


def test_duplicate_import_is_idempotent(populated):
    r, text = populated["repo"], line(populated)
    assert import_results_text(r, text).imported == 1
    again = import_results_text(r, text)
    assert (again.imported, again.duplicates) == (0, 1)
    assert r.conn.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 1


def test_duplicate_inside_same_file(populated):
    rep = import_results_text(populated["repo"], line(populated) + "\n" + line(populated))
    assert (rep.imported, rep.duplicates) == (1, 1)


@pytest.mark.parametrize("mutate,reason", [
    (lambda p: line(p, sid="STU-DEADBEEF"), "unknown student"),
    (lambda p: line(p, ex="EX-DEADBEEF"), "unknown exercise"),
    (lambda p: line(p, mod="MOD-DEADBEEF"), "does not belong"),
    (lambda p: "{not json", "not valid JSON"),
    (lambda p: json.dumps({"schema_version": 1}), ""),
])
def test_invalid_results_rejected_atomically(populated, mutate, reason):
    good = line(populated, rid="RES-BBBBBBBB-00000001-0001")
    rep = import_results_text(populated["repo"], good + "\n" + mutate(populated))
    assert not rep.ok and reason in rep.rejected[0][1]
    assert populated["repo"].conn.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 0  # nothing partially imported


def test_inconsistent_score_rejected(populated):
    bad = json.loads(line(populated)); bad["score"] = 99
    rep = import_results_text(populated["repo"], json.dumps(bad))
    assert not rep.ok


@pytest.mark.parametrize("field,value", [
    ("correct_answer", 0),
    ("max_points", 4),
])
def test_result_metadata_must_match_exercise(populated, field, value):
    bad = json.loads(line(populated))
    bad[field] = value
    rep = import_results_text(populated["repo"], json.dumps(bad))
    assert not rep.ok
    assert rep.rejected[0][1].startswith(field)


# ------------------------------------------------------------ framing & sync (SIMULATED box)
def test_frame_roundtrip_and_corruption():
    f = P.encode_frame(P.CHUNK, 7, b"hello")
    assert P.decode_frame(f) == (P.CHUNK, 7, b"hello")
    for bad in (f[:-1], f[:-1] + b"\x00", b"\x00" + f[1:], f + b"x", b""):
        with pytest.raises(P.ProtocolError):
            P.decode_frame(bad)


@pytest.fixture
def linked(populated, tmp_path):
    packager.build_package(populated["repo"], populated["media_root"], tmp_path / "pkg")
    box = SimulatedBox()
    return populated, box, SyncClient(FrameTransport(box), populated["repo"], "sim"), tmp_path / "pkg"


def test_send_package_to_simulated_box(linked):
    p, box, client, pkg = linked
    client.send_package(pkg)
    assert box.active["manifest"]["package_version"] == 1
    assert set(box.active["files"]) == {f["path"] for f in box.active["manifest"]["files"]}
    assert p["repo"].conn.execute("SELECT status FROM sync_history ORDER BY id DESC").fetchone()[0] == "ok"


def test_student_assignment_requires_active_roster_member(linked):
    p, box, client, pkg = linked
    client.send_package(pkg)

    client.select_student(p["sid"])
    assert box.selected_student == p["sid"]

    result = line(p, rid="RES-DDDDDDDD-00000001-0001")
    box.results_log.extend((result + "\n").encode())
    report = client.pull_results()
    assert report.imported == 1
    saved = p["repo"].conn.execute(
        "SELECT student_id FROM results WHERE result_id=?",
        ("RES-DDDDDDDD-00000001-0001",),
    ).fetchone()
    assert saved["student_id"] == p["sid"]
    assert box.results_log == b""

    with pytest.raises(P.ProtocolError) as exc_info:
        client.select_student("STU-DEADBEEF")
    assert exc_info.value.code == P.E_STATE
    assert box.selected_student == p["sid"]


def test_send_package_reports_transfer_and_verification_progress(linked):
    _, box, client, pkg = linked
    progress = []

    client.send_package(pkg, progress_callback=lambda *event: progress.append(event))

    phases = [event[0] for event in progress]
    assert phases[0] == "connecting"
    assert phases[1] == "sending"
    assert "verifying" in phases
    assert phases[-1] == "complete"
    assert max(event[1] for event in progress) == progress[0][2]
    assert box.active is not None


def test_cancelled_package_transfer_aborts_staging(linked):
    _, box, client, pkg = linked

    def cancel_during_send(phase, completed, _total, _path):
        if phase == "sending" and completed:
            raise SyncError("transfer cancelled")

    with pytest.raises(SyncError, match="transfer cancelled"):
        client.send_package(pkg, progress_callback=cancel_during_send)

    assert box.active is None
    assert box.staging is None


def test_package_transfer_reports_unavailable_flash(linked):
    package_repo, _, _, pkg = linked
    box = SimulatedBox(flash_available=False)
    client = SyncClient(FrameTransport(box), package_repo["repo"], "sim")

    with pytest.raises(P.ProtocolError) as exc_info:
        client.send_package(pkg)

    assert exc_info.value.code == P.E_UNSUPPORTED
    assert "flash storage unavailable" in str(exc_info.value)
    assert box.active is None
    assert box.staging is None


def test_send_package_requires_final_active_package_confirmation(linked):
    p, box, client, pkg = linked
    handle = box._handle

    def acknowledge_without_commit(msg_type, payload):
        if msg_type == P.PKG_COMMIT:
            box.staging = None
            return P.ACK, b""
        return handle(msg_type, payload)

    box._handle = acknowledge_without_commit
    with pytest.raises(SyncError, match="did not report the new package as active"):
        client.send_package(pkg)

    assert box.active is None
    assert p["repo"].conn.execute("SELECT status FROM sync_history ORDER BY id DESC").fetchone()[0] == "failed"


def test_resend_same_version_refused(linked):
    _, _, client, pkg = linked
    client.send_package(pkg)
    with pytest.raises(SyncError):
        client.send_package(pkg)


def test_invalid_package_never_sent(linked):
    _, box, client, pkg = linked
    next(pkg.rglob("module.json")).write_text("{}")
    with pytest.raises(SyncError):
        client.send_package(pkg)
    assert box._count == 0 and box.active is None


def test_interrupted_transfer_leaves_no_old_package(linked, tmp_path):
    p, box, client, pkg = linked
    client.send_package(pkg)                                   # v1 active
    p["repo"].add_module("french", 1, "TEST v2")
    packager.build_package(p["repo"], p["media_root"], tmp_path / "pkg2")
    box.drop_after_requests = box._count + 6                    # cable pulled mid-transfer
    with pytest.raises(ConnectionError):
        client.send_package(tmp_path / "pkg2")
    assert box.active is None
    box.power_cycle(); box.drop_after_requests = None
    assert box.staging is None and box.active is None
    client.send_package(tmp_path / "pkg2")                      # retry succeeds
    assert box.active["manifest"]["package_version"] == 2
    statuses = [r[0] for r in p["repo"].conn.execute("SELECT status FROM sync_history ORDER BY id")]
    assert statuses == ["ok", "failed", "ok"]


def test_no_space_replacement_removes_old_package(linked, tmp_path):
    p, box, client, pkg = linked
    client.send_package(pkg)
    p["repo"].add_module("french", 1, "TEST v2")
    pkg2 = tmp_path / "pkg2"
    packager.build_package(p["repo"], p["media_root"], pkg2)
    box.free_bytes = 0

    with pytest.raises(P.ProtocolError) as exc_info:
        client.send_package(pkg2)

    assert exc_info.value.code == P.E_SPACE
    assert box.active is None
    assert box.staging is None


def test_box_rejects_corrupted_file_and_commit_without_all_files(linked):
    _, box, client, pkg = linked
    t = client.t
    manifest = json.loads((pkg / "manifest.json").read_text())
    t.request(P.PKG_BEGIN, P.jdump({"manifest": manifest}))
    f = manifest["files"][0]
    t.request(P.FILE_BEGIN, P.jdump({"path": f["path"], "size": f["size"], "sha256": f["sha256"]}))
    t.request(P.CHUNK, b"\x00\x00\x00\x00" + b"x" * f["size"])
    with pytest.raises(P.ProtocolError) as e:
        t.request(P.FILE_END, P.jdump({"path": f["path"]}))
    assert e.value.code == P.E_HASH
    with pytest.raises(P.ProtocolError) as e:
        t.request(P.PKG_COMMIT)
    assert e.value.code == P.E_INCOMPLETE and box.active is None


def test_box_rejects_out_of_order_and_no_space():
    box = SimulatedBox(free_bytes=10)
    t = FrameTransport(box)
    with pytest.raises(P.ProtocolError) as e:
        t.request(P.PKG_COMMIT)
    assert e.value.code == P.E_STATE
    with pytest.raises(P.ProtocolError) as e:
        t.request(P.PKG_BEGIN, P.jdump({"manifest": {"files": [{"size": 99}]}}))
    assert e.value.code == P.E_SPACE


def test_pull_results_from_simulated_box(populated):
    log = "\n".join([line(populated, rid="RES-CCCCCCCC-00000001-0001"),
                     line(populated, rid="RES-CCCCCCCC-00000002-0001", sel=0)]) + "\n"
    box = SimulatedBox(results_log=log.encode())
    client = SyncClient(FrameTransport(box), populated["repo"], "sim")
    rep = client.pull_results()
    assert rep.imported == 2 and box.results_log == b"" and box.exported_offset == 0
    assert client.pull_results().imported == 0                 # nothing new; acked data is not re-sent

    new_result = line(populated, rid="RES-CCCCCCCC-00000003-0001")
    box.results_log.extend((new_result + "\n").encode())
    assert client.pull_results().imported == 1
    assert box.results_log == b""


def test_results_ack_rejects_an_offset_past_the_pending_log():
    box = SimulatedBox(results_log=b"{}")
    transport = FrameTransport(box)
    with pytest.raises(P.ProtocolError) as exc_info:
        transport.request(P.RESULTS_ACK, P.jdump({"offset": 3}))
    assert exc_info.value.code == P.E_STATE


def test_rejected_results_are_not_acknowledged(populated):
    log = line(populated, sid="STU-DEADBEEF") + "\n"
    box = SimulatedBox(results_log=log.encode())
    rep = SyncClient(FrameTransport(box), populated["repo"], "sim").pull_results()
    assert not rep.ok and box.exported_offset == 0              # box keeps the data


def test_large_results_log_chunked(populated):
    lines = [line(populated, rid=f"RES-DDDDDDDD-{i:08X}-0001") for i in range(200)]
    box = SimulatedBox(results_log=("\n".join(lines) + "\n").encode())
    assert SyncClient(FrameTransport(box), populated["repo"], "sim").pull_results().imported == 200
