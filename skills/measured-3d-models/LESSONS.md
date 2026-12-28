# Lessons

One entry per lesson: what went wrong, how you notice, what fixed it. Add your own at the top.

- **Holes in the game engine that Blender does not show.** Blender draws both sides of a surface, game engines only the front.
  Recalculate the normals to the outside and switch on back-face culling before you say it is finished.
- **A crown of a tree made of balls reads as balls**, also with nice leaves on it. One lumpy hull for the whole crown, then leaves.
- **Checking only the front view** gives a model that is right from the front and flat from the side. Always check two views or more.
- **Shadows under the figure in the drawing** get measured as feet. Look at guide.png before you trust a number.

- **Pale fur on a grey background is missing from the traced outline.** The mask has black bites where cream or snowy fur should be, so the
  check says "too wide" where the model is right. Look at `<view>_mask.png` too, not only guide.png; `trace --tol 22` instead of 60 fixed it.
- **A bag on a coat gets swallowed by the coat.** Push the cloth and the body back behind the bag's plane instead of moving the bag out.
- **Fur made of tufts looks like a pine cone** when tufts are few and thick. Smaller spacing (6-7 mm), thinner tufts, close shades.
