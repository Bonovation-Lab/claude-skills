---
name: measured-3d-models
description: Build a 3D model in Blender with Python so that it really matches a reference picture instead of ending up as balls and blocks. Use whenever the user wants a character, creature, prop or building modelled in Blender from a drawing, concept image or turnaround, or says a model looks blocky, generic, too simple or not like the picture.
---

# Measured 3D models

Four rules. They exist because the first idea is always a pile of spheres, and because "looks good to me" is not a check.

1. **Measure the picture.** Work from numbers, not from "the nose is a bit long".
2. **No balls.** Big shapes are stacked slices with a skin over them, never primitives.
3. **Do not grade your own homework.** A script compares the outline with the drawing.
4. **If it goes wrong, write it down** in LESSONS.md, so it only goes wrong once.

You need: Blender 4.2 or newer (`blender` on the PATH, or its full path), Python 3 with `numpy pillow scipy`.
On Windows the command is often `py` instead of `python`. Check both once before you start; if a library is missing, ask the user to install it.
Do not rewrite the scripts to get around a missing program.
`SKILL` below = the folder of this file. The model faces **-Y** (Blender's normal front view), Z is up, feet on z = 0, metres.
Read `LESSONS.md` first.

## 1. Measure the picture

Best input: one picture with front, right side (facing image-right) and back, standing still, plain background, no shadows.
Only one view? Ask the user for a turnaround, or go on with that view and say in the report which sides are guessed.

```
python SKILL/scripts/measure.py trace REF.png --out work/ref --height 1.2 --views front,side,back
```

Look at `work/ref/guide.png`: every box must hug one figure. Then read the json per view: width and centre of 20 height slices
in metres, the outline, the main colours. Write a short `work/brief.md`:
- 8 to 12 sizes you measured (head height, widest point and its height, leg length, beak length ...).
- A parts list. For each part: which slices, or which method from step 2.
- The 3 to 5 things that make the outline recognisable.

## 2. Big shapes first, and no balls

Banned for the body, head, limbs, clothes, hair and anything else bigger than a hand: `primitive_uv_sphere_add`, `ico_sphere`, `cube`,
`cylinder`, `cone`, `torus`, metaballs. Allowed for small things: eyes, buttons, rivets.

Use `scripts/shapes.py` (read its docstring):

| Part | Method |
|---|---|
| body, head, belly, coat, trousers, boots | `loft(rings)`: 8 to 16 rings. Width from the front view, depth from the side view, at the same height |
| arms, wings, tails, horns, straps, rope | `sweep(path, radii)` with a flat or round section |
| things that are turned: bells, pots, wheels, hats | `revolve(profile)` |
| flat things with an outline: feet, ears, badges, bag flaps | `extrude(outline, depth)` |
| cloth over a body | a second loft, a few cm bigger than the body, open where the cloth is open, with real thickness |

A body is not symmetric from front to back: move the ring centres, the side view tells you where.
Build only the big shapes now, in one grey. No face, no buttons.

## 3. Let the script grade it

```
blender -b work/model.blend --python SKILL/scripts/shoot.py -- --out work/r01 --ref work/ref --views q34
python SKILL/scripts/measure.py check --ref work/ref --render work/r01 --out work/r01
```

It prints the overlap per view and the biggest differences ("40-45 % from the top: too narrow by 0.06 m"), and draws
`check_<view>.png`: grey fits, red is missing, blue is too much.
- Fix the biggest difference, one thing per round, new folder per round (r02, r03 ...).
- **What is a good number?** For a round, chubby figure a plain cone already gets about 0.79, so 0.85 means nothing. Aim for 0.92 or more
  in every view for round figures, 0.85 for thin ones with arms and gear sticking out. Stop when three rounds bring nothing more.
- Never report a number you did not get.
- The outline knows nothing about the inside. LOOK at every render next to the drawing as well: do parts float, is a surface
  dented, does it read as the character?

## 4. Details, then colour

Face, clothes edges, straps, buckles. Fur and wool edges: rows of small tapered tufts along the edge, never one smooth tube.
Colours: start from the hex values in the json. Give parts of one material small differences in shade.
Smooth shading on soft things, sharp edges on hard things (`shade` in shapes.py).
Render again, grade again: details must not make the outline worse.

## 5. Finish

- Final renders: front, side, back, q34. Compare them once more with the drawing, part by part.
- Report: overlap per view, triangles, what was guessed, what is still wrong.
- **Rule four:** if something needed more than two tries, add one entry to `LESSONS.md`: what went wrong, how it looked, what fixed it.

What this skill does not do: painted textures, real fur, rigging, animation.
