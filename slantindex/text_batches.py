"""Load additive text-only research batches without rewriting legacy archives."""
import json


def text_batches(directory):
    folder = directory / "text-batches"
    if not folder.exists():
        return []
    # Separate batches from the same day may carry a descriptive filename suffix.
    return [json.loads(path.read_text()) for path in sorted(folder.glob("????-??-??*.json"))]
