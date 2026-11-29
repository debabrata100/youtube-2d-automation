"""The recurring astronaut crew (M4.6 redesign): one place for each character's look, so every board draws them the same.
Each entry: `kit` (toon figure fields) and `height` (relative to the board's figure height). Silhouettes differ on purpose:
Rook tall and broad with an antenna, Pip short and round, Nova slim with a ponytail, Arka medium with a head lamp."""

CAST = {
    'rook': dict(height=1.1, kit=dict(
        outfit='astronaut', seed=7, suit='#e6eaf1', stripe='#d6453b', skin='#dcb08c', visor='#3b4a73', visorTint='#8da0d6',
        build={'head': .95, 'torso': 1.1, 'arms': 1.08, 'legs': 1.12}, bulk=1.12, suitStyle='boxy',
        features=['brows', 'mustache', 'antenna'], patch={'color': '#d6453b', 'text': 'R'})),
    'pip': dict(height=.84, kit=dict(
        outfit='astronaut', seed=21, suit='#7fcf8a', stripe='#2f8f4a', skin='#f3d2b5', visor='#d9f7df',
        build={'head': 1.12, 'torso': .86, 'arms': .9, 'legs': .74}, bulk=1.3, suitStyle='round',
        features=['glasses'], patch={'color': '#2f8f4a', 'text': 'P'})),
    'nova': dict(height=1.0, kit=dict(
        outfit='astronaut', seed=31, suit='#b48cf2', stripe='#6d3fc4', skin='#f6dcc8', visor='#efe4ff',
        build={'head': .98, 'torso': 1.0, 'arms': 1.0, 'legs': 1.12}, bulk=.84, suitStyle='round',
        features=['brows', 'ponytail'], patch={'color': '#6d3fc4', 'text': 'N'})),
    'arka': dict(height=.97, kit=dict(
        outfit='astronaut', seed=11, suit='#e8b84a', stripe='#b97a14', skin='#f1d3b8', visor='#ffe6a3',
        build={'head': 1, 'torso': 1, 'arms': 1, 'legs': 1}, bulk=1.0, suitStyle='round',
        features=['brows', 'lamp'], patch={'color': '#b97a14', 'text': 'A'})),
}
REPLACED = ('suitStyle', 'helmetStyle', 'features', 'stripe', 'skin', 'build', 'visor', 'suit', 'seed', 'outfit')


def dress(kit, who, fig_h, light=0, rim='#ffb35c'):
    """Apply a cast member's look to a figure kit in place (keeps its poses, faces and tracks)."""
    c = CAST[who]
    for k in REPLACED: kit.pop(k, None)
    kit.update(c['kit'])
    kit['height'] = round(fig_h * c['height'], 4)
    kit['render'] = 'toon'; kit['rim'] = rim; kit['lightAngle'] = light
    return kit
