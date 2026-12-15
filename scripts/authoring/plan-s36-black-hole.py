"""Short 36 "The Closest Black Hole Is Right There": story + storyboard for the paid narration (script v3.1).

Copies the narration-only layout of storyboards/trailer-v2.json (one scene per line, hold groups);
the picture is built later with scripts/longform. Times are estimates at 13.8 characters/s (R1 on Eleven v4)."""
import copy, json, re

LINES = [
    "The closest known black hole is right there.",
    "It's been there your whole life.",
    "Face south after dark.",
    "You'll see nothing.",
    "We only know because a dead star keeps circling empty space.",
    "That empty space weighs ten Suns, in a ball you could drive across in under an hour.",
    "Six hundred and fifty light-years: harmless, and the closest ever found.",
    "But a new study says another may be even closer.",
    "And tonight, most of us would have to look through the ground.",
]
INTENTS = ["hook", "setup", "setup", "payoff", "explanation", "payoff", "payoff", "setup", "closing"]
FPS, CPS, PAUSE = 30, 13.8, 0.25
SID = "s36-closest-black-hole"

def phrases(line):
    parts = [p.strip() for p in re.split(r"(?<=[,:.])\s+", line) if p.strip()]
    return parts

tpl = json.load(open("storyboards/trailer-v2.json"))
frames = [round((len(l) / CPS + PAUSE) * FPS) for l in LINES]
frames[-1] += 2 * FPS  # room for the loop tail
total = sum(frames)

beats, t = [], 0.0
for i, (line, fr) in enumerate(zip(LINES, frames)):
    ph = phrases(line)
    beats.append({"id": f"b{i+1}", "sceneId": f"s36-b{i+1}", "intent": INTENTS[i], "narration": line,
                  "phrases": ph, "phraseSpeakers": ["narrator"] * len(ph), "startSeconds": round(t, 4)})
    t += fr / FPS

story = {"schemaVersion": "1.0", "id": SID, "title": "The Closest Black Hole Is Right There",
         "topic": "Short 36 (Sun 20 Dec 2026): Gaia BH21, the closest known black hole (ESA Gaia DR4, 2 Dec 2026), and where it is in the sky; "
                  "Gaia BH27 may be closer (El-Badry, arXiv 2612.05617). Facts: claude/short-closest-black-hole-script-v1.md.",
         "language": "en-US", "targetAudience": "Curious adults 25-44, global",
         "durationSeconds": total / FPS, "storyboard": f"storyboards/{SID}.json", "beats": beats}

sb = copy.deepcopy(tpl)
sb["projectId"], sb["title"] = SID, story["title"]
sb["format"] = {"width": 1080, "height": 1920, "fps": FPS}
hold = tpl["groups"][1]
sb["groups"] = [tpl["groups"][0]]
scene_tpl = tpl["scenes"][0]
sb["scenes"] = []
for i, fr in enumerate(frames):
    g = copy.deepcopy(hold); g["id"] = f"g-b{i+1}"; g["layers"][0]["id"] = f"hold-b{i+1}"
    sb["groups"].append(g)
    sc = copy.deepcopy(scene_tpl)
    sc.update({"id": f"s36-b{i+1}", "durationFrames": fr, "animationDurationFrames": fr, "seed": 3600 + i,
               "caption": {"text": f"s36-b{i+1}", "preset": "body"},
               "narrationCue": {"beatId": f"b{i+1}", "phraseIndex": 0, "edge": "start"}})
    sc["config"]["primary"]["asset"] = f"g-b{i+1}"
    sb["scenes"].append(sc)
sb["audio"]["musicCues"] = [{"source": "assets/music/6-space-singularity.mp3", "scene": "s36-b1", "offsetSeconds": 0}]

json.dump(story, open(f"stories/{SID}.json", "w"), indent=1, ensure_ascii=False)
json.dump(sb, open(f"storyboards/{SID}.json", "w"), indent=1, ensure_ascii=False)
chars = len(" ".join(LINES))
print(f"{SID}: {len(LINES)} beats, {chars} characters, {total} frames = {total/FPS:.1f} s")
