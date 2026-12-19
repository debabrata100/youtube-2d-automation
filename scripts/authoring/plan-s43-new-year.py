"""Short 43 "Which Country Gets 2027 First?": story + storyboard for the paid narration (script v1).

Same narration-only layout as plan-s36-black-hole.py (one scene per line, hold groups);
the picture is built with scripts/earth (the Earth-lighting engine). Times are estimates
at 13.8 characters/s (R1 on Eleven v4). Facts: claude/short-43-new-year-plan.md."""
import copy, json, re

LINES = [
    "Twenty twenty-seven won't arrive everywhere at once. Midnight takes twenty-six hours to cross the Earth.",
    "Guess who gets it first. Japan? New Zealand?",
    "Neither. A tiny Pacific island called Christmas Island beats New Zealand by an hour.",
    "But look at these two neighbours.",
    "Samoa celebrates just one hour after it. American Samoa, seventy kilometres away, waits a whole day longer.",
    "In twenty eleven, Samoa jumped the date line. Friday, December thirtieth, never happened there.",
    "And the last place to see twenty twenty-seven? Two islands where nobody lives.",
]
INTENTS = ["hook", "setup", "payoff", "setup", "payoff", "explanation", "closing"]
FPS, CPS, PAUSE = 30, 13.8, 0.3
SID = "s43-new-year-first"

def phrases(line):
    return [p.strip() for p in re.split(r"(?<=[,:.?])\s+", line) if p.strip()]

tpl = json.load(open("storyboards/trailer-v2.json"))
frames = [round((len(l) / CPS + PAUSE) * FPS) for l in LINES]
frames[-1] += 2 * FPS  # room for the loop tail
total = sum(frames)

beats, t = [], 0.0
for i, (line, fr) in enumerate(zip(LINES, frames)):
    ph = phrases(line)
    beats.append({"id": f"b{i+1}", "sceneId": f"s43-b{i+1}", "intent": INTENTS[i], "narration": line,
                  "phrases": ph, "phraseSpeakers": ["narrator"] * len(ph), "startSeconds": round(t, 4)})
    t += fr / FPS

story = {"schemaVersion": "1.0", "id": SID, "title": "Which Country Gets 2027 First?",
         "topic": "Short 43 (publish 29/30 Dec 2026): midnight takes 26 hours to cross Earth; Kiritimati (UTC+14) first, "
                  "Samoa vs American Samoa 24 h apart, Samoa skipped 30 Dec 2011, Baker/Howland (UTC-12) last. Facts: claude/short-43-new-year-plan.md.",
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
    sc.update({"id": f"s43-b{i+1}", "durationFrames": fr, "animationDurationFrames": fr, "seed": 4300 + i,
               "caption": {"text": f"s43-b{i+1}", "preset": "body"},
               "narrationCue": {"beatId": f"b{i+1}", "phraseIndex": 0, "edge": "start"}})
    sc["config"]["primary"]["asset"] = f"g-b{i+1}"
    sb["scenes"].append(sc)
sb["audio"]["musicCues"] = [{"source": "assets/music/10-curio-between-the-spaces.mp3", "scene": "s43-b1", "offsetSeconds": 0}]

json.dump(story, open(f"stories/{SID}.json", "w"), indent=1, ensure_ascii=False)
json.dump(sb, open(f"storyboards/{SID}.json", "w"), indent=1, ensure_ascii=False)
chars = len(" ".join(LINES))
print(f"{SID}: {len(LINES)} beats, {chars} characters, {total} frames = {total/FPS:.1f} s")
