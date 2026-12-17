# Refined Storage Factorio

A Refined Storage-style item network for Factorio 2.1: a controller, disk drives and storage disks that give the
network its room, interfaces that all open the same store, importers and exporters that move items in and out of
machines, logistic robot and rocket silo support, and planetary and quantum links that share a store across a planet
or across every planet and platform.

It works on its own, and with [Industrial Minecraft for Factorio](../industrial-minecraft/), which it was part of up
to Industrial Minecraft 0.18.

## Setting up a network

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

![Controller, disk drive, interfaces, importer and exporters](../industrial-minecraft/docs/storage-and-farms.png)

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

What the links cost, and which research unlocks them, is set by the **Link difficulty** startup setting:

| Difficulty | Planetary link | Quantum link |
| --- | --- | --- |
| Easy | Refined storage 1: 2 basic processors, 4 quartz enriched iron, 10 copper cable (5 s) | Refined storage 1: 2 advanced processors, 4 quartz enriched iron, 5 advanced circuits (10 s) |
| Default | Refined storage 1: 10 advanced processors, 40 quartz enriched iron, 20 advanced circuits, 20 steel (30 s) | Refined storage 3: 25 advanced processors, 100 quartz enriched iron, 25 processing units, 50 advanced circuits (60 s) |
| Hard | Refined storage 2: 40 advanced processors, 150 quartz enriched iron, 50 advanced circuits, 100 steel (120 s) | Refined storage 4: 100 advanced processors, 400 quartz enriched iron, 100 processing units, 200 advanced circuits (240 s) |

Easy is what the links cost in Industrial Minecraft 0.18.

| Disk | 1k | 4k | 16k | 64k | 256k | 1024k | 4096k | 16384k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Items | 1,000 | 4,000 | 16,000 | 64,000 | 256,000 | 1,024,000 | 4,096,000 | 16,384,000 |
| Power | 5 kW | 10 kW | 20 kW | 40 kW | 80 kW | 160 kW | 320 kW | 640 kW |
| Science | red, green | red, green | + blue | + blue | + purple | + purple | + yellow | + yellow |

Capacity is counted in items whatever their stack size, and there is no upper limit: add more disks and drives. The store holds up to 1,000 different kinds of item. The controller draws 100 kW plus 20 kW per interface and the power of each disk in range: each tier holds four times as much as the one below for twice the power. Without a
powered controller in range an interface shows nothing, but the items stay in the network until one comes back.

## Components and recipes

The network's parts are made from quartz enriched iron and basic and advanced processors.

| | On its own | With Industrial Minecraft |
| --- | --- | --- |
| Quartz enriched iron (4) | 3 iron plates and 1 stone, by hand or in an assembler, as in Refined Storage (3 iron and 1 nether quartz) | 3 iron plates and 1 glass in the metallurgic infuser |
| Glass in processors, disks, the controller and the request monitor | plastic bars | glass |
| Controller casing | 8 steel plates | 4 machine casings |
| Refined storage 1 research needs | Advanced circuit | Advanced circuit and Factories 1 |

## Coming from Industrial Minecraft 0.18 or earlier

The buildings, items and technologies keep their names (`imf-…`), so a save that used the storage network keeps
it. Install this mod next to Industrial Minecraft 0.19 or later and load the save: Industrial Minecraft hands its
network over and every store keeps its items. Loading such a save without this mod removes the storage buildings
and what they hold.

## Development

The sprites are rendered from Blender models by the tools in the `industrial-minecraft` folder of this repository
(`tools/render_machines.py`, `tools/draw_entities.py`, `tools/generate_graphics.py`), which write the storage
machines' sprites and icons into this folder. `python3 tools/build.py` packages the mod as
`dist/refined-storage-factorio_<version>.zip`.
