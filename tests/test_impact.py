from sync_forge.claude.parser import parse_json_from_text


def test_parse_plain_json():
    text = '{"impact": true, "reason": "field changed", "changed_fields": ["spec.replicas"]}'
    result = parse_json_from_text(text)
    assert result["impact"] is True
    assert result["changed_fields"] == ["spec.replicas"]


def test_parse_fenced_json():
    text = '```json\n{"impact": false, "reason": "comments only", "changed_fields": []}\n```'
    result = parse_json_from_text(text)
    assert result["impact"] is False


def test_parse_json_with_surrounding_text():
    text = 'Here is my analysis:\n{"impact": true, "reason": "enum changed", "changed_fields": ["spec.type"]}\nDone.'
    result = parse_json_from_text(text)
    assert result is not None
    assert result["impact"] is True


def test_parse_invalid_json():
    result = parse_json_from_text("not json at all")
    assert result is None


def test_parse_empty():
    result = parse_json_from_text("")
    assert result is None
