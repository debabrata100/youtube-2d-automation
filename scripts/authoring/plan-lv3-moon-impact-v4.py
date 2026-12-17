"""Long video 3 v4 "Our Moon Is Leaving. Can an Asteroid Bring It Back?": story + storyboard for the paid narration (script v4, 16 Dec 2026).

Script and fact checks: Claude Doc 398154a8-36cd-49d9-9c16-b55c34c5f2f4 (script v4: orbit angle, teaser, Moon core).
Writes NEW files (stories/lv3-moon-impact-v4.json, storyboards/lv3-moon-impact-v4.json); the approved v3 story and narration stay untouched.
Narration-only layout copied from storyboards/trailer-v2.json (one scene per line, hold groups); the picture is built later with scripts/longform.
Times are estimates at 13.8 characters/s plus a short pause per line."""
import copy, json, re

LINES = [
 "Six rocks are about to hit our Moon. One barely scratches it. One shoves it thousands of kilometres. And one is the reason it exists.",
 "That tiny flash is real. It's a rock hitting the Moon, and it moved the whole Moon.",
 "It was about the size of a beach ball, and anyone looking up that night could have seen it.",
 "Here's the strange part: the Moon is leaving us. Every year it drifts almost four centimetres farther away, about as fast as your fingernails grow.",
 "So could an asteroid knock it back toward us? Or push it away even faster?",
 "We almost found out. A rock the size of a building, asteroid 2024 YR4, had a real chance of hitting our Moon in 2032.",
 "It won't. NASA checked again with the Webb telescope, and it misses. So let's run the test ourselves.",
 "We'll hit the Moon six times, each rock bigger than the last, and watch two things: where the Moon goes, and what you'd see from your roof.",
 "Before we start, take a guess: which rock, one to six, is the first to really move the Moon? Drop your number in the comments. No changing it later.",
 "Rock one: thirty centimetres, forty kilograms.",
 "It hits at twenty-five kilometres a second, about twenty-five times faster than a rifle bullet.",
 "There's no air to slow it down, so all that speed turns into heat at once: about five tonnes of TNT.",
 "For one second, a new star shines on the Moon's night side.",
 "Months later, a NASA orbiter found the hole it left: eighteen metres wide.",
 "Remember, it moved the whole Moon. By how much? Less than the width of an atom. So, not much.",
 "NASA has filmed more than three hundred flashes like it, and the Moon kept drifting away through every one.",
 "So what happens when a rock is big enough to see coming?",
 "Rock two: sixty metres, as tall as a twenty-storey building. The size of 2024 YR4.",
 "It hits with the energy of six and a half million tonnes of TNT, more than four hundred Hiroshima bombs, in less than a second.",
 "From Earth, you'd see a flash brighter than any star in the night sky, lasting for minutes.",
 "It digs a crater a kilometre wide and shakes the whole Moon: the most powerful hit there in thousands of years.",
 "Now, quick: does the Moon move closer to us, or farther away? Pick one.",
 "Trick question: it depends which way the rock flies. Head-on, the Moon slows down and swings a little closer. From behind, it speeds up and drifts out.",
 "By how much? About the thickness of a hair. The Moon drifts that far away from us every day anyway.",
 "The real trouble is the rock it throws: up to a hundred thousand tonnes escape, and up to a tenth reaches Earth within days.",
 "Our air burns it up: a meteor shower made of the Moon.",
 "Nothing reaches the ground, but the satellites behind your weather and phone maps would take up to ten years of space dust in days.",
 "But sixty metres is small. Has the Moon ever taken a bigger hit while people were watching?",
 "Rock three: about two kilometres wide, the size of a small town.",
 "In 1178, five monks in England looked up at a thin crescent Moon, and saw something they couldn't explain.",
 "They said its upper horn split in two, and fire and sparks sprang out. Did they really see a rock hit the Moon? Decide now, before I tell you.",
 "Centuries later, people said they'd watched this crater being born: twenty-two kilometres wide.",
 "But a hit that big would throw about ten million tonnes of rock at Earth: a week-long meteor storm the whole world would see.",
 "Not one record of it exists, anywhere in the world.",
 "And the crater? It turned out to be between one and ten million years old. Far too old.",
 "So what did the monks see? Most likely the Moon shimmering through rough air, low over the horizon.",
 "If a rock that size hit tonight, that storm would fill your sky, and for most of a year, big fireballs would come a thousand times more often.",
 "And the Moon itself? It would shift by a few metres: about as far as it drifts away in one human lifetime.",
 "So the big hits we can see are old ones. And one of them, you've already seen.",
 "Rock four: about six kilometres wide, as tall as Mount Kilimanjaro.",
 "This one really hit, a hundred and eight million years ago, while dinosaurs still walked on Earth.",
 "It dug a crater eighty-five kilometres wide and almost five kilometres deep: nearly three Grand Canyons.",
 "It sprayed bright rock in streaks up to fifteen hundred kilometres long.",
 "Look at the next full Moon. Near the bottom, there's one bright spot with lines running out of it, like cracks around a stone chip in a windscreen.",
 "That's Tycho. The Moon you see tonight watched the dinosaurs, and it still wears a mark from their time.",
 "And its orbit? Tycho's rock moved it by about the length of a football pitch. Since then, the Moon has drifted thousands of kilometres farther away.",
 "But Tycho isn't the biggest scar. That one is on the side we never see.",
 "Rock five: perhaps two hundred and sixty kilometres wide, wider than Sri Lanka.",
 "Long ago, one hit the far side of the Moon. How long ago? Nobody knew, until very recently.",
 "It left a basin two and a half thousand kilometres across, almost a quarter of the way around the Moon, and eight kilometres deep, almost as deep as Everest is tall.",
 "China's Chang'e-6 brought back rocks from inside it, and in 2025 they gave the answer: about four and a quarter billion years ago.",
 "The Moon didn't break. It just carries a scar a quarter of its size.",
 "So, the answer you've been waiting for. A hit like this today, head-on, would finally move the Moon: thousands of kilometres closer.",
 "That's more than fifty million years of drifting, undone in one moment. Did you guess rock five?",
 "From your roof, it would look almost the same. But the tides would rise a little higher, and tides are the very reason the Moon is leaving: Earth's spin drags the tide ahead of the Moon, and that bulge keeps tugging it into a wider orbit.",
 "Could anything knock it free, or into us? Only a world the size of Ceres or bigger. The biggest rock that comes near us is about thirty-five kilometres wide. So, you can sleep tonight.",
 "But something far bigger did hit once. Not the Moon. The Earth.",
 "Rock six isn't a rock. It's a planet the size of Mars, and it hit the young Earth.",
 "About four and a half billion years ago, the collision melted both worlds and threw molten rock into space.",
 "Out of that debris came our Moon. One NASA simulation even suggests it may have formed in just a few hours.",
 "It also explains something strange: the Moon's iron heart is tiny, because most of Theia's iron sank into the Earth.",
 "Its core lies about fourteen hundred kilometres down. Our deepest hole on Earth reaches just twelve. So how do we know it's there? The same lasers that measure the Moon drifting away track how it turns and flexes.",
 "Picture it: the newborn Moon, probably more than ten times closer than today, a giant hanging over a young, fast-spinning Earth.",
 "If you guessed rock six, you were half right. The biggest hit in the Moon's story didn't push it away or pull it back. It put it right next to us. And it has been leaving ever since.",
 "Our Moon is still being hit, every single day. Every crater you can see up there was once a flash like the one at the start of this video.",
 "But no rock out there can bring it back. Fingernail by fingernail, it's leaving us.",
 "So here's my question for you: if you could pull the Moon back closer, bigger in our sky but with higher tides, would you? I would. Tell me in the comments.",
 "Our Sun will end without any hit at all, and you can already see how, in tonight's sky."
]
SECTIONS = ['cold', 'cold', 'cold', 'cold', 'cold', 'cold', 'cold', 'cold', 'cold', 'r1', 'r1', 'r1', 'r1', 'r1', 'r1', 'r1', 'r1', 'r2', 'r2', 'r2', 'r2', 'r2', 'r2', 'r2', 'r2', 'r2', 'r2', 'r2', 'r3', 'r3', 'r3', 'r3', 'r3', 'r3', 'r3', 'r3', 'r3', 'r3', 'r3', 'r4', 'r4', 'r4', 'r4', 'r4', 'r4', 'r4', 'r4', 'r5', 'r5', 'r5', 'r5', 'r5', 'r5', 'r5', 'r5', 'r5', 'r5', 'r6', 'r6', 'r6', 'r6', 'r6', 'r6', 'r6', 'end', 'end', 'end', 'end']
INTENTS = ['hook', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'setup', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'setup', 'explanation', 'explanation', 'explanation', 'payoff', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'setup', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'setup', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'setup', 'explanation', 'explanation', 'explanation', 'explanation', 'payoff', 'payoff', 'explanation', 'explanation', 'explanation', 'setup', 'explanation', 'explanation', 'explanation', 'explanation', 'explanation', 'payoff', 'closing', 'closing', 'closing', 'closing']
FPS, CPS, PAUSE = 30, 13.8, 0.35
SID = "lv3-moon-impact-v4"

def phrases(line):
    out = []
    for p in (p.strip() for p in re.split(r"(?<=[,:.?])\s+", line) if p.strip()):
        while len(p) > 95:                                # caption phrases must stay <= 100 characters
            cut = p.rfind(" ", 0, len(p) // 2 + 10); out.append(p[:cut]); p = p[cut + 1:]
        out.append(p)
    return out

assert len(LINES) == len(INTENTS) == len(SECTIONS)
tpl = json.load(open("storyboards/trailer-v2.json"))
frames = [round((len(l) / CPS + PAUSE) * FPS) for l in LINES]
total = sum(frames)

beats, t = [], 0.0
for i, (line, fr) in enumerate(zip(LINES, frames)):
    ph = phrases(line)
    beats.append({"id": f"b{i+1}", "sceneId": f"lv3v4-b{i+1}", "intent": INTENTS[i], "narration": line,
                  "phrases": ph, "phraseSpeakers": ["narrator"] * len(ph), "startSeconds": round(t, 4)})
    t += fr / FPS

story = {"schemaVersion": "1.0", "id": SID, "title": "Our Moon Is Leaving. Can an Asteroid Bring It Back?",
         "topic": "Long video 3 v4: six impacts on our Moon and what each does to its orbit (the Moon drifts 3.8 cm a year); "
                  "script v4 (fact-checked, Claude Doc 398154a8-36cd-49d9-9c16-b55c34c5f2f4).",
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
    sc.update({"id": f"lv3v4-b{i+1}", "durationFrames": fr, "animationDurationFrames": fr, "seed": 4400 + i,
               "caption": {"text": f"lv3v4-b{i+1}", "preset": "body"},
               "narrationCue": {"beatId": f"b{i+1}", "phraseIndex": 0, "edge": "start"}})
    sc["config"]["primary"]["asset"] = f"g-b{i+1}"
    sb["scenes"].append(sc)
sb["audio"]["musicCues"] = [{"source": "assets/music/6-space-singularity.mp3", "scene": "lv3v4-b1", "offsetSeconds": 0}]  # placeholder; the real score is built in scripts/longform

json.dump(story, open(f"stories/{SID}.json", "w"), indent=1, ensure_ascii=False)
json.dump(sb, open(f"storyboards/{SID}.json", "w"), indent=1, ensure_ascii=False)
chars = len(" ".join(LINES))
print(f"{SID}: {len(LINES)} beats, {chars} characters, {total} frames = {total/FPS:.1f} s")
