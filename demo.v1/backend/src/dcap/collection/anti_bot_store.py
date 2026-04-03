from threading import RLock

from dcap.collection.models import AntiBotConfig


class GlobalAntiBotStore:
    def __init__(self) -> None:
        self._lock = RLock()
        self._config = AntiBotConfig()

    def get(self) -> AntiBotConfig:
        with self._lock:
            return AntiBotConfig.model_validate(self._config.model_dump())

    def update(self, config: AntiBotConfig) -> AntiBotConfig:
        with self._lock:
            self._config = AntiBotConfig.model_validate(config.model_dump())
            return self.get()
