"""Build a playable Noodle + Chroma WIP copy from Expert+ Standard."""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil
import tempfile

from rat_wall_audio import Accent, analyze, plot_spectrum


MAP_FILE = "ExpertPlusStandard.dat"
SONG_FILE = "Strongest Rat Ever Existed.ogg"
WIP_START, WIP_END = 767, 795
# At 360 BPM, NJS 16 preserves the four-beat base half jump in standard jump mode.
# Adding -2 puts the beginning of the jump two map beats before the object beat.
HALF_JUMP = 2
VISIBILITY_TRACK = "rat.wall-visibility"
MINT = (0.18, 0.87, 0.50)
TEAL = (0.08, 0.56, 0.53)
CORAL = (0.96, 0.25, 0.20)
COPPER = (0.72, 0.28, 0.14)
LILAC = (0.68, 0.47, 0.91)
GOLD = (0.89, 0.62, 0.26)
ICE = (0.68, 0.91, 1.0)
GRAPHITE = (0.20, 0.29, 0.31)


@dataclass(frozen=True)
class Scene:
    start: float
    end: float
    name: str
    form: str
    color: tuple
    edge: tuple
    drive: float


SCENES = (
    Scene(3, 75, "Entrada en la ciudad", "city", MINT, TEAL, .67),
    Scene(75, 139, "La trampa", "gate", CORAL, COPPER, .93),
    Scene(139, 219, "Escape", "tail", MINT, LILAC, 1),
    Scene(219, 267, "Revancha", "gate", CORAL, COPPER, .83),
    Scene(267, 299, "Glacine contesta", "tail", MINT, TEAL, .84),
    Scene(299, 331, "Masonería", "bricks", CORAL, GOLD, .77),
    Scene(331, 395, "El escondite", "tail", TEAL, MINT, .64),
    Scene(395, 459, "El cuento", "story", GOLD, TEAL, .33),
    Scene(459, 515, "Arcos de la ciudad", "arch", TEAL, LILAC, .71),
    Scene(515, 587, "Arcos y melodía", "arch", MINT, LILAC, .82),
    Scene(587, 651, "Tekkk se rearma", "gate", CORAL, LILAC, .85),
    Scene(651, 667, "Antes del golpe", "gate", COPPER, CORAL, .53),
    Scene(667, 747, "La persecución se invierte", "arch", MINT, TEAL, 1),
    Scene(747, 767, "El arma de Glacine", "tail", MINT, ICE, 1),
    Scene(795, 819, "Regreso de Tekkk", "gate", CORAL, COPPER, .79),
    Scene(819, 859, "Clímax", "arch", LILAC, MINT, .88),
    Scene(859, 867.625, "Último golpe", "story", TEAL, LILAC, .37),
)


def rounded(values):
    return [round(value, 3) for value in values]


def find_scene(beat):
    return next((scene for scene in SCENES if scene.start <= beat < scene.end), None)


def close_to_note(beat, notes, tolerance):
    index = bisect_left(notes, beat)
    return any(abs(beat - value) <= tolerance for value in notes[max(index - 1, 0):index + 1])


class Decoration:
    def __init__(self):
        self.obstacles = []
        self.events = []

    def animate(self, beat, track, duration, **properties):
        self.events.append({
            "b": round(beat, 3), "t": "AnimateTrack",
            "d": {"track": track, "duration": round(duration, 3), **properties},
        })

    def wall(self, beat, duration, x, y, width, height, depth, z, color, *,
             angle=0, opacity=.84, glide=4, travel=(0, 0), track=None, tone="hold"):
        # All geometry is in lane units. x measures the front pivot from the
        # middle of the four gameplay lanes, y is the floor-layer coordinate.
        limit = WIP_START if beat < WIP_START else 868.25
        duration = min(duration, limit - beat)
        if WIP_START <= beat < WIP_END or duration < .06:
            return
        life = 2 * HALF_JUMP + duration
        impact = HALF_JUMP / life
        if tone == "pulse":
            # Full opacity near the beat, a short hold, then a soft tail.
            dissolve = [
                [0, 0], [0, max(0, impact - .26 / life)],
                [opacity, impact], [opacity * .67, impact + duration * .23 / life],
                [0, min(1, impact + duration * .92 / life)], [0, 1],
            ]
        else:
            dissolve = [
                [0, 0], [opacity * .42, impact * .56], [opacity, impact],
                [opacity * .82, impact + duration * .64 / life],
                [0, min(1, impact + (duration + .7) / life)], [0, 1],
            ]

        cx, cy = travel
        custom = {
            "coordinates": rounded([x - .5, y]),
            "size": rounded([width, height, depth]),
            "color": rounded([*color, 1]),
            "uninteractable": True,
            "noteJumpMovementSpeed": 16,
            "noteJumpStartBeatOffset": -2,
            "track": [VISIBILITY_TRACK, track] if track else VISIBILITY_TRACK,
            "animation": {
                "definitePosition": [
                    [0, 0, round(z + glide, 3), 0],
                    [round(cx * .2, 3), round(cy * .2, 3), round(z, 3), round(impact, 5), "easeOutQuad"],
                    [round(cx, 3), round(cy, 3), round(max(z - glide, 7), 3), 1, "easeInQuad"],
                ],
                "dissolve": [[round(level, 4), round(t, 6)] for level, t in dissolve],
            },
        }
        if angle:
            custom["localRotation"] = [0, 0, round(angle, 3)]
        self.obstacles.append({
            "b": round(beat, 3), "x": -8 if x < 0 else 8, "y": max(0, min(7, int(y))),
            "d": round(duration, 3), "w": 1, "h": 1, "customData": custom,
        })

    def line(self, beat, duration, start, end, z, color, *, width=.22, depth=.32, **kwargs):
        x, y = start
        dx, dy = end[0] - x, end[1] - y
        self.wall(
            beat, duration, x, y, width, math.hypot(dx, dy), depth, z, color,
            angle=math.degrees(math.atan2(-dx, dy)), **kwargs,
        )

    def outline(self, beat, duration, side, points, z, color, *, delay=0, **kwargs):
        for index, (start, end) in enumerate(zip(points, points[1:])):
            a = (side * start[0], start[1])
            b = (side * end[0], end[1])
            self.line(beat + index * delay, duration - index * delay, a, b, z, color, **kwargs)


def staging(decoration):
    for scene in SCENES:
        stride = 18 if scene.form == "story" else 12
        for step, beat in enumerate(range(math.ceil(scene.start), math.ceil(scene.end), stride)):
            span = min(stride + 1.75, scene.end - beat)
            if span < 1:
                continue
            for side in (-1, 1):
                shift = .40 if (step + side) % 3 == 0 else 0
                z = 17 + (step % 3) * 2.8 + (0 if side < 0 else 2.1)
                opacity = .43 + scene.drive * .33
                if scene.form == "city":
                    shape = [(3.2, .14), (3.2, 2.4 + shift), (4.4, 2.4 + shift), (4.4, 3.75), (5.7, 3.75)]
                    decoration.outline(beat, span, side, shape, z, scene.color, delay=.19, opacity=opacity)
                    for column in range(3):
                        x = side * (4.9 + column * .95)
                        decoration.wall(beat + .62 * column, span - .62 * column, x, .32,
                                        .29, 1.5 + .55 * ((column + step) % 3), .45, z + 6,
                                        GRAPHITE, opacity=.69)
                elif scene.form == "gate":
                    for tooth in range(4):
                        x = side * (3.03 + tooth * .55 + shift)
                        decoration.wall(
                            beat + .23 * tooth, span - .23 * tooth, x, .17 + tooth * .13,
                            .24, 2.75 + .38 * tooth, .55, z + tooth * .74,
                            scene.color if tooth % 2 == 0 else scene.edge,
                            angle=-side * (2 + tooth * 3), opacity=opacity, travel=(side * .42, .16),
                        )
                    decoration.line(beat, span, (side * 3.15, .12), (side * 5.85, .12),
                                    z + 1, scene.edge, opacity=opacity * .68)
                elif scene.form == "tail":
                    shape = [(3.3, .45), (4.7, 1.0 + shift), (5.7, 2.3),
                             (4.95, 3.45), (3.9, 3.92 + shift)]
                    decoration.outline(
                        beat, span, side, shape, z, scene.color if step % 2 == 0 else scene.edge,
                        delay=.38, opacity=opacity, travel=(side * 1.1, .2),
                    )
                elif scene.form == "bricks":
                    for row in range(3):
                        for column in range(2):
                            x = side * (3.35 + column * 1.48 + row % 2 * .38)
                            decoration.wall(beat + row * .62 + column * .22, span - row * .62 - column * .22,
                                            x, .37 + row * .83, 1.16, .43, .58, z + column * .5,
                                            scene.color if column == 0 else scene.edge, opacity=opacity)
                elif scene.form == "story":
                    decoration.line(beat, span, (side * 3.7, .32), (side * 5.5, .61),
                                    z + 6, scene.color, opacity=opacity * .75)
                elif scene.form == "arch":
                    arch = [(4.6, .32), (4.6, 2.7), (3.75, 4.2 + shift), (2.65, 4.9 + shift)]
                    decoration.outline(
                        beat, span, side, arch, z, scene.color,
                        delay=.35, opacity=opacity, travel=(side * .75, .36),
                    )
                    decoration.outline(
                        beat + 1.1, span - 1.1, side,
                        [(5.42, 1.26), (5.42, 3.14), (4.48, 4.83)], z + 4, scene.edge,
                        delay=.23, opacity=opacity * .66,
                    )


def choose_accents(raw, notes):
    groups = defaultdict(list)
    for accent in raw:
        scene = find_scene(accent.beat)
        if scene is None or not close_to_note(accent.beat, notes, 5):
            continue
        if accent.kind == "spark" and accent.beat > 863.25:
            continue
        window = {"kick": 2, "bass": 6, "spark": 3, "hit": 10}[accent.kind]
        if scene.drive < .5:
            window *= 2
        groups[(scene.start, accent.kind, int(accent.beat // window))].append(accent)
    candidates = sorted((max(chunk, key=lambda a: a.weight) for chunk in groups.values()), key=lambda a: -a.weight)
    selected = defaultdict(list)
    for accent in candidates:
        gap = {"kick": .89, "bass": 2.7, "spark": 1.7, "hit": 5.5}[accent.kind]
        if not any(abs(accent.beat - other.beat) < gap for other in selected[accent.kind]):
            selected[accent.kind].append(accent)
    return sorted((accent for group in selected.values() for accent in group), key=lambda a: a.beat)


def audio_decoration(decoration, accents):
    for i, accent in enumerate(accents):
        scene = find_scene(accent.beat)
        beat = accent.beat
        strength = min(1.0, accent.weight / 1.55)
        amount = scene.drive * (.58 + .42 * strength)
        side = -1 if i % 2 == 0 else 1
        if accent.kind == "kick":
            for rail in (-1, 1) if amount >= .70 else (side,):
                x = rail * (2.77 + .24 * (i % 3))
                decoration.line(beat, .82, (x, .20), (x + rail * (.66 + amount), .25 + amount * .45),
                                11.6 + i % 4, scene.color, opacity=.34 + .55 * amount,
                                width=.24, depth=1.3, tone="pulse", travel=(rail * .85, 0))
        elif accent.kind == "bass":
            for bank in (-1, 1):
                x = bank * (3.84 + .15 * (i % 3))
                decoration.line(
                    beat, 2.7 + 1.3 * amount, (x, .34), (x + bank * (1.7 + amount), .8 + amount * .5),
                    14.5, scene.edge, width=.33, depth=1.5, opacity=.43 + .35 * amount,
                    glide=5, travel=(bank * 1.45, .08),
                )
        elif accent.kind == "spark":
            x = side * (3.85 + .67 * (i % 4))
            y = 2.7 + .42 * (i % 4)
            decoration.line(beat, .65, (x, y), (x + side * (.26 + .24 * strength), y + .35 + .35 * amount),
                            12.5 + i % 5, scene.edge, width=.2, opacity=.40 + .45 * amount,
                            glide=3.5, travel=(side * .16, .66), tone="pulse")
        else:
            for bank in (-1, 1):
                x = bank * (4.6 + .25 * (i % 4))
                decoration.line(beat, 1.32, (x, 1.6), (x + bank * .53, 2.2 + 1.65 * amount),
                                13.1, scene.color, width=.26, opacity=.39 + .49 * amount,
                                tone="pulse", travel=(bank * .6, .65))


def portal(decoration, beat, color, accent, *, width=1, count=2, life=6):
    track = f"rat.portal-{beat:g}"
    for echo in range(count):
        for side in (-1, 1):
            x = 3.15 * width + echo * .94
            shape = [(x, .16), (x, 2.2 + echo * .38),
                     (x + .78, 4.1 + echo * .34), (x + 2.4, 4.72 + echo * .40)]
            decoration.outline(
                beat + .47 * echo, life - .47 * echo, side, shape, 13 + echo * 4,
                color if echo % 2 == 0 else accent, width=.29 if echo == 0 else .19,
                opacity=.94 - echo * .17, delay=.10, glide=5,
                travel=(side * (1.05 + echo * .51), .25), track=track,
            )
    decoration.animate(beat, track, .9, offsetPosition=[[0, 0, 0, 0], [0, .34, -1.05, .26], [0, 0, 0, 1, "easeOutCubic"]])


def vocal_tag(decoration, beat):
    for i, delay in enumerate((0, .36, .86)):
        y = 1.18 + i * .72
        x = -4.7 - i * .25
        decoration.line(beat + delay, 1.15, (x, y), (x - 1.37, y + .38), 13.7 + i,
                        LILAC if i < 2 else ICE, opacity=.92, width=.24, tone="pulse")


def reveal_rat(decoration):
    track = "rat.rat-reveal"
    # A distant emblem in the upper-left, kept intact across the spoken punchline.
    for points, color, width in (
        ([(7.2, 5.3), (7.02, 5.94), (6.50, 6.23), (5.65, 6.24), (5.12, 6.03), (4.55, 5.65)], MINT, .23),
        ([(7.03, 5.99), (7.64, 6.01), (7.98, 6.5), (7.84, 6.91), (7.30, 7.08),
          (6.88, 6.81), (6.76, 6.27)], TEAL, .21),
        ([(5.30, 6.18), (5.17, 6.76), (4.67, 7.04), (4.16, 6.88), (3.97, 6.43),
          (4.15, 5.94), (4.66, 5.78)], TEAL, .21),
        ([(7.2, 5.3), (6.64, 4.73), (6.02, 4.52), (5.32, 4.82), (4.55, 5.65)], MINT, .24),
        ([(6.63, 5.63), (6.3, 5.55)], GOLD, .25),
        ([(5.53, 5.58), (5.19, 5.67)], GOLD, .25),
        ([(6.23, 5.16), (5.95, 4.94), (5.68, 5.17)], ICE, .19),
        ([(5.86, 4.89), (5.86, 4.53)], ICE, .16),
        ([(6.08, 4.87), (6.08, 4.51)], ICE, .16),
        ([(7.04, 5.12), (8.19, 5.36)], TEAL, .17),
        ([(7.04, 4.93), (8.18, 4.75)], TEAL, .17),
        ([(5.04, 5.08), (3.78, 5.32)], TEAL, .17),
        ([(5.03, 4.89), (3.83, 4.66)], TEAL, .17),
        ([(7.14, 4.78), (8.15, 3.93), (9.17, 4.19), (9.67, 5.22)], LILAC, .21),
    ):
        decoration.outline(440.2, 12, -1, points, 18.5, color, width=width,
                           opacity=.91, depth=.29, glide=1.4, track=track)
    decoration.animate(438, track, 0, dissolve=[[0, 0]])
    decoration.animate(440.7, track, 2.0, dissolve=[[0, 0], [1, .27, "easeOutCubic"], [1, 1]])
    decoration.animate(448.4, track, 3.5, dissolve=[[1, 0], [0, 1, "easeInQuad"]])


def choreography(decoration):
    # Impact cues are on the hand-reviewed map grid. The corresponding vocals
    # are approximate when the transcription was only available to the second.
    for beat, color, edge in (
        (8, MINT, GRAPHITE), (75, CORAL, COPPER), (139, MINT, TEAL),
        (219, CORAL, COPPER), (267, MINT, LILAC), (299, CORAL, GOLD),
        (331, TEAL, MINT), (459, TEAL, LILAC), (587, CORAL, COPPER),
        (795, CORAL, COPPER), (811, MINT, LILAC),
    ):
        portal(decoration, beat, color, edge)

    for beat in (171.45, 232.50, 297.50, 756.99):
        vocal_tag(decoration, beat)

    for i, beat in enumerate((90, 91, 92.125, *(93 + .25 * i for i in range(9)))):
        x = -3.4 - i * .17
        y = .68 + (i % 4) * .6
        decoration.line(beat, .54, (x, y), (x - .28, y + .48), 10.4 + i * .24,
                        CORAL if i % 3 else GOLD, width=.33, opacity=.82, tone="pulse")

    for beat, color, rising in (
        (107, CORAL, True), (203, LILAC, True), (291, MINT, False),
        (315, GOLD, True), (363, TEAL, True), (515, LILAC, True),
        (611, CORAL, False), (655, COPPER, True), (731, MINT, True),
        (843, MINT, True),
    ):
        for i in range(7):
            side = -1 if i % 2 == 0 else 1
            x = side * (3.55 + i * .45)
            y = .40 + (i if rising else 6 - i) * .51
            decoration.line(beat + i * .21, 1.36, (x, y), (x + side * .69, y + .66),
                            11.5 + i * .96, color, width=.25, opacity=.88 - i * .04,
                            tone="pulse", travel=(side * .85, .45 if rising else -.27))

    # Clock, heraldic frame, ears and tail are revealed in the spoken bridge.
    for i in range(15):
        side = (-1, 1)[i % 2]
        x = side * 4.2
        decoration.line(399.5 + i * 2.68, 1.25, (x, .5), (x + .65 * side, 1.22), 16,
                        GOLD, width=.23, opacity=.73, tone="pulse")
    crest = [(7.1, 4.15), (7.5, 6.03), (6.12, 6.73), (4.7, 6.04), (5.05, 4.14), (6.10, 3.53), (7.1, 4.15)]
    decoration.outline(417, 21, -1, crest, 18.5, GOLD, width=.19, depth=.3, delay=.35, opacity=.74, glide=1.5)
    reveal_rat(decoration)

    portal(decoration, 667, MINT, TEAL, width=1.02, count=3, life=9.6)
    portal(decoration, 747, MINT, ICE, width=1.05, count=3, life=9)
    for i in range(8):
        side = (-1, 1)[i % 2]
        offset = i // 2
        x = side * (4.7 + .9 * offset)
        decoration.line(
            747 + .27 * offset, 2.9, (x, .55 + offset * .46), (x + side * .78, 2.9 + offset * .67),
            10.7 + 2.1 * offset, MINT if i % 4 < 2 else ICE, width=.24, depth=.35,
            opacity=.92, tone="pulse", travel=(side * (1.35 + offset * .31), .55),
        )

    for i, beat in enumerate((859, 863.25, 865.35, 866.85)):
        for side in (-1, 1):
            x = side * (4 + i * .64)
            decoration.line(beat, 1.8, (x, .61), (x + side * .86, 2.9 - .48 * i), 14.5 + i * 2,
                            MINT if i == 0 else TEAL, width=.29, opacity=.87 - .19 * i, tone="pulse")

    decoration.animate(0, VISIBILITY_TRACK, 0, dissolve=[[1, 0]])
    decoration.animate(766.15, VISIBILITY_TRACK, .85, dissolve=[[1, 0], [0, 1]])
    decoration.animate(795, VISIBILITY_TRACK, .4, dissolve=[[0, 0], [1, 1]])


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def validate(original, updated, decoration):
    assert {k: v for k, v in original.items() if k != "customData"} == {
        k: v for k, v in updated.items() if k != "customData"
    }
    data = updated["customData"]
    walls = decoration.obstacles
    assert walls and all(w["customData"]["uninteractable"] is True for w in walls)
    assert all(w["b"] >= WIP_END or w["b"] + w["d"] <= WIP_START + 1e-8 for w in walls)
    tracks = {track for wall in walls for track in
              ([wall["customData"]["track"]] if isinstance(wall["customData"]["track"], str) else wall["customData"]["track"])}
    assert all(event["d"]["track"] in tracks for event in decoration.events)
    for wall in walls:
        custom = wall["customData"]
        width, height, depth = custom["size"]
        assert min(width, height, depth, wall["d"]) > 0
        assert min(p[2] for p in custom["animation"]["definitePosition"]) >= 7
        assert all(0 <= v <= 1 for v in custom["color"])
        for kind, points in custom["animation"].items():
            index = 1 if kind == "dissolve" else 3
            times = [point[index] for point in points]
            assert times == sorted(times) and 0 <= times[0] < times[-1] <= 1
    assert data["fakeObstacles"] == sorted(data["fakeObstacles"], key=lambda wall: wall["b"])


def build(source, destination):
    if source.resolve() == destination.resolve() or destination.exists():
        raise FileExistsError(f"Destination must be a new directory: {destination}")
    info = read_json(source / "Info.dat")
    selected_set, diff = next(
        (s, d) for s in info["_difficultyBeatmapSets"] for d in s["_difficultyBeatmaps"]
        if s["_beatmapCharacteristicName"] == "Standard" and d["_beatmapFilename"] == MAP_FILE
    )
    original = read_json(source / MAP_FILE)
    if info["_beatsPerMinute"] != 360 or original["bpmEvents"] or info["_songTimeOffset"] != 0:
        raise ValueError("This choreography expects the original 360 BPM grid with no tempo changes.")
    if info["_songFilename"] != SONG_FILE or not original["version"].startswith("3."):
        raise ValueError("Expected the WIP audio and a v3 beatmap.")
    notes = sorted(set(note["b"] for note in original["colorNotes"]))
    if any(WIP_START < beat < WIP_END for beat in notes):
        raise ValueError("The reserved WIP interval now contains notes. Review the choreography before rebuilding.")
    analysis = analyze(source / SONG_FILE)
    accents = choose_accents(analysis.accents, notes)
    decoration = Decoration()
    staging(decoration)
    audio_decoration(decoration, accents)
    choreography(decoration)

    updated = deepcopy(original)
    data = updated.setdefault("customData", {})
    data["fakeObstacles"] = sorted(data.get("fakeObstacles", []) + decoration.obstacles, key=lambda w: w["b"])
    data["customEvents"] = sorted(data.get("customEvents", []) + decoration.events, key=lambda e: e["b"])
    validate(original, updated, decoration)

    info["_songSubName"] = "La ciudad de Glacine · Muros WIP"
    selected_set["_difficultyBeatmaps"] = [diff]
    info["_difficultyBeatmapSets"] = [selected_set]
    diff_data = diff.setdefault("_customData", {})
    diff_data["_difficultyLabel"] = "Tekkk + Glacine · Muros WIP"
    diff_data["_requirements"] = list(dict.fromkeys(diff_data.get("_requirements", []) + ["Noodle Extensions", "Chroma"]))
    suggestions = [mod for mod in diff_data.get("_suggestions", []) if mod not in diff_data["_requirements"]]
    diff_data.pop("_suggestions", None)
    if suggestions:
        diff_data["_suggestions"] = suggestions

    copy_names = {"BPMInfo.dat", SONG_FILE, info["_coverImageFilename"]}
    copy_names.update(contributor["_iconPath"] for contributor in info.get("_customData", {}).get("_contributors", [])
                      if contributor.get("_iconPath"))
    require_sources = (Path(__file__), Path(__file__).with_name("rat_wall_audio.py"))
    with tempfile.TemporaryDirectory(prefix="rat-wall-build-", dir=destination.parent) as temp:
        staged = Path(temp) / "level"
        staged.mkdir()
        for name in sorted(copy_names):
            shutil.copyfile(source / name, staged / name)
        write_json(staged / "Info.dat", info)
        write_json(staged / MAP_FILE, updated)
        tools = staged / "wall-design"
        tools.mkdir()
        for filename in require_sources:
            shutil.copyfile(filename, tools / filename.name)
        counts = Counter(a.kind for a in accents)
        write_json(tools / "audio-cues.json", {
            "beatsPerMinute": 360,
            "source": SONG_FILE,
            "method": "Multi-resolution spectral flux and sub energy from stereo mix. Classes are heuristics, not isolated stems.",
            "detected": dict(Counter(a.kind for a in analysis.accents)),
            "used": dict(counts),
            "cues": [{"beats": a.beat, "seconds": round(a.beat / 6, 4), "class": a.kind, "strength": a.weight} for a in accents],
        })
        plot_spectrum(analysis, accents, tools / "espectrograma.png")
        staged.rename(destination)
    print(f"{len(decoration.obstacles)} decorative walls, {len(decoration.events)} animation events")
    print(f"{len(accents)} selected audio cues: {dict(counts)}")
    print(destination.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory with the original Expert+ Standard level")
    parser.add_argument("destination", type=Path, help="new directory under CustomWIPLevels")
    options = parser.parse_args()
    build(options.source, options.destination)


if __name__ == "__main__":
    main()
