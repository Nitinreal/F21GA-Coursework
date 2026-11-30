# Explanation video – script (target 2:20, hard limit 2:30)

The brief asks you to explain four things. This script covers them in order:
**(1)** how the model got from Blender to Unreal, **(2)** the issues and fixes, **(3)** the animation
and its concepts, and **(4)** how the final output was made.

**Set-up before you press record (OBS):** screen plus webcam in a corner. Have these windows open and
ready: Blender with `Engine_V04_Final.blend`, Unreal with the Content Browser and
`LS_Engine_V2_Final` in Sequencer, the Movie Render Queue window, and `Video.mp4` in a player.
Practise the script twice. Say it in **your own words**: the wording below is a guide. Only mention
things you actually did and saw.

About 330 words at a calm pace takes 2:15–2:25. If you overrun, cut the lines marked *(optional)*.

---

| Time | Show on screen | Say |
|---|---|---|
| **0:00–0:12** | First 8 s of `Video.mp4` (the lights striking) | "Hi, I'm «name». My Part 2 animation is called *Ignition*. A cutaway four-cylinder engine starts up, shows its pistons firing, explodes into its parts, reassembles and revs, in 55 seconds." |
| **0:12–0:40** | Blender: Outliner with the `SM_` parts; select a piston and show its origin; then the FBX export settings | "I built the engine in Blender as 24 separate parts so each one can move. Every pivot is on its real rotation axis, for example the crank axis and the wrist pins. The red faces are a Boolean cutaway. I exported two FBX files at scale 1, so one Blender metre becomes 100 Unreal centimetres, with hard edges split so the shading survives the import." |
| **0:40–1:10** | Unreal: `V1/01` import dialog, then `V1/03` (flat materials) next to `V2/02` (fixed); the master material graph; the placement report | "I imported with Combine Meshes off. The first problem was materials: FBX only brought flat colours, so I built a master PBR material and 19 instances. Second, the normal maps looked inside-out, because Blender uses OpenGL normals and Unreal uses DirectX, so I flipped the green channel. «Third, the pivots: what you saw.» I also had to account for Unreal being left-handed, so the Y axis is mirrored. And I locked the exposure so it doesn't pump when the lights animate." |
| **1:10–1:55** | Sequencer: scroll the folders; play shot 2 with the curve editor open on the crank; then the exploded-view section | "The animation is built in Sequencer with six cine cameras and camera cuts. The pistons and rods follow the real crank-slider equation, so they stay attached to the crankshaft. The combustion lights flash in firing order 1-3-4-2. I used **anticipation**, where the crank kicks backwards before the starter turns it, then **overshoot** when it catches. **Slow-in and slow-out** on every camera move, **exaggeration** with a slow-motion section, and **overlapping action** in the exploded view, where parts leave top-down and come back bottom-up with a small settle. Secondary actions are the camshafts at half speed and the engine rocking on its mounts." *(optional)* "I also animated light intensity and colour temperature to stage each shot." |
| **1:55–2:20** | Camera lens tracks (focal length and focus), then the Movie Render Queue settings, then the end of `Video.mp4` | "Each camera has animated focal length and focus distance, from 26 to 50 millimetres. I rendered with Movie Render Queue at 1080p with 8 temporal samples for clean motion blur, as an image sequence, and encoded it with ffmpeg to an MP4 of «size» megabytes. One limitation is that the keys are baked. Next time I'd drive the engine with a Control Rig and add Niagara flames. Thanks for watching." |

---

### Checklist before uploading
- [ ] Length ≤ 2:30 (check in the player)
- [ ] Audio is clear (no fan noise), and the webcam is visible
- [ ] Every «…» replaced with what really happened
- [ ] Uploaded to **Canvas** (the brief says explanation videos go to Canvas; only links to your GitHub are allowed)
