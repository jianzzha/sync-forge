import os


class PromptRenderer:
    def __init__(self, templates_dir: str | None = None):
        if templates_dir is None:
            pkg_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            self.templates_dir = os.path.normpath(os.path.join(pkg_root, "..", "templates"))
        else:
            self.templates_dir = templates_dir

    def render(self, template_name: str, **kwargs) -> str:
        template_path = os.path.join(self.templates_dir, template_name)
        with open(template_path) as f:
            content = f.read()
        for key, value in kwargs.items():
            content = content.replace(f"{{{{{key}}}}}", str(value))
        return content
