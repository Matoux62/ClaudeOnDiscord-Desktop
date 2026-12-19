from claude_on_discord.core.names import NameStore


def test_names_are_saved_and_cleared(tmp_path):
    path = tmp_path / "names.json"
    names = NameStore(path)
    names.set(123, "  Big   Lea ")
    assert NameStore(path).get("123", "lea") == "Big Lea"
    names.set(123, " ")
    assert NameStore(path).get(123, "lea") == "lea"


def test_merge_keeps_existing_names(tmp_path):
    names = NameStore(tmp_path / "names.json")
    names.set(1, "Mine")
    assert names.merge({"1": "Old", "2": "New", "x": "Bad", "3": " "}) == 1
    assert names.get(1, "") == "Mine" and names.get(2, "") == "New"
