class ASRUnavailable(RuntimeError):
    """Raised when no speech engine is installed/configured."""


class ASRBackend:
    name = "base"

    def warm_up(self):
        pass

    def transcribe(self, path: str, language: str | None) -> str:  # pragma: no cover - interface
        raise NotImplementedError
