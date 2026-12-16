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

## Refined Storage, Mystical Agriculture and Flux Networks

**Storage network (Refined Storage).** To set one up:

1. Place a **Storage controller** and give it power. Everything below must be within 40 tiles of it.
2. Place a **Disk drive**, open it like a chest and put **storage disks** inside (up to 8). The disks set how many
   items the network holds; with no disks the network is online but holds nothing.
3. Place a **Storage interface** and open it: that is the network's inventory, shown as one button per kind of
   item with its total count, in the game's own item order or largest first (the Sort switch). Click an item to take a stack (right-click for half, shift-click to send a stack to
   your inventory, control-click to send all that fits) and click with an item in hand to store it. Your own inventory is shown beside it: click an item there to store a
   stack, control-click to store all of it. The **Chest**
   button shows a plain chest view beside your inventory. Every interface on the surface
   opens the same inventory, and inserters can use an interface like a chest.
4. Optional automation. Both are rotated to face a machine or chest, need power (30 kW each) and have the same
   controls as an inserter: five filter slots with whitelist or blacklist, and circuit or logistic conditions. A
   "More filters" panel beside the window adds ten more filter slots. To set filters from a recipe, shift + right-click
   the machine and shift + left-click the exporter (ingredients) or importer (products), as with a requester chest.
   - **Storage importer**: pulls the output of what it faces into the network. With no filter it imports everything.
   - **Storage exporter**: pushes the filtered items from the network into what it faces. It needs a filter. Machines
     are kept supplied for two crafts; chests are filled until full, so cap a chest with a circuit condition.

5. Optional robots. Place a **Logistic storage interface** inside a roboport's logistic area and within range of the
   controller. Robots treat it as a storage chest: what they drop off goes into the network, and when a requester
   chest or a player asks for something the robots cannot find elsewhere, the network puts it there for them to
   collect. It supplies construction robots the same way: items for ghosts, tile ghosts, upgrades and module
   requests inside the roboports' construction area. It also feeds rocket silos that request items for space
   platforms: a silo only takes on a platform's request once robots can reach a full rocket of the items, so
   while a silo has a rocket ready the interface offers up to a rocket's worth of each item the platform above
   is short of. A new platform waiting above the planet for its starter pack gets one the same way.

To move more, fit **Storage speed upgrades**: open an importer or exporter and click one of its four speed slots
with the card in hand, or ctrl+click the importer or exporter to fit as many as it has room for (from your hand, or from
your inventory when your hand is empty); ctrl+right-click takes them all back out. Each card doubles what it moves, from
24 items a second up to 384, and adds to the controller's power draw. Blueprints, copy and paste, and shift-click
settings paste carry the number of cards: a port built or pasted onto takes the cards it lacks from its own network's
store, showing "waiting for speed upgrades" until there are enough, and a paste with fewer cards gives the extra back.

When several exporters want the same item and there is not enough, it is split evenly between them.

A **Request monitor** within range of the controller shows what the exporters ask for that storage has none of,
with the number of exporters waiting on each item. Hover it for a count, open it for the list. It also outputs the
list on the circuit network, one signal per missing item with the number of exporters as its value, so you can
light a lamp or start production when something runs out.

When the network is full nothing is lost: importers stop and the items stay where they are.

![Controller, disk drive, interfaces, importer and exporters](docs/storage-and-farms.png)

Hover a controller, interface, disk drive, importer or exporter to see why it is not working (no power, out of
range, no disks, network full, nothing in front, no items chosen). Opening a disk drive shows a storage report: what
its disks provide and how full the network is.

To reach further, open the controller and put **Storage range upgrades** in its first four slots. Each one extends
that controller's range by 16 tiles, up to 104 tiles.

On its own a controller keeps a store of its own, reached only by the devices in its range. Its fifth slot, the link
slot, takes one link that joins it to a bigger store:

- **Planetary link**: shares one store with every planetary-linked controller on the same planet. The controller
  draws 20 kW more.
- **Quantum link**: shares one store with every quantum-linked controller on any planet or space platform. The
  controller draws 50 kW more.

Linked controllers pool their items and the room of all their disks. Items follow the links:

- A controller that joins a store brings its own store's items with it.
- When the last controller using a store leaves it (takes its link out, or swaps planetary for quantum or back), the
  store's items go with that controller into the store it uses now. While other controllers still use the store, the
  items stay with them.
- A store whose controllers have all been removed is taken in by a powered controller on the same surface (for the
  quantum store, on any surface).

Both links are unlocked by Refined storage 1 for now.

| Disk | 1k | 4k | 16k | 64k | 256k | 1024k | 4096k | 16384k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Items | 1,000 | 4,000 | 16,000 | 64,000 | 256,000 | 1,024,000 | 4,096,000 | 16,384,000 |
| Power | 5 kW | 10 kW | 20 kW | 40 kW | 80 kW | 160 kW | 320 kW | 640 kW |
| Science | red, green | red, green | + blue | + blue | + purple | + purple | + yellow | + yellow |

Capacity is counted in items whatever their stack size, and there is no upper limit: add more disks and drives. The store holds up to 1,000 different kinds of item. The controller draws 100 kW plus 20 kW per interface and the power of each disk in range: each tier holds four times as much as the one below for twice the power. Without a
powered controller in range an interface shows nothing, but the items stay in the network until one comes back.
Components are quartz enriched iron (infuser) and processors.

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
  dissolution chambers, crystallizer), the essence farm, the storage network buildings, and Powah's energizing orb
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
![Storage network and essence farms](docs/storage-and-farms.png)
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
