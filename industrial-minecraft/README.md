# Industrial Minecraft for Factorio

An early-game overhaul for Factorio 2.1 that swaps burner drills and boilers for the opening hours of an
IndustrialCraft 2 / Mekanism modpack: punch ore, build a furnace, then electrify everything.
Works with or without Space Age.

## How the early game plays

Progress is a chain of trigger technologies, like working through a quest book:

| Step | You do | You unlock |
| --- | --- | --- |
| 1 | Smelt 10 iron plates | **Iron pickaxe** – double hand-mining speed |
| 2 | Craft a **Machine casing** | **Burner generator** – burns any fuel, no water, 400 kW |
| 3 | Place a generator | **Macerator** – 1 ore → 2 dust → 2 plates; stone → sand → glass; coal → coal dust (hotter fuel) |
| 4 | Macerate 20 iron dust | **Basic electric furnace** |
| 5 | Craft 10 circuits | **Quarry** – mines every ore within 12 tiles (25×25) |
| 6 | Smelt 5 glass | **Basic solar panel** (40 kW) and **BatBox** (1 MJ) |
| 7 | Red science | **Wind turbine** (0–40 kW, follows the wind) and **Geothermal power** (lava pump + 600 kW generator) |
| 8 | Green science | **Ore washer** – 1 ore + water → 3 clumps → 3 dust → 3 plates |

The burner mining drill is gone. The vanilla electric mining drill, steam power and everything after them are untouched.

## Mid and late game tiers

**Mekanism-style factories.** Macerators, electric furnaces and ore washers upgrade in place through four tiers, coloured like
Mekanism's. Each is crafted from the tier below plus an alloy and two control circuits of its tier. Alloys and control
circuits are made in the **Metallurgic infuser**.

| Tier | Speed | Module slots | Alloy | Science |
| --- | --- | --- | --- | --- |
| Basic | 3× | 2 | Infused (iron plate + copper dust) | red, green |
| Advanced | 5× | 3 | Infused | red, green |
| Elite | 7× | 4 | Reinforced (infused + plastic) | + blue |
| Ultimate | 9× | 6 | Atomic (reinforced + obsidian) | + blue |

**Mekanism-style ore processing.** Each step adds a machine in front of the previous chain.

| Yield | Chain | Science |
| --- | --- | --- |
| 2× | macerate → smelt | trigger |
| 3× | wash → macerate → smelt | green |
| 4× | inject (sulfuric acid) → wash → macerate → smelt | blue |
| 5× | dissolve (acid) → crystallize → inject → wash → macerate → smelt | purple |

**Powah-style power.** The **Energizing orb** makes crystals, and each crystal contains the one before it. The orb takes
nothing from the grid: **energizing rods** within 4 tiles draw power and beam it in, and the orb uses its six strongest.
Crystals cost 4, 20, 60, 200 and 800 MJ, so six starter rods (1.5 MW) make energized steel in under three seconds but
need nine minutes for a Nitro crystal.

| Rod | Starter | Hardened | Blazing | Niotic | Spirited | Nitro |
| --- | --- | --- | --- | --- | --- | --- |
| Power | 250 kW | 500 kW | 1 MW | 2 MW | 4 MW | 8 MW |

Two crystals and a basic capacitor make a tier capacitor. Every tier of machine is crafted from the tier below, two
capacitors and a component: dielectric rods for cells, photoelectric panes for solar, a dielectric casing for
furnators and thermoelectric plates for magmators.

| Tier | Crystal | Energy cell | Solar panel | Furnator | Magmator |
| --- | --- | --- | --- | --- | --- |
| Starter | – | BatBox 1 MJ | 40 kW | 400 kW, 75% | 600 kW |
| Hardened | Energized steel | 5 MJ | 120 kW | 800 kW, 80% | 1 MW |
| Blazing | obsidian + coal dust | 15 MJ | 360 kW | 1.5 MW, 85% | 1.8 MW |
| Niotic | + plastic | 40 MJ | 1.08 MW | 3 MW, 90% | 3.2 MW |
| Spirited | + battery | 100 MJ | 3.24 MW | 5 MW, 95% | 5 MW |
| Nitro | + processing unit | 250 MJ | 9.72 MW | 8 MW, 100% | 7.2 MW |

Magmators get more energy from each unit of lava as they tier up (1.25× to 3×), since vents are the limiting resource.
The **Compact reactor** burns uranium fuel cells straight into 30 MW with no heat pipes or turbines, at the cost of
the vanilla reactor's neighbour bonus.

## Mystical Agriculture, Flux Networks and storage

**Storage network.** The Refined Storage-style item network is now its own mod, [Refined Storage Factorio](../refined-storage-factorio/), in the same repository. With both installed its recipes use this mod's glass, machine casings and metallurgic infuser, and saves from 0.18 and earlier keep their networks and items.

**Essence farming (Mystical Agriculture).** An **Essence farm** turns one seed and 100 water into 16 essence in a
minute. Planting uses up the seed, and 4 essence make a new one, so a farm nets 12 essence a minute. Inferium essence
refines 4:1 up through prudentium, tertium, imperium and supremium. A resource seed is infused once from inferium
seeds, 8 essence of its tier and 20 of the resource; after that the crop pays for its own seeds.

| Crop | Stone, wood | Coal, copper | Iron | Sulfur | Uranium |
| --- | --- | --- | --- | --- | --- |
| Tier | Inferium | Prudentium | Tertium | Imperium | Supremium |

Eight essence become eight of the resource (16 wood, 2 uranium ore). A farm is about 0.2 ore a second: slow, but it
never runs out, and farms take speed and productivity modules.

**Wireless power (Flux Networks).** A **Flux plug** takes surplus power off the electric network it stands in and a
**Flux point** supplies it to the network it stands in, 20 MW each, on any surface. Each **Flux storage** adds 500 MJ
of buffer. Plugs and points behave like accumulators: plugs only take power nobody else wants, and points only supply
when the local generators fall short. There is one flux network per force.

## Design notes

- **Productivity compounds.** Every ore stage allows productivity, and every ore machine above the starter macerator
  takes modules, so a fully moduled 5× chain yields far more than five plates per ore.
- **The top tiers are a power fantasy on purpose.** A Nitro solar panel makes over 160 times a vanilla panel in the
  same footprint; the cost is the nested crystal chain and the megawatts the orb burns making them.

- **Quarry vs. drills.** A quarry outputs 1 ore/s from a 625-tile area and needs 350 kW. Twenty-five electric drills on
  the same area produce over ten times as much. The quarry wins on convenience, not throughput, and hands you mixed ores
  to sort.
- **Generator vs. steam.** No water and no boiler, but only 75% efficient and 400 kW. Steam stays the better bulk option.
- **Macerator.** It is a furnace-type machine: drop ore in and it picks the recipe, like a Minecraft machine.
- **Lava vents** are a new infinite resource on Nauvis (a couple are guaranteed near spawn). One vent at 100% yields
  10 lava/s = 400 kW. Vents weaken to 50% but never run dry. Lava can be barrelled.
- **Wind** drifts between 15% and 100% for all turbines at once; a turbine shows the current wind as its status.

## Settings

- Quarry radius (startup, default 12)
- Remove the burner mining drill (startup, default on)
- Lava vents near the starting area (startup, default on)
- Show quarry frame and arm (runtime, default on)

## Graphics

- **Rendered from 3D models:** the Mekanism machines (crushers, smelters, infuser, ore washer, injection and
  dissolution chambers, crystallizer), the essence farm, Powah's energizing orb
  and rods. Each is a procedural Blender model with weathered materials, rendered at Factorio's camera angle as a
  32-frame loop. Separate layers
  hold the parts that take the tier or machine colour, and the machine's own light: lamps, screens, status lights
  and hot parts, with the light they throw on the rest of the model. That layer fades in while the machine works.
- **Recoloured base-game shapes:** generators, energy cells, solar panels, the quarry, lava pump and reactor keep
  the base building's shape, split into a material body and a tinted accent layer. Powah accents glow at night.
- **Hand-drawn:** the wind turbine, flux blocks and item icons.

![The rendered machines, working](docs/animations.gif)
![Crusher and furnace, working, by day and night](docs/machines-day-night.png)
![Crusher and smelter tiers](docs/mekanism-tiers.png)
![Ore processing chain](docs/ore-chain.png)
![Storage network (now its own mod) and essence farms](docs/storage-and-farms.png)
![Powah tiers at night](docs/powah-night.png)

## Development

The art is generated by scripts in `tools/`:

- `render_machines.py`: builds each machine as a 3D model in Blender, renders it and packs the sprite sheets (needs
  Blender 5; under a minute per animated machine on a GPU, about five minutes on a CPU). It renders on the GPU when
  Blender can see one, and prints the device it picked to `blender.log` in the frames directory. Distribution
  packages such as Ubuntu's `blender` ship without the GPU kernels, so unpack an official build from blender.org
  into `~/.local/opt/` (the script picks up `~/.local/opt/blender-*/blender` by itself) or point `IMF_BLENDER` at
  one; otherwise it falls back to `blender` on the path. Run it with machine names to re-render
  only those, or with `--preview` for a quick contact sheet of single frames, idle and working.
  Each model is also saved to `models/<name>.blend` so it can be opened and inspected in Blender. The script is the
  source of truth: to change a machine, edit its `build_...` function (they share primitives such as `box`,
  `rod`, `pipe` and a detail kit: `bolts`, `plates`, `motor`, `gauge`, `louvres`, `tank`, `wheel`, `fan`, `valve`, `drum`, `beacon`, `sign`) and re-run; changes made only in a `.blend` are overwritten.
- `make_gifs.py`: animated GIFs of the rendered machines as the game layers them while working, for reviewing
  motion outside the game. Writes `docs/animations.gif` (all machines) and `docs/animations/<name>.gif` (one each,
  double size, not kept in git).
- `flyby.py`: lays all the models out as a small factory at dusk and flies a camera through it; writes
  `docs/flyby.gif` and `docs/flyby.mp4` (about ten minutes on a GPU, not kept in git).
- `reskin.py`: body and accent sheets derived from the base game's sprites (needs a Factorio install).
- `draw_entities.py` and `generate_graphics.py`: the hand-drawn sprites and icons.

`python3 tools/build.py` writes a release zip to `dist/`.
