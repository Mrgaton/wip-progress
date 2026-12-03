"""Find percussive and sustained accents in the local OGG mix."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage, signal


BEATS_PER_SECOND = 6
HOP_SECONDS = 0.005


@dataclass(frozen=True)
class Accent:
    beat: float
    kind: str
    weight: float


@dataclass
class Analysis:
    duration: float
    times: np.ndarray
    frequencies: np.ndarray
    power: np.ndarray
    accents: list[Accent]


def spectral_power(audio, rate, window):
    frequencies, times, spectrum = signal.stft(
        audio, fs=rate, window="hann", nperseg=window,
        noverlap=window - round(rate * HOP_SECONDS), axis=0,
    )
    return frequencies, times, np.mean(abs(spectrum) ** 2, axis=1)


def spectral_flux(power, lag, floor):
    spectrum = np.log1p(power / floor)
    previous = np.concatenate((np.repeat(spectrum[:, :1], lag, axis=1), spectrum[:, :-lag]), axis=1)
    return np.maximum(spectrum - previous, 0)


def band_mean(frequencies, values, start, end):
    return values[(frequencies >= start) & (frequencies < end)].mean(axis=0)


def relative(values, quantile):
    return np.maximum(values, 0) / max(float(np.quantile(values, quantile)), 1e-8)


def analyze(audio_path: Path):
    audio, rate = sf.read(audio_path, dtype="float32", always_2d=True)
    duration = len(audio) / rate
    audio = signal.resample_poly(audio, 1, 2, axis=0)
    rate //= 2
    frequencies, times, wide = spectral_power(audio, rate, 1024)
    low_frequencies, _, narrow = spectral_power(audio, rate, 4096)
    wide_flux = spectral_flux(wide, 2, 8e-7)
    low_flux = spectral_flux(narrow, 4, 3e-7)

    sub_onset = relative(band_mean(low_frequencies, low_flux, 28, 95), .95)
    body_onset = relative(band_mean(frequencies, wide_flux, 45, 193), .95)
    mid_onset = relative(band_mean(frequencies, wide_flux, 250, 2800), .96)
    high_onset = relative(band_mean(frequencies, wide_flux, 2900, 10500), .965)
    air_onset = relative(band_mean(frequencies, wide_flux, 5500, 10500), .97)

    bass_energy = band_mean(low_frequencies, narrow, 30, 190)
    bass_db = 10 * np.log10(np.maximum(bass_energy, 1e-10))
    bass_envelope = ndimage.gaussian_filter1d(bass_db, 7)
    floor = ndimage.percentile_filter(bass_envelope, 22, size=105)
    bass_rise = relative(bass_envelope - floor, .94)
    hold = ndimage.minimum_filter1d(bass_db, size=25)
    sustained = np.clip((hold + 53) / 22, 0, 1)

    kick = ndimage.gaussian_filter1d((.60 * body_onset + .29 * sub_onset + .11 * mid_onset), 1.15)
    bass = ndimage.gaussian_filter1d(bass_rise * sustained, 2)
    high = ndimage.gaussian_filter1d(.58 * high_onset + .42 * air_onset, .85)
    hit = ndimage.gaussian_filter1d(
        .56 * np.minimum(mid_onset, high_onset) + .27 * body_onset + .17 * high_onset, 1.05
    )

    accents = []
    for kind, values, height, prominence, refractory in (
        ("kick", kick, .48, .25, .085),
        ("bass", bass, .43, .23, .220),
        ("spark", high, .68, .39, .100),
        ("hit", hit, .90, .43, .155),
    ):
        peaks, _ = signal.find_peaks(
            values, height=height, prominence=prominence,
            distance=round(refractory / HOP_SECONDS),
        )
        for index in peaks:
            if kind == "kick" and (body_onset[index] < .24 or bass_db[index] < -47):
                continue
            # The long window locates the crest of a bass phrase. Use shorter-window
            # evidence to move sharp attacks toward the leading edge, independently.
            frame = index
            if kind != "bass":
                while frame > max(0, index - 5) and values[frame - 1] > .53 * values[index]:
                    frame -= 1
            accents.append(Accent(round(float(times[frame]) * BEATS_PER_SECOND, 3), kind, round(float(values[index]), 3)))
    return Analysis(duration, times, frequencies, wide, sorted(accents, key=lambda a: a.beat))


def plot_spectrum(analysis: Analysis, used: list[Accent], output: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    colors = {"kick": "#ff9b70", "bass": "#62e4ae", "spark": "#bcacff", "hit": "#f7e6a1"}
    figure, plots = plt.subplots(
        3, 1, figsize=(13, 8.5), layout="constrained",
        gridspec_kw={"height_ratios": [1.35, 1, 1]},
    )
    figure.suptitle("Strongest Rat Ever Existed  /  audio y acentos de los muros", x=.01, ha="left")
    for plot, (start, end, title) in zip(plots, (
        (0, analysis.duration, "Pista completa"),
        (14.2, 17.1, "Primera subida y reja segmentada"),
        (107.5, 113.1, "Preparación y golpe de grave del segundo drop"),
    )):
        stride = max(1, round((end - start) / 1250 / HOP_SECONDS))
        use_time = np.flatnonzero((analysis.times >= start) & (analysis.times <= end))[::stride]
        use_freq = (analysis.frequencies >= 24) & (analysis.frequencies <= 10000)
        db = 10 * np.log10(np.maximum(analysis.power[use_freq][:, use_time], 1e-10))
        plot.pcolormesh(
            analysis.times[use_time], analysis.frequencies[use_freq], db,
            shading="auto", cmap="magma", vmin=-68, vmax=-14, rasterized=True,
        )
        plot.set(yscale="log", ylim=(40, 10000), xlim=(start, end), ylabel="Hz")
        plot.set_yticks([50, 200, 1000, 5000], ["50", "200", "1.000", "5.000"])
        plot.set_title(title, loc="left", fontsize=10)
        plot.set_xlabel("Tiempo del OGG (s)")
        for index, (kind, color) in enumerate(colors.items()):
            marks = [a.beat / BEATS_PER_SECOND for a in used if a.kind == kind and start <= a.beat / BEATS_PER_SECOND <= end]
            if marks:
                plot.plot(
                    marks, [1.017 + index * .026] * len(marks), linestyle="none", marker="|",
                    markersize=4, color=color, transform=plot.get_xaxis_transform(), clip_on=False,
                )
        if start == 0:
            plot.axvspan(767 / 6, 795 / 6, facecolor="white", alpha=.13, hatch="//", linewidth=0)
            plot.text(781 / 6, 1000, "WIP", color="white", ha="center", size=8)
    descriptions = {
        "kick": "Golpe grave", "bass": "Grave sostenido", "spark": "Ataque agudo", "hit": "Acento conjunto",
    }
    plots[0].legend(
        handles=[Line2D([0], [0], color=color, linewidth=4, label=descriptions[kind]) for kind, color in colors.items()],
        loc="lower left", ncols=4, fontsize=8, facecolor="#201727", labelcolor="white", framealpha=.85,
    )
    figure.savefig(output, dpi=155)
    plt.close(figure)
