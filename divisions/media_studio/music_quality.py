"""Non-destructive measurements on approved PCM inputs."""

import io
import math


def measure(data, cap, target):
    import numpy as np
    from scipy.io import wavfile

    rate, x = wavfile.read(io.BytesIO(data))
    if x.dtype.kind != "i" or x.size == 0:
        raise ValueError("signed PCM required")
    if x.ndim == 1:
        x = x[:, None]
    signal = x.astype(np.float32) / float(1 << (8 * x.dtype.itemsize - 1))
    if cap == 84:
        import pyloudnorm

        if len(signal) < math.ceil(0.4 * rate):
            raise ValueError("need at least 400 ms of audio")
        measured = pyloudnorm.Meter(rate).integrated_loudness(signal)
        if not math.isfinite(measured):
            return {
                "integrated_lufs": None,
                "reason": "below loudness gate",
                "target_lufs": target,
            }
        return {
            "integrated_lufs": float(measured),
            "target_lufs": target,
            "difference_lu": float(measured - target),
        }
    if cap == 85:
        from scipy.signal import resample_poly

        peak = 0.0
        for start in range(0, len(signal), 65536):
            lo = max(0, start - 32)
            hi = min(start + 65536, len(signal))
            block = resample_poly(signal[lo : hi + 32], 4, 1, axis=0)
            peak = max(
                peak, float(np.max(np.abs(block[(start - lo) * 4 : (hi - lo) * 4])))
            )
        return {
            "estimated_peak_dbtp": 20 * math.log10(peak) if peak else None,
            "oversampling": 4,
            "above_full_scale": bool(peak > 1),
        }
    if signal.shape[1] != 2:
        raise ValueError("stereo required")
    left, right = signal.T
    if cap == 86:
        if np.ptp(left) == 0 or np.ptp(right) == 0:
            return {"correlation": None, "reason": "constant channel"}
        return {"correlation": float(np.corrcoef(left, right)[0, 1])}
    if cap != 87:
        raise ValueError("unsupported measurement")
    stereo = float(np.mean(signal**2, dtype=np.float64))
    mono = float(np.mean(((left + right) / 2) ** 2, dtype=np.float64))
    return {
        "mono_power_ratio": mono / stereo if stereo else None,
        "fold_down_db": 10 * math.log10(mono / stereo) if mono else None,
        "total_cancellation": bool(stereo and not mono),
    }
