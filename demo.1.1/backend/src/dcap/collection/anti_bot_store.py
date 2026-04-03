import json
from pathlib import Path
from threading import RLock

from dcap.collection.models import AntiBotConfig


class GlobalAntiBotStore:
    def __init__(self, file_path: Path | str | None = None) -> None:
        self._lock = RLock()
        self._file_path = Path(file_path) if file_path else None
        self._config = AntiBotConfig()
        if self._file_path is not None:
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            self._load_from_disk()

    def _load_from_disk(self) -> None:
        if self._file_path is None or not self._file_path.exists():
            return
        try:
            raw = json.loads(self._file_path.read_text(encoding="utf-8"))
            self._config = AntiBotConfig.model_validate(raw)
        except Exception:
            self._config = AntiBotConfig()

    def _persist_to_disk(self) -> None:
        if self._file_path is None:
            return
        payload = self._config.model_dump(mode="json")
        temp_path = self._file_path.with_suffix(f"{self._file_path.suffix}.tmp")
        temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(self._file_path)

    def get(self) -> AntiBotConfig:
        with self._lock:
            return AntiBotConfig.model_validate(self._config.model_dump())

    def update(self, config: AntiBotConfig) -> AntiBotConfig:
        with self._lock:
            self._config = AntiBotConfig.model_validate(config.model_dump())
            self._persist_to_disk()
            return self.get()
