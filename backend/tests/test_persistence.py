"""Tests for SQLite conversation and preference persistence."""

from backend.app.persistence import AppPersistence


def test_conversation_persistence_and_rename(tmp_path):
    persistence = AppPersistence(tmp_path / "knowly.db")
    conversation = persistence.create_conversation("Test chat")
    persistence.add_message(conversation["id"], "user", "What is the leave policy?")
    persistence.add_message(conversation["id"], "assistant", "Employees receive 15 days.", citations=[{"chunk_id": "c1", "source_filename": "leave.txt"}], evidence_status="supported")

    loaded = persistence.get_conversation(conversation["id"])
    assert loaded is not None
    assert len(loaded["messages"] ) == 2
    assert loaded["messages"][1]["evidence_status"] == "supported"

    renamed = persistence.rename_conversation(conversation["id"], "Leave policy")
    assert renamed["title"] == "Leave policy"


def test_preferences_round_trip(tmp_path):
    persistence = AppPersistence(tmp_path / "knowly.db")
    saved = persistence.set_preferences({"theme": "dark", "topK": 8, "reranker": False})
    assert saved["theme"] == "dark"
    assert persistence.get_preferences()["topK"] == "8"


def test_delete_conversation(tmp_path):
    persistence = AppPersistence(tmp_path / "knowly.db")
    conversation = persistence.create_conversation()
    persistence.add_message(conversation["id"], "user", "Question")
    assert persistence.delete_conversation(conversation["id"])
    assert persistence.get_conversation(conversation["id"]) is None
