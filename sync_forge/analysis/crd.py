from sync_forge.github.models import PRFile


def pr_touches_crd(files: list[PRFile], watched_paths: list[str]) -> list[PRFile]:
    return [f for f in files if f.filename in watched_paths]
