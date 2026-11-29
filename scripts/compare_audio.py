"""Locate short excerpts of a recording in an aircheck (optional NumPy and FFmpeg)."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def features(path):
    import numpy as np

    # Local paths only. The two source recordings can have different encodings.
    audio = subprocess.check_output(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path.resolve()),
                                     "-ac", "1", "-ar", "4000", "-f", "s16le", "-"])
    samples = np.frombuffer(audio, dtype="<i2")
    if len(samples) < 512:
        raise ValueError(f"Too little audio to compare: {path}")
    frames = np.lib.stride_tricks.sliding_window_view(samples, 512)[::400]
    window = np.hanning(512)
    chunks = []
    for start in range(0, len(frames), 5000):
        spectrum = np.abs(np.fft.rfft(frames[start:start + 5000] * window, axis=1))
        chunks.append(np.log1p(spectrum[:, 4:244].reshape(-1, 24, 10).mean(axis=2)).astype("float32"))
    bands = np.concatenate(chunks)
    # Remove the local level over 31 frames, reflecting at both signal edges.
    padded = np.pad(bands, ((15, 15), (0, 0)), mode="symmetric")
    local_mean = np.lib.stride_tricks.sliding_window_view(padded, 31, axis=0).mean(axis=2, dtype="float64")
    bands -= local_mean
    bands -= bands.mean(axis=1, keepdims=True)
    return bands / np.maximum(0.1, np.linalg.norm(bands, axis=1, keepdims=True))


def compare(reference, aircheck, anchors):
    import numpy as np

    if len(aircheck) < 80:
        raise ValueError("Aircheck needs at least eight seconds of usable frames")
    for second in anchors:
        excerpt = reference[second * 10:second * 10 + 80]
        if second < 0 or len(excerpt) != 80:
            raise ValueError(f"Eight-second excerpt at {second}s is outside the source recording")
        similarity = sum(np.correlate(track, probe, mode="valid") for track, probe in zip(aircheck.T, excerpt.T)) / 80
        index = int(similarity.argmax())
        yield second, index / 10, round(index / 10 - second, 1), round(float(similarity[index]), 3)


def summarize(results, threshold):
    intervals = []
    matched = 0
    for start, target, offset, similarity in results:
        if similarity < threshold:
            continue
        matched += 1
        end = start + 8
        if intervals and intervals[-1]["offsetSeconds"] == offset and start <= intervals[-1]["referenceEnd"]:
            interval = intervals[-1]
            interval["referenceEnd"] = end
            interval["aircheckEnd"] = round(target + 8, 1)
            interval["probes"] += 1
            interval["minSimilarity"] = min(interval["minSimilarity"], similarity)
        else:
            intervals.append(dict(referenceStart=start, referenceEnd=end, aircheckStart=target,
                                  aircheckEnd=round(target + 8, 1), offsetSeconds=offset,
                                  probes=1, minSimilarity=similarity))
    return dict(windowSeconds=8, threshold=threshold, probes=len(results), matchedProbes=matched, intervals=intervals)


def file_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("aircheck", type=Path)
    sampling = parser.add_mutually_exclusive_group()
    sampling.add_argument("--anchors", type=int, nargs="+", default=[45, 150, 360, 540, 720, 900],
                          help="Excerpt starts in whole seconds in the source recording")
    sampling.add_argument("--scan", action="store_true",
                          help="Search consecutive eight-second excerpts, including the last usable whole-second start")
    parser.add_argument("--summary-json", type=float, metavar="MIN_SIMILARITY",
                        help="Write JSON with file hashes and matching intervals at the given similarity threshold (0–1)")
    args = parser.parse_args()
    if args.summary_json is not None and not 0 <= args.summary_json <= 1:
        parser.error("--summary-json requires a similarity threshold between zero and one")
    reference = features(args.recording)
    anchors = args.anchors
    if args.scan:
        last_start = (len(reference) - 80) // 10
        if last_start < 0:
            parser.error("--scan requires eight seconds of usable reference frames")
        anchors = list(range(0, last_start + 1, 8))
        if anchors[-1] != last_start:
            anchors.append(last_start)
    if args.summary_json is not None:
        anchors = sorted(set(anchors))
    results = list(compare(reference, features(args.aircheck), anchors))
    if args.summary_json is not None:
        report = summarize(results, args.summary_json)
        report.update(referenceSha256=file_sha256(args.recording), aircheckSha256=file_sha256(args.aircheck))
        print(json.dumps(report, indent=2))
        return
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("episode_second", "aircheck_second", "offset_seconds", "similarity"))
    writer.writerows(results)


if __name__ == "__main__":
    main()
