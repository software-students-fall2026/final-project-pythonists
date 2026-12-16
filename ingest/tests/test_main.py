from unittest.mock import MagicMock

import pytest

import main

@pytest.fixture
def data():
    return main.load(main.DEFAULT_SEED_DIR)

def test_seed_files_are_valid(data):
    main.check(data)
    assert data["courses"] and data["sections"]
    assert {r["_id"] for r in data["requirements"]} >= {"cs-ba-cas", "ima-bfa-tisch"}


def test_bad_data_is_reported_and_not_written(data, monkeypatch):
    data["courses"][0]["credits"] = "four"
    data["sections"][0]["component"] = "XYZ"
    data["sections"][0]["meetings"] = [{"day": "Someday", "start_min": 5, "end_min": 1}]
    data["requirements"][0]["rules"] = {"type": "mystery"}
    monkeypatch.setattr(main, "load", lambda seed_dir: data)
    db = MagicMock()
    with pytest.raises(ValueError) as error:
        main.run_once(db, None)
    for problem in ("credits", "component", "bad meeting day", "unknown rule type"):
        assert problem in str(error.value)
    db.__getitem__.assert_not_called()

def test_save_upserts_by_id():
    db = MagicMock()
    main.save(db, {"courses": [{"_id": "CSCI-UA 202"}], "sections": []})
    db["courses"].bulk_write.assert_called_once_with(
        [main.ReplaceOne({"_id": "CSCI-UA 202"}, {"_id": "CSCI-UA 202"}, upsert=True)]
    )

@pytest.mark.parametrize(
    "error, delay", [(None, main.REFRESH_SECONDS), (ValueError("bad"), main.RETRY_SECONDS)]
)
def test_main_waits_then_retries_sooner_after_failure(monkeypatch, error, delay):
    sleep = MagicMock()
    monkeypatch.setattr(main, "MongoClient", MagicMock())
    monkeypatch.setattr(main, "run_once", MagicMock(side_effect=error))
    monkeypatch.setattr(main.time, "sleep", sleep)
    main.main(max_loops=1)
    sleep.assert_called_once_with(delay)