from claude_on_discord.system.windows import colorref


def test_colorref_swaps_red_and_blue():
    assert colorref("#123456") == 0x563412
