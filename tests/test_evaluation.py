import json

from evaluation.run import DATASET, evaluate_case, run_evaluation


def test_gemini_evaluation_resumes_after_quota_error(tmp_path, monkeypatch):
    cases = json.loads(DATASET.read_text())[:2]
    calls = []
    quota_exhausted = True

    def simulated_case(case, path, *, mode, interval):
        calls.append((mode, case["id"]))
        result = evaluate_case(case, path, mode="offline", interval=0)
        if quota_exhausted and mode == "v1" and case == cases[1]:
            result["provider_failures"] = ["gemini_http_429"]
        return result

    monkeypatch.setattr("evaluation.run.evaluate_case", simulated_case)
    runs = run_evaluation(cases, gemini=True, interval=0, out=tmp_path)
    assert [run["case_count"] for run in runs] == [2, 1, 0]
    assert runs[1]["stopped"]["provider_failures"] == ["gemini_http_429"]
    assert not any(mode == "v2" for mode, _ in calls)

    quota_exhausted = False
    calls.clear()
    runs = run_evaluation(cases, gemini=True, interval=0, out=tmp_path)
    assert all(run["complete"] for run in runs)
    assert ("v1", cases[0]["id"]) not in calls
    assert ("v1", cases[1]["id"]) in calls
    assert [(mode, case_id) for mode, case_id in calls if mode == "v2"] == [
        ("v2", case["id"]) for case in cases
    ]
