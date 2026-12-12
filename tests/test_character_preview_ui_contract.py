"""Static UI contract for mixed D100 and D1000 character preview rolls."""

from pathlib import Path


def test_character_preview_ui_uses_d1000_for_constitution_rarity():
    html = Path("app/static/index.html").read_text(encoding="utf-8")
    script = Path("app/static/app.js").read_text(encoding="utf-8")

    assert "체질 희귀도 D1000" in html
    assert 'name="constitution_roll" type="number" min="1" max="1000"' in html
    assert "서버 판정 굴리기" in html
    assert "result.unclassified_rolls.constitution.roll" in script
    assert "result.unclassified_rolls.yin_yang.roll" in script
    assert "value.die" in script
    assert "unclassified_d100_rolls" not in script
