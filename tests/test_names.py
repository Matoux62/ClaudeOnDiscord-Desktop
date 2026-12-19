from claude_on_discord.core.names import NameStore


def test_names_are_saved_and_cleared(tmp_path):
    path = tmp_path / "names.json"
    names = NameStore(path)
    names.set(123, "  Big   Lea ")
    assert NameStore(path).get("123", "lea") == "Big Lea"
    names.set(123, " ")
    assert NameStore(path).get(123, "lea") == "lea"
