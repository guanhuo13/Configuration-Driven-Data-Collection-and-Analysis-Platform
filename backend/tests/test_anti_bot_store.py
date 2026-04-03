from pathlib import Path

from dcap.collection.anti_bot_store import GlobalAntiBotStore
from dcap.collection.models import AntiBotConfig


def test_global_anti_bot_store_should_persist_updates(tmp_path: Path) -> None:
    file_path = tmp_path / "global_anti_bot.json"
    store = GlobalAntiBotStore(file_path)

    updated = store.update(AntiBotConfig(request_retry_count=4, spoof_headers={"X-Test": "1"}))
    assert updated.request_retry_count == 4
    assert file_path.exists()

    reloaded_store = GlobalAntiBotStore(file_path)
    reloaded = reloaded_store.get()
    assert reloaded.request_retry_count == 4
    assert reloaded.spoof_headers == {"X-Test": "1"}


def test_global_anti_bot_store_should_fallback_to_default_on_invalid_file(tmp_path: Path) -> None:
    file_path = tmp_path / "global_anti_bot.json"
    file_path.write_text("{invalid-json", encoding="utf-8")

    store = GlobalAntiBotStore(file_path)
    config = store.get()

    assert config == AntiBotConfig()
    recovered = store.update(AntiBotConfig(request_retry_count=2))
    assert recovered.request_retry_count == 2

    reloaded_store = GlobalAntiBotStore(file_path)
    reloaded = reloaded_store.get()
    assert reloaded.request_retry_count == 2