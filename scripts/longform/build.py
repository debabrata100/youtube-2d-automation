"""Build a long video from its spec.

  python3 scripts/longform/build.py picture SPEC OUT.mp4 [--from S] [--to S]      picture only (H.264, no sound)
  python3 scripts/longform/build.py stills  SPEC OUT_DIR --at 10,60.5,200         JPG stills at those times
  python3 scripts/longform/build.py sound   SPEC NARRATION_META.json MIX.wav TIMING.json   (see sound.py)
  python3 scripts/longform/build.py short-sound SHORT_SPEC VOICE_STEM.wav MIX.wav   Short: its mix from the long video's voice stem
  python3 scripts/longform/build.py short SHORT_SPEC OUT.mp4 MIX.wav              Short: picture + mix, -14 LUFS
  python3 scripts/longform/build.py captions SPEC OUT.srt [--timing T.json]
  python3 scripts/longform/build.py notes   SPEC OUT.md                           description: chapters, credits
  python3 scripts/longform/build.py qa      SPEC [--video FILE.mp4] [--audio MIX.wav]

Overrides (environment): LONGFORM_TIMING (timing JSON), LONGFORM_ASSETS (extra asset folders, colon-separated, searched
first), LONGFORM_FLIGHTS (flight videos), LONGFORM_COLD (cold-open frames).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def opt(name, default=None, cast=str):
    return cast(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def main():
    cmd = sys.argv[1]; spec = sys.argv[2]
    if cmd == 'picture':
        from longform.film import Film
        f = Film(spec); f.render(sys.argv[3], opt('--from', 0.0, float), opt('--to', None, float))
    elif cmd == 'stills':
        from longform.film import Film
        f = Film(spec); f.stills(sys.argv[3], [float(x) for x in opt('--at').split(',')])
    elif cmd == 'sound':
        from longform import sound
        sound.build(spec, sys.argv[3], sys.argv[4], sys.argv[5])
    elif cmd == 'short-sound':
        from longform import sound
        sound.build_short(spec, sys.argv[3], sys.argv[4])
    elif cmd == 'short':
        from longform.film import Film
        f = Film(spec); f.render(sys.argv[3], preset='veryfast', crf=17, audio=sys.argv[4])
    elif cmd == 'captions':
        from longform import outputs
        outputs.captions(spec, sys.argv[3], opt('--timing'))
    elif cmd == 'notes':
        from longform import outputs
        outputs.notes(spec, sys.argv[3], opt('--timing'))
    elif cmd == 'qa':
        from longform import qa
        sys.exit(qa.main(spec, opt('--video'), opt('--audio'), opt('--timing')))
    else:
        print(__doc__); sys.exit(2)


if __name__ == '__main__':
    main()
