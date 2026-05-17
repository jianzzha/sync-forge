from sync_forge.analysis.crd import pr_touches_crd
from sync_forge.github.models import PRFile


def test_no_crd_files():
    files = [PRFile(filename="README.md"), PRFile(filename="main.go")]
    watched = ["config/crd/bases/example.yaml"]
    assert pr_touches_crd(files, watched) == []


def test_matching_crd_file():
    files = [
        PRFile(filename="README.md"),
        PRFile(filename="config/crd/bases/example.yaml", patch="@@ some diff"),
    ]
    watched = ["config/crd/bases/example.yaml"]
    result = pr_touches_crd(files, watched)
    assert len(result) == 1
    assert result[0].filename == "config/crd/bases/example.yaml"


def test_multiple_crd_files():
    files = [
        PRFile(filename="config/crd/bases/a.yaml"),
        PRFile(filename="config/crd/bases/b.yaml"),
        PRFile(filename="other/file.go"),
    ]
    watched = ["config/crd/bases/a.yaml", "config/crd/bases/b.yaml"]
    result = pr_touches_crd(files, watched)
    assert len(result) == 2


def test_empty_files():
    assert pr_touches_crd([], ["a.yaml"]) == []


def test_empty_watched():
    files = [PRFile(filename="anything.yaml")]
    assert pr_touches_crd(files, []) == []
