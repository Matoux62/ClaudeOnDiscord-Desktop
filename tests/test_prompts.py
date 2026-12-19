import pytest

from claude_on_discord.core.prompts import BUILTIN, DEFAULT_TEXT, TEXT, PromptError, PromptStore


def names(store):
    return [p["name"] for p in store.public()[TEXT]["prompts"]]


def test_lifecycle(prompts, tmp_path):
    prompts.create(TEXT, "  Party   night ", "one")
    assert prompts.get(TEXT) == DEFAULT_TEXT
    prompts.select(TEXT, "Party night")
    prompts.update(TEXT, "Party night", "two")
    again = PromptStore(tmp_path / "prompts.json")
    assert again.get(TEXT) == "two"
    again.rename(TEXT, "Party night", "Night")
    assert again.public()[TEXT]["active"] == "Night"
    again.delete(TEXT, "Night")
    assert again.public()[TEXT]["active"] == BUILTIN and names(again) == [BUILTIN]


def test_default_prompt_is_read_only(prompts):
    for action in (lambda: prompts.update(TEXT, BUILTIN, "x"), lambda: prompts.delete(TEXT, BUILTIN),
                   lambda: prompts.rename(TEXT, BUILTIN, "x"), lambda: prompts.create(TEXT, BUILTIN, "x")):
        with pytest.raises(PromptError):
            action()


@pytest.mark.parametrize("name", ["", "   ", "x" * 41, "Taken"])
def test_bad_names_are_refused(prompts, name):
    prompts.create(TEXT, "Taken", "x")
    with pytest.raises(PromptError):
        prompts.create(TEXT, name, "x")


def test_damaged_file_is_ignored(tmp_path):
    path = tmp_path / "prompts.json"
    path.write_text('{"active": {"text": "Gone"}, "presets": {"text": {"Ok": "x", "Bad": 3}}}', encoding="utf-8")
    store = PromptStore(path)
    assert names(store) == [BUILTIN, "Ok"] and store.get(TEXT) == DEFAULT_TEXT
