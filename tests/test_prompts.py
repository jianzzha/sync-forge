import os
import tempfile

from sync_forge.claude.prompts import PromptRenderer


def test_render_template():
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "test.md")
        with open(template_path, "w") as f:
            f.write("Hello {{NAME}}, your PR #{{PR_NUMBER}} was processed.")

        renderer = PromptRenderer(templates_dir=tmpdir)
        result = renderer.render("test.md", NAME="Alice", PR_NUMBER="42")
        assert result == "Hello Alice, your PR #42 was processed."


def test_render_no_vars():
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "plain.md")
        with open(template_path, "w") as f:
            f.write("No variables here.")

        renderer = PromptRenderer(templates_dir=tmpdir)
        result = renderer.render("plain.md")
        assert result == "No variables here."


def test_render_missing_var_untouched():
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "partial.md")
        with open(template_path, "w") as f:
            f.write("{{KNOWN}} and {{UNKNOWN}}")

        renderer = PromptRenderer(templates_dir=tmpdir)
        result = renderer.render("partial.md", KNOWN="value")
        assert result == "value and {{UNKNOWN}}"
