"""Video 34 v3.4: splice the new pieces into v3.3, picture only, keeping v3.3's audio exactly.
usage: python3 v34_splice.py chunk K   (K = 0..7: encodes output frames in eighths, each well under 3 minutes)   |   python3 v34_splice.py join"""
import os, sys, subprocess
HOME = os.path.expanduser('~'); SSD = f'{HOME}/mnt/Gahanarka-SSD'; J = f'{SSD}/jobs/v34-bh'
V33 = f'{SSD}/gahanarka-upload/34-time-dilation-long/one-second-here-10000-years-on-earth-v3.3.mp4'
OUT = f'{SSD}/gahanarka-upload/34-time-dilation-long/one-second-here-10000-years-on-earth-v3.4.mp4'
TOTAL = 15820
REPL = [(521, 798, f'{J}/ladder_0.mp4'), (3082, 3151, f'{J}/ladder_1.mp4'), (8346, 8524, f'{J}/ladder_2.mp4'),
        (8534, 10102, f'{J}/v34bh_segA_8534_10102.mp4'), (10271, 10334, f'{J}/v34bh_segB_10271_10334.mp4'),
        (10413, 10597, f'{J}/v34bh_segC_10413_10597.mp4'), (11162, 11307, f'{J}/ladder_3.mp4')]


def pieces():
    out = []; f = 0
    for a, b, src in REPL:
        if f < a: out.append((f, a - 1, V33, f))
        out.append((a, b, src, 0)); f = b + 1
    if f < TOTAL: out.append((f, TOTAL - 1, V33, f))
    return out          # (out_first, out_last, source, source_first)


N_CHUNKS = 8


def chunk(k, n=N_CHUNKS):
    lo = TOTAL * k // n; hi = TOTAL * (k + 1) // n - 1
    ins, fl = [], []
    for (a, b, src, s0) in pieces():
        A, B = max(a, lo), min(b, hi)
        if A > B: continue
        i = len(fl); st = s0 + (A - a); L = B - A + 1
        if src == V33: ins += ['-ss', f'{st / 30:.6f}', '-i', src]; st = 0
        else: ins += ['-i', src]
        fl.append(f'[{i}:v]trim=start_frame={st}:end_frame={st + L},setpts=PTS-STARTPTS,format=yuv420p[p{i}]')
    m = len(fl)
    fc = ';'.join(fl) + ';' + ''.join(f'[p{i}]' for i in range(m)) + f'concat=n={m}:v=1:a=0[v]'
    cmd = ['ffmpeg', '-loglevel', 'error', '-y'] + ins + ['-filter_complex', fc, '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'veryfast',
           '-crf', '16', '-profile:v', 'high', '-r', '30', f'{J}/v34_chunk{k}.mp4']
    subprocess.run(cmd, check=True); print('chunk', k, lo, hi)


def join():
    open(f'{J}/v34_list.txt', 'w').write(''.join(f"file '{J}/v34_chunk{k}.mp4'\n" for k in range(N_CHUNKS)))
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{J}/v34_list.txt', '-i', V33, '-map', '0:v', '-map', '1:a',
                    '-c', 'copy', '-movflags', '+faststart', OUT], check=True)
    print('wrote', OUT)


if __name__ == '__main__':
    if sys.argv[1] == 'chunk': chunk(int(sys.argv[2]))
    else: join()
