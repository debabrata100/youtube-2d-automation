"""Long video 3 "What Happens When an Asteroid Hits Our Moon": story + storyboard for the paid narration (script v3, locked 16 Dec 2026).

Script and fact checks: Claude Doc 523398d4-79d1-4446-907f-56aa0f267d7c (rev 215). Narration-only layout copied from
storyboards/trailer-v2.json (one scene per line, hold groups); the picture is built later with scripts/longform.
Times are estimates at 13.8 characters/s (R1 on Eleven v4) plus a short pause per line."""
import copy, json, re

LINES = [
 "You're watching a real explosion on the Moon.",
 "A rock about thirty centimetres wide made it, and anyone looking up could have seen the flash.",
 "And a rock the size of a building could have made a far bigger one: asteroid 2024 YR4, once given a real chance of hitting our Moon.",
 "It won't. NASA checked again with the Webb telescope, and it misses.",
 "But it left a better question: what does an asteroid really do to our Moon, and what would you see from here?",
 "So let's hit it six times, each rock bigger than the last.",
 "The last one is the reason the Moon exists at all.",
 "Rock one: thirty centimetres, forty kilograms.",
 "It hits at twenty-five kilometres a second, about twenty-five times faster than a rifle bullet.",
 "There's no air to slow it down, so all that speed turns into heat at once: about five tonnes of TNT.",
 "For one second, a new star shines on the Moon's night side.",
 "Months later, a NASA orbiter found the hole it left: eighteen metres wide.",
 "And it isn't rare. NASA has filmed more than three hundred flashes like it.",
 "Our Moon is hit every day. Most rocks are too small to see. So what happens when one isn't?",
 "Rock two: sixty metres, as tall as a twenty-storey building. The size of 2024 YR4.",
 "It hits with the energy of six and a half million tonnes of TNT.",
 "From Earth, you'd see a flash brighter than any star in the night sky, lasting for minutes.",
 "It digs a crater a kilometre wide and shakes the whole Moon: the most powerful hit there in thousands of years.",
 "Up to a hundred thousand tonnes of rock escape, and up to a tenth reaches Earth within days.",
 "Our air burns it up: a meteor shower made of the Moon.",
 "Nothing reaches the ground. But satellites have no air to hide behind: the ones behind your weather, TV and phone maps would take up to ten years' worth of space dust in days.",
 "If it had hit, the best seats were in East Asia, Australia and across the Pacific.",
 "But sixty metres is small. Has the Moon ever taken a bigger hit while people were watching?",
 "Rock three: about two kilometres wide, the size of a small town.",
 "In 1178, five monks in England watched a thin crescent Moon.",
 "They said its upper horn split in two, and fire and sparks sprang out.",
 "For years, people said they'd watched a crater being born: Giordano Bruno, twenty-two kilometres wide.",
 "But a hit that big would throw about ten million tonnes of rock at Earth: a week-long meteor storm the whole world would see.",
 "Not one record of it exists, anywhere in the world.",
 "And the crater turned out to be between one and ten million years old.",
 "The monks most likely saw the Moon shimmering through rough air.",
 "But if a rock that size hit tonight, that storm would fill your sky too. And for most of a year, big fireballs would cross it a thousand times more often than now.",
 "So the big hits we can see are old ones. And one of them, you've already seen.",
 "Rock four: about six kilometres wide, as tall as Mount Kilimanjaro.",
 "This one really hit, a hundred and eight million years ago, while dinosaurs still walked on Earth.",
 "It dug a crater eighty-five kilometres wide and almost five kilometres deep.",
 "It sprayed bright rock in streaks up to fifteen hundred kilometres long.",
 "Look at the next full Moon. Near the bottom, there's one bright spot with lines running out of it, like cracks around a stone chip in a windscreen.",
 "That's Tycho, still bright enough to see from your roof. The Moon you see tonight watched the dinosaurs, and it still wears a mark from their time.",
 "Now imagine it hitting tonight. A new Tycho opens in front of you, and within days, rock three's storm comes back, dozens of times bigger.",
 "But Tycho isn't the biggest scar. That one is on the side we never see.",
 "Rock five: perhaps two hundred and sixty kilometres wide, wider than Sri Lanka.",
 "About four and a quarter billion years ago, one hit the far side of the Moon.",
 "It left a basin two and a half thousand kilometres across, almost a quarter of the way around the Moon, and eight kilometres deep.",
 "In 2024, China's Chang'e-6 brought back the first rocks from inside it, and in 2025 scientists used them to date the hit.",
 "The Moon didn't break. It just carries a scar a quarter of its size.",
 "From your roof, you'd see nothing change on the Moon's face. But we'd be catching its rocks for thousands of years: about one in five pieces that escape the Moon ends up hitting Earth.",
 "So what would it take to break a world? Something far bigger. And it happened.",
 "Rock six isn't a rock. It's a planet the size of Mars, and it hit the young Earth.",
 "About four and a half billion years ago, the collision melted both worlds and threw molten rock into space.",
 "Out of that debris came our Moon. One NASA simulation even suggests it may have formed in just a few hours.",
 "So the biggest hit in the Moon's story isn't one it survived. It's the one that made it.",
 "Our Moon is still being hit, every single day.",
 "Every crater you can see up there was once a flash like the one at the start of this video.",
 "And the biggest flash of all made the Moon itself.",
 "The Moon began with a flash. Our Sun will end without one, and you can already see how, in tonight's sky."
]
INTENTS = ["hook", "explanation", "explanation", "payoff", "setup", "setup", "setup", "setup", "explanation", "explanation", "explanation", "explanation", "explanation", "setup", "setup", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "setup", "setup", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "payoff", "explanation", "setup", "explanation", "explanation", "explanation", "explanation", "explanation", "payoff", "explanation", "setup", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "explanation", "payoff", "closing", "closing", "closing", "closing"]
FPS, CPS, PAUSE = 30, 13.8, 0.35
SID = "lv3-moon-impact"

def phrases(line):
    return [p.strip() for p in re.split(r"(?<=[,:.?])\s+", line) if p.strip()]

assert len(LINES) == len(INTENTS)
tpl = json.load(open("storyboards/trailer-v2.json"))
frames = [round((len(l) / CPS + PAUSE) * FPS) for l in LINES]
total = sum(frames)

beats, t = [], 0.0
for i, (line, fr) in enumerate(zip(LINES, frames)):
    ph = phrases(line)
    beats.append({"id": f"b{i+1}", "sceneId": f"lv3-b{i+1}", "intent": INTENTS[i], "narration": line,
                  "phrases": ph, "phraseSpeakers": ["narrator"] * len(ph), "startSeconds": round(t, 4)})
    t += fr / FPS

story = {"schemaVersion": "1.0", "id": SID, "title": "What Happens When an Asteroid Hits Our Moon",
         "topic": "Long video 3: six impacts on our Moon, from NASA's filmed 2013 flash to Theia; script v3 "
                  "(fact-checked, Claude Doc 523398d4-79d1-4446-907f-56aa0f267d7c).",
         "language": "en-US", "targetAudience": "Curious adults 25-44, global",
         "durationSeconds": total / FPS, "storyboard": f"storyboards/{SID}.json", "beats": beats}

sb = copy.deepcopy(tpl)
sb["projectId"], sb["title"] = SID, story["title"]
hold = tpl["groups"][1]
sb["groups"] = [tpl["groups"][0]]
scene_tpl = tpl["scenes"][0]
sb["scenes"] = []
for i, fr in enumerate(frames):
    g = copy.deepcopy(hold); g["id"] = f"g-b{i+1}"; g["layers"][0]["id"] = f"hold-b{i+1}"
    sb["groups"].append(g)
    sc = copy.deepcopy(scene_tpl)
    sc.update({"id": f"lv3-b{i+1}", "durationFrames": fr, "animationDurationFrames": fr, "seed": 4300 + i,
               "caption": {"text": f"lv3-b{i+1}", "preset": "body"},
               "narrationCue": {"beatId": f"b{i+1}", "phraseIndex": 0, "edge": "start"}})
    sc["config"]["primary"]["asset"] = f"g-b{i+1}"
    sb["scenes"].append(sc)
sb["audio"]["musicCues"] = [{"source": "assets/music/6-space-singularity.mp3", "scene": "lv3-b1", "offsetSeconds": 0}]  # placeholder for the narration storyboard; the real score is built in scripts/longform

json.dump(story, open(f"stories/{SID}.json", "w"), indent=1, ensure_ascii=False)
json.dump(sb, open(f"storyboards/{SID}.json", "w"), indent=1, ensure_ascii=False)
chars = len(" ".join(LINES))
print(f"{SID}: {len(LINES)} beats, {chars} characters, {total} frames = {total/FPS:.1f} s")
