"""Rights-aware local dataset preparation for DreamCo Media Studio.

This module prepares metadata-labelled datasets; it does not perform ASR, infer consent,
or certify that the resulting data is legally usable. Longer speech recordings require
timestamp-aligned segment annotations so a transcript is never copied onto unrelated clips.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import av
import soundfile as sf
import torch
import torch.nn.functional as F
import torchvision.io as tvio

AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv"}


class DatasetPreparationError(RuntimeError):
    """Invalid, unsafe, or insufficiently labelled media input."""


class DreamCoDatasetPreparer:
    def __init__(self, raw_root: str | Path = "raw_media", out_root: str | Path = "data", sample_rate: int = 24000):
        if sample_rate != 24000:
            raise ValueError("canonical sample rate is 24 kHz")
        self.raw_root = Path(raw_root).resolve()
        self.out_root = Path(out_root).resolve()
        self.sample_rate = sample_rate
        self.audio_out = self.out_root / "train_audio"
        self.music_out = self.out_root / "train_music"
        self.image_out = self.out_root / "train_images"
        for directory in (self.audio_out, self.music_out, self.image_out):
            directory.mkdir(parents=True, exist_ok=True)
            self._assert_output_path(directory)

    @staticmethod
    def _label(value: str) -> str:
        result = re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_").lower()
        if not result or result in {".", ".."}:
            raise DatasetPreparationError("invalid_source_label")
        return result[:64]

    @staticmethod
    def _hash(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _assert_output_path(self, path: Path) -> None:
        if path.is_symlink():
            raise DatasetPreparationError("output_path_must_not_be_symlink")
        try:
            path.resolve().relative_to(self.out_root)
        except ValueError as exc:
            raise DatasetPreparationError("output_path_outside_output_root") from exc

    def _safe_sidecar(self, source: Path, sidecar: Path, *, required: bool) -> Path | None:
        if sidecar.is_symlink():
            raise DatasetPreparationError("sidecar_must_not_be_symlink")
        if not sidecar.is_file():
            if required:
                raise DatasetPreparationError(f"required_sidecar_missing:{sidecar.name}")
            return None
        try:
            sidecar.resolve().relative_to(self.raw_root)
        except ValueError as exc:
            raise DatasetPreparationError("sidecar_outside_raw_root") from exc
        return sidecar

    def _read_text_sidecar(self, source: Path, *, required: bool = False) -> str | None:
        sidecar = self._safe_sidecar(source, source.with_suffix(".txt"), required=required)
        if sidecar is None:
            return None
        try:
            value = sidecar.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise DatasetPreparationError("text_sidecar_unreadable") from exc
        if required and not value:
            raise DatasetPreparationError(f"empty_text_sidecar:{sidecar.name}")
        return value or None

    def _rights(self, source: Path) -> dict[str, Any]:
        if source.is_symlink() or not source.is_file():
            raise DatasetPreparationError("source_must_be_regular_file")
        try:
            source.resolve().relative_to(self.raw_root)
        except ValueError as exc:
            raise DatasetPreparationError("source_outside_raw_root") from exc
        sidecar = self._safe_sidecar(source, source.with_suffix(source.suffix + ".rights.json"), required=False)
        if sidecar is None:
            raise PermissionError(f"rights_sidecar_required:{source.name}")
        try:
            record = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DatasetPreparationError("invalid_rights_sidecar") from exc
        if (
            not isinstance(record, dict)
            or record.get("training_use_approved") is not True
            or not str(record.get("license", "")).strip()
            or not str(record.get("consent_record", "")).strip()
        ):
            raise PermissionError(f"training_rights_not_approved:{source.name}")
        return record

    def _audio(self, source: Path) -> torch.Tensor:
        """Decode supported containers with PyAV and resample/downmix to 24 kHz mono."""
        chunks: list[torch.Tensor] = []
        try:
            with av.open(str(source), mode="r") as container:
                stream = next((item for item in container.streams if item.type == "audio"), None)
                if stream is None:
                    raise DatasetPreparationError(f"audio_stream_missing:{source.name}")
                resampler = av.AudioResampler(format="fltp", layout="mono", rate=self.sample_rate)
                for frame in container.decode(stream):
                    for output in resampler.resample(frame):
                        array = output.to_ndarray()
                        if array.ndim == 2:
                            array = array[0]
                        chunks.append(torch.from_numpy(array.copy()).float())
                for output in resampler.resample(None):
                    array = output.to_ndarray()
                    if array.ndim == 2:
                        array = array[0]
                    chunks.append(torch.from_numpy(array.copy()).float())
        except DatasetPreparationError:
            raise
        except Exception as exc:
            raise DatasetPreparationError(f"audio_decode_failed:{source.name}") from exc
        if not chunks:
            raise DatasetPreparationError(f"empty_audio:{source.name}")
        waveform = torch.cat(chunks).unsqueeze(0)
        if not torch.isfinite(waveform).all():
            raise DatasetPreparationError("non_finite_audio")
        peak = waveform.abs().max()
        if peak > 1e-6:
            waveform = waveform / peak * 0.95
        return waveform

    def _tags(self, waveform: torch.Tensor) -> list[str]:
        sample = waveform[0, : self.sample_rate * 2]
        if sample.numel() < 2:
            return ["short"]
        magnitude = torch.fft.rfft(sample).abs()
        frequencies = torch.fft.rfftfreq(sample.numel(), d=1 / self.sample_rate)
        centroid = (magnitude * frequencies).sum() / magnitude.sum().clamp_min(1e-8)
        rms = waveform.square().mean().sqrt()
        return [
            "heuristic_bright" if centroid.item() >= 2200 else "heuristic_warm",
            "heuristic_energetic" if rms.item() >= 0.18 else "heuristic_smooth",
        ]

    def _bpm(self, waveform: torch.Tensor) -> float | None:
        """Return a rough autocorrelation estimate, or None when the signal is insufficient."""
        hop = 512
        sample = waveform[0]
        if sample.numel() < 1024 + hop * 100:
            return None
        energy = sample.unfold(0, 1024, hop).square().mean(-1)
        onset = F.relu(energy[1:] - energy[:-1])
        onset = onset - onset.mean()
        frames_per_second = self.sample_rate / hop
        low = max(1, int(frames_per_second * 60 / 180))
        high = min(onset.numel() - 1, int(frames_per_second * 60 / 65))
        if high <= low:
            return None
        scores = torch.stack([(onset[:-lag] * onset[lag:]).sum() for lag in range(low, high + 1)])
        if not torch.isfinite(scores).all() or scores.max().item() <= 1e-8:
            return None
        estimate = 60 * frames_per_second / (low + int(scores.argmax()))
        return round(float(estimate), 1) if math.isfinite(estimate) else None

    def _write_json(self, path: Path, data: dict[str, Any]) -> None:
        self._assert_output_path(path.parent)
        if path.is_symlink():
            raise DatasetPreparationError("refusing_to_overwrite_symlink")
        path.write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf-8")

    def _voice_segments(self, source: Path, waveform: torch.Tensor, clip_seconds: float) -> list[dict[str, Any]]:
        duration = waveform.size(1) / self.sample_rate
        segments_path = source.with_suffix(source.suffix + ".segments.json")
        segments_sidecar = self._safe_sidecar(source, segments_path, required=False)
        if segments_sidecar is None:
            try:
                transcript = self._read_text_sidecar(source, required=True)
            except DatasetPreparationError as exc:
                raise DatasetPreparationError(f"transcript_required:{source.name}") from exc
            if duration > clip_seconds + 1e-3:
                raise DatasetPreparationError(
                    f"transcript_alignment_required:{source.name}; add {segments_path.name} with timestamped segments"
                )
            return [{"start_seconds": 0.0, "end_seconds": duration, "text": transcript}]

        try:
            payload = json.loads(segments_sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DatasetPreparationError("invalid_transcript_segments_json") from exc
        rows = payload.get("segments") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or not rows:
            raise DatasetPreparationError("transcript_segments_required")
        result = []
        previous_end = 0.0
        for row in rows:
            if not isinstance(row, dict):
                raise DatasetPreparationError("invalid_transcript_segment")
            start = row.get("start_seconds")
            end = row.get("end_seconds")
            text = row.get("text")
            if (
                isinstance(start, bool) or isinstance(end, bool)
                or not isinstance(start, (int, float)) or not isinstance(end, (int, float))
                or not math.isfinite(float(start)) or not math.isfinite(float(end))
                or not isinstance(text, str) or not text.strip()
            ):
                raise DatasetPreparationError("invalid_transcript_segment_fields")
            start, end = float(start), float(end)
            if start < previous_end or end <= start or end > duration + 1e-3:
                raise DatasetPreparationError("transcript_segments_must_be_ordered_and_within_audio")
            if end - start > clip_seconds + 1e-3:
                raise DatasetPreparationError("transcript_segment_exceeds_clip_duration")
            if end - start < 0.25:
                raise DatasetPreparationError("transcript_segment_too_short")
            result.append({"start_seconds": start, "end_seconds": end, "text": text.strip()})
            previous_end = end
        return result

    def prepare_voice_clips(self, clip_seconds: float = 4.0, silence_threshold: float = 0.015) -> int:
        root = self.raw_root / "voice"
        if not root.exists():
            return 0
        if clip_seconds <= 0 or silence_threshold < 0:
            raise ValueError("invalid clip settings")
        count = 0
        target_samples = int(clip_seconds * self.sample_rate)
        if target_samples < 1:
            raise ValueError("clip_seconds is too small")
        for speaker_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
            speaker = self._label(speaker_dir.name)
            target = self.audio_out / speaker
            target.mkdir(parents=True, exist_ok=True)
            self._assert_output_path(target)
            for source in sorted(p for p in speaker_dir.iterdir() if p.suffix.lower() in AUDIO_EXTENSIONS):
                rights = self._rights(source)
                waveform = self._audio(source)
                digest = self._hash(source)
                segments = self._voice_segments(source, waveform, clip_seconds)
                for index, segment in enumerate(segments):
                    start = max(0, int(round(segment["start_seconds"] * self.sample_rate)))
                    end = min(waveform.size(1), int(round(segment["end_seconds"] * self.sample_rate)))
                    clip = waveform[:, start:end]
                    if clip.numel() == 0:
                        raise DatasetPreparationError("empty_transcript_aligned_clip")
                    if clip.square().mean().sqrt().item() < silence_threshold:
                        continue
                    valid_samples = clip.size(1)
                    if valid_samples < target_samples:
                        clip = F.pad(clip, (0, target_samples - valid_samples))
                    stem = f"{digest[:16]}_{index:04d}"
                    output = target / f"{stem}.wav"
                    if output.is_symlink():
                        raise DatasetPreparationError("refusing_to_overwrite_symlink")
                    sf.write(str(output), clip.squeeze(0).numpy(), self.sample_rate)
                    transcript_output = output.with_suffix(".txt")
                    if transcript_output.is_symlink():
                        raise DatasetPreparationError("refusing_to_overwrite_symlink")
                    transcript_output.write_text(segment["text"], encoding="utf-8")
                    self._write_json(
                        output.with_suffix(".json"),
                        {
                            "source_sha256": digest,
                            "source_name": source.name,
                            "speaker_id": speaker,
                            "transcript": segment["text"],
                            "segment_start_seconds": segment["start_seconds"],
                            "segment_end_seconds": segment["end_seconds"],
                            "valid_samples": valid_samples,
                            "padded_to_samples": target_samples,
                            "heuristic_tags": self._tags(clip),
                            "rights": rights,
                            "sample_rate": self.sample_rate,
                            "clip_index": index,
                            "transcript_alignment": "timestamped" if len(segments) > 1 or segments[0]["start_seconds"] > 0 or segments[0]["end_seconds"] < (waveform.size(1) / self.sample_rate) - 1e-3 else "whole_source",
                        },
                    )
                    count += 1
        return count

    def prepare_music_tracks(self, segment_seconds: float = 8.0) -> int:
        root = self.raw_root / "music"
        if not root.exists():
            return 0
        if segment_seconds <= 0:
            raise ValueError("segment_seconds must be positive")
        count = 0
        target_samples = int(segment_seconds * self.sample_rate)
        if target_samples < 1:
            raise ValueError("segment_seconds is too small")
        for genre_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
            genre = self._label(genre_dir.name)
            target = self.music_out / genre
            target.mkdir(parents=True, exist_ok=True)
            self._assert_output_path(target)
            for source in sorted(p for p in genre_dir.iterdir() if p.suffix.lower() in AUDIO_EXTENSIONS):
                rights = self._rights(source)
                waveform = self._audio(source)
                try:
                    description = self._read_text_sidecar(source, required=True)
                except DatasetPreparationError as exc:
                    raise DatasetPreparationError(f"music_description_or_lyrics_required:{source.name}") from exc
                digest = self._hash(source)
                bpm = self._bpm(waveform)
                for index, start in enumerate(range(0, waveform.size(1), target_samples)):
                    clip = waveform[:, start : start + target_samples]
                    if clip.size(1) < self.sample_rate:
                        continue
                    valid_samples = clip.size(1)
                    if valid_samples < target_samples:
                        clip = F.pad(clip, (0, target_samples - valid_samples))
                    stem = f"{digest[:16]}_{index:04d}"
                    output = target / f"{stem}.wav"
                    if output.is_symlink():
                        raise DatasetPreparationError("refusing_to_overwrite_symlink")
                    sf.write(str(output), clip.squeeze(0).numpy(), self.sample_rate)
                    self._write_json(
                        output.with_suffix(".json"),
                        {
                            "source_sha256": digest,
                            "source_name": source.name,
                            "genre": genre,
                            "bpm_estimate": bpm,
                            "bpm_known": bpm is not None,
                            "heuristic_tags": self._tags(clip),
                            "description": description,
                            "rights": rights,
                            "sample_rate": self.sample_rate,
                            "segment_index": index,
                            "valid_samples": valid_samples,
                            "padded_to_samples": target_samples,
                        },
                    )
                    count += 1
        return count

    def prepare_video_keyframes(self, frame_stride: int = 24, target_size: tuple[int, int] = (256, 256)) -> int:
        root = self.raw_root / "videos"
        if not root.exists():
            return 0
        if frame_stride < 1 or min(target_size) < 1:
            raise ValueError("invalid video extraction settings")
        count = 0
        for source in sorted(p for p in root.iterdir() if p.suffix.lower() in VIDEO_EXTENSIONS):
            rights = self._rights(source)
            try:
                prompt = self._read_text_sidecar(source, required=True)
            except DatasetPreparationError as exc:
                raise DatasetPreparationError(f"video_scene_description_required:{source.name}") from exc
            digest = self._hash(source)
            try:
                with av.open(str(source), mode="r") as container:
                    stream = next((item for item in container.streams if item.type == "video"), None)
                    if stream is None:
                        raise DatasetPreparationError(f"video_stream_missing:{source.name}")
                    info = {
                        "fps": float(stream.average_rate) if stream.average_rate else None,
                        "width": int(stream.codec_context.width),
                        "height": int(stream.codec_context.height),
                    }
                    for index, decoded in enumerate(container.decode(stream)):
                        if index % frame_stride:
                            continue
                        rgb = decoded.to_ndarray(format="rgb24")
                        frame = torch.from_numpy(rgb.copy()).permute(2, 0, 1).float().div(255).unsqueeze(0)
                        frame = F.interpolate(frame, size=target_size, mode="bilinear", align_corners=False)
                        output = self.image_out / f"{digest[:16]}_f{index:06d}.png"
                        if output.is_symlink():
                            raise DatasetPreparationError("refusing_to_overwrite_symlink")
                        tvio.write_png((frame[0].clamp(0, 1) * 255).round().byte(), str(output))
                        self._write_json(
                            output.with_suffix(".json"),
                            {
                                "source_sha256": digest,
                                "source_name": source.name,
                                "frame_index": index,
                                "prompt": prompt,
                                "rights": rights,
                                "video_info": info,
                            },
                        )
                        count += 1
            except DatasetPreparationError:
                raise
            except Exception as exc:
                raise DatasetPreparationError(f"video_decode_failed:{source.name}") from exc
        return count

    def build_all(self) -> dict[str, int]:
        counts = {
            "voice_clips_created": self.prepare_voice_clips(),
            "music_segments_created": self.prepare_music_tracks(),
            "video_keyframes_created": self.prepare_video_keyframes(),
        }
        self._write_json(
            self.out_root / "dataset_manifest.json",
            {
                "status": "prepared_not_training_approved",
                "sample_rate": self.sample_rate,
                "counts": counts,
                "note": "Transcript alignment and rights sidecars are required; counts are not training authorization or model-quality evidence.",
            },
        )
        return counts


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", default="raw_media")
    parser.add_argument("--out-root", default="data")
    args = parser.parse_args()
    print(json.dumps(DreamCoDatasetPreparer(args.raw_root, args.out_root).build_all(), indent=2))
