# Claude skills from the Bonovation Lab videos

## Two skills for 3D game characters

These are the two skills I used in a [Bonovation Lab](https://www.youtube.com/@BonovationLab) video, where Claude turns one drawing of a penguin into a hero in my game.

| Skill | What it does | In the video |
|---|---|---|
| `measured-3d-models` | Claude measures your drawing, builds the model in Blender from slices instead of balls, and a script compares the outline with the drawing | Step 1 |
| `moving-game-characters` | Rules for cutting a stiff character into parts that can walk, wave and hold things | Step 3 |

Step 2 (from 1.16 million to 39,270 triangles) used no skill, only the prompt. All three prompts are in `prompts/`, exactly as I used them.

### You need
- [Claude Code](https://claude.com/claude-code)
- Blender 4.2 or newer (I used 5.1), with `blender` on the PATH
- Python 3 with `numpy pillow scipy` (`pip install numpy pillow scipy`)

### Install
Download this repository (green "Code" button, then "Download ZIP") and copy the two folders from `skills/` into `.claude/skills/` in your project (or into `~/.claude/skills/` for all projects), then start Claude Code there.

### Use
1. Put a picture of your character in the project as `ref/hero.png`. Best is front, right side and back next to each other, standing still, on a plain background without shadows.
2. Ask, for example: "Build the character in ref/hero.png as a 3D model in Blender. Use the measured-3d-models skill."
3. When you like the model: "Bring it to life for a game: stand, walk, wave. Use the moving-game-characters skill."

### What to expect
- My three runs took 80 minutes together and cost about 16 dollars at API prices. One run each, so yours will look different.
- The first model is far too heavy for a game. Prompt 2 is the step that makes it light.
- The result is separate parts on joints, like a puppet, not a skinned skeleton. Getting it into your engine is still your work.
- Claude writes and runs Python on your computer. Look at what it wants to run.

`LESSONS.md` grows: when something needs more than two tries, Claude can write down what fixed it. The last three entries come from the penguin.

The outline check was inspired by blender-image-to-3d (Majid Manzarpour, MIT) and reference-modeling (Colin Urban, MIT). The code is my own.

## License
MIT, see [LICENSE](LICENSE). Use the skills for whatever you like, also commercially.
