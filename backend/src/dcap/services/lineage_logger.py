import json
from pathlib import Path
from threading import Lock

from dcap.models.ids import IDFactory
from dcap.models.lineage import LineageEvent


class JsonLineageLogger:
    def __init__(self, runs_root: Path) -> None:
        self.runs_root = runs_root
        self.runs_root.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def start_run(self, workflow_id: str) -> str:
        run_id = IDFactory.run_id()
        run_dir = self._run_dir(run_id)
        run_dir.mkdir(parents=True, exist_ok=True)
        metadata_path = run_dir / "meta.json"
        metadata = {"run_id": run_id, "workflow_id": workflow_id}
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        return run_id

    def log_event(self, run_id: str, event: LineageEvent) -> None:
        log_file = self._run_dir(run_id) / "lineage.jsonl"
        with self._lock:
            with log_file.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(event.model_dump(mode="json"), ensure_ascii=False) + "\n")

    def _run_dir(self, run_id: str) -> Path:
        return self.runs_root / run_id
