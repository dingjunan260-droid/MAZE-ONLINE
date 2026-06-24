# MazeOnline Character Asset Pipeline

## Scope

This pipeline prepares source folders, runtime asset contracts, V2 animation
metadata, and validation tools. It does not change the current Web, Canvas, or
Pygame character renderer. A manifest entry with `assets_pending` is metadata
only and must continue to use the existing compatibility character.

## Stable IDs

| Character ID | Display name | Archetype | Skill ID |
| --- | --- | --- | --- |
| `default_female` | Aria / 默认探险者·女 | `explorer` | `steady_step` |
| `default_male` | Orin / 默认探险者·男 | `explorer` | `steady_step` |

These IDs extend `lobby/shared_ids.json`; do not create a second character ID
registry. `steady_step` is the only shared default-character skill in this
phase. Retired concept skills and combat actions must not enter manifests or
animation configs.

## Source And Runtime Separation

`assets_source/characters/<character_id>/` stores concept references, uncut
lobby strips, directional maze strips, portrait sources, and raw effect work.
The browser must never load from this directory.

`lobby/static/assets/characters/` is the runtime root. Only reviewed WebP
sprites, portraits, effect images, and their matching JSON configs belong
there. Large reference boards stay in `assets_source`; check their file size
before committing.

Run the idempotent directory initializer after cloning:

```powershell
python tools/init_character_asset_dirs.py
python tools/init_character_asset_dirs.py --character default_female
```

## Lobby Sheet V2

- Frame: 128 x 128 pixels
- Sheet: 512 x 512 pixels, 4 columns x 4 rows
- Valid frames: 0 through 12
- Empty frames: 13, 14, 15
- Foot anchor: `(0.5, 1.0)`
- Actions: `idle`, `walk_left`, `walk_right`, `sit_sofa`,
  `collect_starlight`, `coin_obtain`, `chat_happy`, `chat_confused`,
  `ready`, and `victory`

The canonical template is
`assets_source/templates/lobby_actions.template.json`.

## Maze 8-Direction Sheet V2

- Frame: 96 x 96 pixels
- Sheet: 576 x 768 pixels, 6 columns x 8 rows
- Direction order: N, NE, E, SE, S, SW, W, NW
- Each row: 2 idle frames followed by 4 walk frames
- Total: 48 frames
- Foot anchor: `(0.5, 1.0)`

The canonical template is `assets_source/templates/maze_8dir.template.json`.
Do not reorder direction rows for an individual character.

## Image Production Requirements

Generated images are source material, not runtime assets. Every candidate must
pass all of these steps:

1. Remove the background cleanly and preserve a real alpha channel.
2. Cut the source into the frozen frame layout.
3. Align feet to the `(0.5, 1.0)` anchor without per-frame drift.
4. Scale consistently without soft, uneven silhouettes.
5. Preview every animation and every maze direction at game size.
6. Review clipping, transparent edges, color consistency, and readability.
7. Export approved runtime files as WebP and run the validator.

Portraits must have transparent backgrounds and consistent head scale across
neutral, happy, and focused expressions. Skill effects must not hide the
character silhouette or change collision rules.

## Manifest State Gate

`assets_pending` means image files and character-specific configs may be
missing. The current renderer must ignore the entry.

Change a character to `ready` only when:

- every path in its `assets` object exists under the runtime root;
- both animation configs conform to V2;
- all shared `steady_step` effect files exist;
- visual review and animation preview are complete; and
- `python tools/validate_character_assets.py` exits with code 0.

The validator never reads or writes the player database.

## Validation

```powershell
python tools/validate_character_assets.py
python -m py_compile tools/init_character_asset_dirs.py tools/validate_character_assets.py
```

Pending characters should produce informational messages and a successful
exit code. A `ready` character with any missing or invalid asset must fail.
