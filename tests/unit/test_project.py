# Batch 1 — repository foundation verification
def test_project_package_is_importable() -> None:
    import app

    assert app.__doc__ == "AgriFlow application package."


def test_worker_defaults_to_local_queue(monkeypatch) -> None:
    monkeypatch.delenv("QUEUE_URL", raising=False)
    from app.workers.local_queue import LocalQueue
    from app.workers.main import create_queue

    assert isinstance(create_queue(), LocalQueue)
