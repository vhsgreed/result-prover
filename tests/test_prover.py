import json
import sqlite3

import pytest

from result_prover import Status
from result_prover import adapters


def test_search_empty_success_is_empty_not_ok():
    v = adapters.prove_search("some query", results=[], backend_reported="success")
    assert v.status is Status.EMPTY
    assert v.usable is False
    assert "unknown" in v.message


def test_search_real_results_ok():
    v = adapters.prove_search("q", results=[{"url": "https://a.se", "title": "A"}])
    assert v.status is Status.OK and v.count == 1 and v.usable


def test_search_unshaped_results_suspicious():
    v = adapters.prove_search("q", results=[{"title": "no url"}, "junk"])
    assert v.status is Status.SUSPICIOUS


def test_search_runner_envelope():
    v = adapters.prove_search("q", runner=lambda q: {"status": "error", "results": []})
    assert v.status is Status.EMPTY
    assert v.evidence["backend_reported"] == "error"


def test_http_empty_200_is_suspicious():
    v = adapters.prove_http("https://x.se/", body=b"", status=200)
    assert v.status is Status.SUSPICIOUS
    assert v.evidence["bytes"] == 0


def test_http_500_is_error():
    v = adapters.prove_http("https://x.se/", body=b"err", status=503)
    assert v.status is Status.ERROR


def test_http_login_wall_is_suspicious():
    v = adapters.prove_http("https://x.se/private", body=b"<h1>Sign in to continue</h1>" * 4,
                            status=200)
    assert v.status is Status.SUSPICIOUS
    assert "login wall" in v.message


def test_http_normal_ok():
    v = adapters.prove_http("https://x.se/", body=b"<html>" + b"x" * 100 + b"</html>",
                            status=200, headers={"content-type": "text/html"})
    assert v.status is Status.OK and v.evidence["http_status"] == 200


def test_sql_zero_rows_is_empty(tmp_path):
    db = tmp_path / "t.sqlite"
    con = sqlite3.connect(db)
    con.execute("create table c(orgnr text)")
    con.execute("insert into c values ('5560000001')")
    con.commit()
    con.close()
    v = adapters.prove_sql(str(db), "select * from c where orgnr='nope'")
    assert v.status is Status.EMPTY
    v2 = adapters.prove_sql(str(db), "select * from c")
    assert v2.status is Status.OK and v2.count == 1


def test_sql_bad_query_is_error(tmp_path):
    db = tmp_path / "t.sqlite"
    sqlite3.connect(db).close()
    v = adapters.prove_sql(str(db), "select * from missing_table")
    assert v.status is Status.ERROR and "OperationalError" in v.message


def test_dns_disagreement_is_suspicious():
    v = adapters.prove_dns("saldoboken.se", "NS", answer=["a"],
                           resolver_answers={"1.1.1.1": ["cloudflare"], "8.8.8.8": ["hostup"]})
    assert v.status is Status.SUSPICIOUS
    assert v.evidence["resolvers_agree"] is False


def test_dns_all_empty_is_empty():
    v = adapters.prove_dns("nothing.se", "A", answer=[],
                           resolver_answers={"1.1.1.1": [], "8.8.8.8": []})
    assert v.status is Status.EMPTY


def test_dns_ok():
    v = adapters.prove_dns("x.se", "A", answer=["1.2.3.4"])
    assert v.status is Status.OK and v.count == 1


def test_mail_refused_is_error():
    v = adapters.prove_send("a@b.se", accepted=[], refused={"a@b.se": (550, b"no")})
    assert v.status is Status.ERROR


def test_mail_no_message_id_suspicious():
    v = adapters.prove_send("a@b.se", accepted=["a@b.se"], had_message_id=False)
    assert v.status is Status.SUSPICIOUS


def test_mail_ok():
    v = adapters.prove_send("a@b.se", accepted=["a@b.se"], had_message_id=True)
    assert v.status is Status.OK


def test_json_envelope_missing_payload():
    v = adapters.prove_json(json.dumps({"success": True}), "api", "result")
    assert v.status is Status.SUSPICIOUS
    v2 = adapters.prove_json(json.dumps({"success": True, "result": []}), "api", "result")
    assert v2.status is Status.OK
