# Engine Animation – «Your Full Name»

### *IGNITION – Anatomy of an Inline-Four* · F21GA Part 2 · Unreal Engine 5.8 · 55 s

▶ **Final video:** [`Video.mp4`](Video.mp4) (1920×1080, 30 fps, 55.0 s)
**Development evidence:** [V1 – import & first draft](Unreal_Project_Output_V1/) ·
[V2 – pipeline fixes & lighting](Unreal_Project_Output_V2/) ·
[V3 – final Sequencer build](Unreal_Project_Output_V3/)

![Storyboard / previz](images/storyboard.png)

---

## 1. Idea

A dormant engine sits in a dark studio. The lights strike. The crank kicks **back** and then catches.
We look inside the cylinders as they fire in order 1-3-4-2. The engine flies apart into its
components, snaps back together and revs, and finally settles under its title.

I chose an engine because **its motion *is* its meaning**. Every part moves for a mechanical reason,
which let me show animation principles (timing, anticipation, overlapping action, secondary action)
on a subject where correct motion can be checked against real equations.

## 2. From Blender to Unreal (workflow)

### 2.1 The model
| V01 block-out | V02 detail (modifiers live) | V03 materials | V04 final + studio |
|---|---|---|---|
| ![](images/V01_Blockout.jpg) | ![](images/V02_Detail_ClayMaterials.jpg) | ![](images/V03_Materials.jpg) | ![](images/V04_Final_Studio.jpg) |

* **24 separate parts**, so each one can be animated. They are named `SM_…` (Unreal convention).
* **Each pivot sits on its rotation axis** (crank axis, wrist pins, camshaft axes, idler axis). This
  was set in Blender *before* export, because Sequencer rotates parts around their pivot.
* The **cutaway** is an *Exact* Boolean with material *Transfer*, so the cut faces get the red
  "section" material used in engineering cutaway models.
* Real proportions: 80 mm bore, 80 mm stroke (4 cm crank throw) and a 14 cm con-rod. These numbers
  drive the animation.

### 2.2 Export settings (Blender 5.2 LTS → FBX)
| Setting | Value | Why |
|---|---|---|
| Objects | engine parts and studio set as two FBX files | the set can be re-imported on its own |
| Scale | 1.0, *Apply Unit*, *FBX Scale None* | 1 Blender metre → 100 Unreal cm (verified: scale 1.000) |
| Axes | −Z forward, Y up (default) | Unreal converts to Z-up. **Y is mirrored** (right-handed → left-handed) |
| Geometry | modifiers applied, hard edges **split**, smoothing *Face* | normals survive even if the importer recomputes them |
| Animation | off | all animation is made in Unreal, as the brief asks |

### 2.3 Import into Unreal
«Describe what you did: e.g. "I imported Engine_Assembly.fbx through the Content Browser with
*Combine Static Meshes* off, so each part stayed a separate mesh."» See
`Unreal_Project_Output_V1/01_fbx_import_dialog.png` and `03_raw_import_viewport.png`.

### 2.4 Pipeline problems I found and how I fixed them
| # | Problem (how I noticed) | Cause | Fix | Evidence |
|---|---|---|---|---|
| 1 | Materials arrived as **flat colours**, with no metal, roughness or normal detail | FBX only carries a basic material; Blender node networks do not transfer | Built one **master PBR material** (`M_F21GA_Master`) and **19 material instances**, then re-assigned every slot by name | V1/03 → V2/02, V2/03 |
| 2 | Normal maps read **inside-out** (bumps looked like dents) | Blender bakes OpenGL normal maps (+Y), Unreal expects DirectX (−Y) | **Flip Green Channel** on import; roughness/normal maps set to **sRGB off** (they are data) | V2/03 |
| 3 | «Pivots: kept / at the world origin – what you saw» | The legacy FBX option *Transform Vertex to Absolute* bakes every part's position into its vertices | Untick it. The build script also measures each mesh's bounds and recovers the Blender position either way (placement report) | V2/01 |
| 4 | Rotation directions: Blender is right-handed, Unreal is left-handed | Y axis is mirrored: (x, y, z) m → (100x, −100y, 100z) cm | Derived the sign: Unreal *roll* = Blender X-rotation. Checked numerically: rods stay on the crank pins with error < 10⁻¹² cm | figure §4.4 |
| 5 | Risk of soft/hard edges being lost (the 5.5+ Interchange importer can recompute normals) | normals rebuilt from topology | Split hard edges (> 32°) in Blender before export | V2/02 |
| 6 | Auto-exposure "pumping" when the lights animate | eye adaptation reacts to each light cue | **Locked exposure** (EV100 = «3») in an unbound Post Process Volume | V2/04 |
| 7 | Title faintly visible before its reveal | Lumen bounce and spill light | **Lighting channel 1** (only the title spot reaches it), and the title waits below the floor until the hero shot | V3/stills |

## 3. Scene and lighting
Physically based lights (candela) with colour temperature, in a black studio with a glossy floor and
volumetric fog:

| Light | Type | Role |
|---|---|---|
| Key | 80×50 cm rect, 6200 → 4700 K | main shape. Warms at ignition, dims in the cylinder shot so the flashes read |
| Fill | 100×70 cm rect, 8000 K, low | contrast ratio, cool shadow side |
| Top | rect | sheen on the red cam cover |
| Rim L / Rim R | hard spots behind | separate the silhouette from the black. Visible beams in the fog |
| Floor pool | spot from above | grounds the floating engine with a shadow |
| Title spot | spot, **lighting channel 1** | reveals the title only |
| Combustion ×4 | point lights in each cylinder | flash in **firing order 1-3-4-2**, attached to the engine |

Post-processing: Lumen GI and reflections, bloom 0.55, vignette 0.45, subtle grain and chromatic
aberration, and motion blur.

## 4. Animation

### 4.1 Sequencer structure
![Sequencer](Unreal_Project_Output_V3/01_sequencer_overview.png)
`LS_Engine_V2_Final`: **6 cine cameras with camera cuts**, 24 part tracks plus `ENGINE_ROOT`, 11
light tracks (intensity / temperature), a title track, a fade track and markers for every story beat.

### 4.2 Shot list
| # | Time | Shot | What happens |
|---|---|---|---|
| 1 | 0–6 s | Reveal: slow push-in | lights strike one by one (rim → key flicker → fill) |
| 2 | 6–14 s | Ignition: face-on to the timing drive | crank **kicks back** −25°, starter "chug", **catch** with speed flare, camera shake, light warms |
| 3 | 14–26 s | Inside: truck along the cutaway | pistons and rods, firing flashes, **slow-motion** ramp |
| 4 | 26–38 s | Exploded: orbit and pull-back | 23 parts leave in a **stagger**, float, the crank spins 360°, everything returns |
| 5 | 38–48 s | Full power: low angle on the flywheel | rev-up to 2.2 rev/s, engine **leans** under load, motion blur |
| 6 | 48–55 s | Hero: crane up and back | title rises into its spotlight, fade to black |

### 4.3 Animation concepts I applied
| Concept | Where | How |
|---|---|---|
| Keyframes & interpolation | every track | linear keys reduced with the Ramer–Douglas–Peucker algorithm (≈25–40k keys, error < 0.1 mm) |
| Timing & spacing / slow-in slow-out | crank speed, cameras | eased speed ramps; smoother-step camera moves |
| **Anticipation** | shot 2 | the crank turns *backwards* 25° before the starter turns it forwards |
| **Overshoot / follow-through** | ignition, exploded view | speed flares to 1.4 rev/s then settles; parts overshoot (ease-out-back) and "clunk" home |
| **Overlapping action** | exploded view | parts leave top-down and return bottom-up, each a few frames apart |
| **Secondary action** | whole film | cams at ½ crank speed, idler pulley, engine rocking on its mounts, floating bob |
| **Exaggeration** | shot 3 | slow-motion section (0.9 → 0.22 rev/s) |
| **Staging** | lights + depth of field | key dims so the flashes lead the eye; shallow f/2.8 close-ups |
| Arcs | shot 4 camera | orbit on a circular path |
| Kinematic / procedural animation | pistons, rods | crank-slider equation, see below |

### 4.4 The mechanism: the real crank-slider equation
Every piston and rod is driven by the crank angle θ (r = 4 cm, l = 14 cm):

*piston pin height* = r·cos θ + √(l² − r²·sin² θ)  ·  *rod angle* = −asin(r·sin θ / l)

![Animation curves](images/animation_curves.png)

### 4.5 Cameras
Cine Camera Actors with a Super 35 filmback (23.76 × 13.365 mm). Focal lengths run from 26 mm (wide,
exploded view) to 50 mm (close-ups). Aperture is f/2.8–5.6, and **focus distance is animated every
frame to the subject** (pulled focus). A short procedural camera shake marks the ignition moment.

### 4.6 Blueprint
«If you built BP_LightSweep: "A Blueprint spotlight with an *Expose to Cinematics* variable
`SweepAngle`, keyed in Sequencer and applied through a function called from the Construction Script
(for editor preview) and Event Tick (because Construction Script changes do not run in renders)."
Add the screenshot `V3/05_blueprint_lightsweep.png`. Otherwise delete this section.»

### 4.7 My own manual edits
«List what you changed by hand in Sequencer, e.g. "moved the last key of CAM_01 to frame the cam
cover better", "changed the key-light flicker".»

## 5. Output
| Setting (Movie Render Queue) | Value |
|---|---|
| Sequence / map | `LS_Engine_V2_Final` / `Engine_Showcase` |
| Resolution / frame rate / length | 1920×1080 / 30 fps / 1,650 frames = 55.0 s |
| Anti-aliasing | 8 temporal samples (accumulated sub-frames give clean edges *and* true motion blur); engine AA off |
| Warm-up | 32 engine + 32 render frames (Lumen and exposure history settled before frame 0) |
| Output | JPEG sequence, then **ffmpeg** H.264 (CRF 21, ≤ 3 Mbit/s, yuv420p) → `Video.mp4`, «size» MB |
| Render time | «e.g. 54 min on an RTX 3060» |

Why an image sequence? If a render crashes, the finished frames are kept, and the final file size
can be controlled to meet the 25 MB limit.

## 6. Incremental development
| Version | What changed | Files |
|---|---|---|
| Storyboard / previz | shots planned and checked in a Blender animatic from the same shot data | `images/storyboard.png` |
| **V1** | raw import, then first draft: one orbit camera, constant-speed crank, no easing | `Unreal_Project_Output_V1/` |
| **V2** | material/texture/pivot fixes, studio lighting, fog, post-processing, preview render | `Unreal_Project_Output_V2/` |
| **V3** | final 6-shot sequence: anticipation, flashes, exploded view, light cues, title, lens animation | `Unreal_Project_Output_V3/`, `Video.mp4` |

## 7. Critical reflection
**What worked.** Driving the mechanism from one crank-angle curve kept every part consistent. When I
changed the speed profile, the pistons, rods, cams and combustion flashes all followed automatically.
Planning the shots as a previz first found framing problems (the exploded view was too small, and the
timing-drive close-up was too tight) before any Unreal render time was spent.

**Limitations.**
1. The keys are *baked*, so retiming the mechanism means re-baking; hand-editing tens of thousands of keys is not practical.
2. The combustion flashes are point lights, not real fire or heat.
3. The rods pass through the crank pins for a few frames as the engine explodes; a real strip-down would remove the rod caps first.
4. Lumen can leave slight noise in the dark fog.

**Alternatives I considered.**
* A **Blueprint- or Control Rig-driven engine**, where Sequencer keys only the crank angle and the
  rig computes the pistons live. This is more flexible, but Construction-Script-driven motion does
  not appear in Movie Render Queue renders without extra Tick logic.
* **Niagara** sparks/flame in the chambers.
* **Alembic/USD** instead of FBX.
* The **Path Tracer** for reference-quality frames. It is much slower and adds fog noise.

**Next time** I would build the Control Rig version, add Niagara combustion and an exhaust heat-glow
material driven by a Material Parameter Collection track, and record sound to sync with the firing
order.

## 8. Tools, sources and acknowledgements
Blender 5.2 LTS · Unreal Engine «5.8.x» (Sequencer, Cine Camera, Lumen, Movie Render Queue) ·
ffmpeg · GitHub Desktop. All textures were generated procedurally (no third-party assets).
The modelling and Unreal set-up scripts were developed with AI assistance (Anthropic's Claude) and
then run, checked and adjusted by me. «Keep and adapt this line to your course's AI policy.»
References: Epic Games, *Unreal Engine Python API* and *Movie Render Queue* documentation; the
crank-slider relation is standard engineering kinematics.
