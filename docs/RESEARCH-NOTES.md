# Research notes — PyLabRobot 1.0.0b1 and primer3, as actually installed

Raw dump from the planning session on 2026-12-18. Everything here was either read out of
the installed source at
`d:\04. Hoobies & Passions\27. PCR Agent Lab\.venv\Lib\site-packages\pylabrobot`
or produced by running it in that venv. Lines marked **UNVERIFIED** were read but never
executed. Not polished. Where this file and `OVERVIEW.md` disagree, this file is the
measured one.

Environment, confirmed by running:

```
python 3.10.9 (Anaconda build, MSC v.1916 64-bit)
pylabrobot 1.0.0b1
primer3     2.4.0
numpy       2.2.6
matplotlib  3.10.9
pytest      9.2.0
websockets  16.1.1
scipy       MISSING
sklearn     MISSING
pytest-asyncio  not importable in the probes
git         "fatal: not a git repository" — project is not a repo yet
```

The missing scipy/sklearn matters: the Gaussian-process baseline has to be pure numpy
(`numpy.linalg.cholesky`, `math.erf` for the normal CDF, grid search for hyperparameters).

---

## Hamilton STAR deck and labware

Package layout note: much of 1.0.0b1 has moved under `pylabrobot.legacy.*`. The old
top-level modules (`pylabrobot.liquid_handling`, `pylabrobot.sealing`,
`pylabrobot.thermocycling`) are shims that emit a `DeprecationWarning` and re-export from
`pylabrobot.legacy.*`. Import from `legacy` directly to keep the warnings out.

The *new* STAR integration is NOT legacy — it lives at `pylabrobot/hamilton/star/`.

Working import set, all confirmed by running:

```python
from pylabrobot.hamilton.star.device import STARlet, STARDevice, STAR, STARPlus
from pylabrobot.hamilton import STARDriver, STARSimulationDriver   # also re-exported here
from pylabrobot.legacy.liquid_handling import LiquidHandler
from pylabrobot.legacy.liquid_handling.backends.chatterbox import LiquidHandlerChatterboxBackend
from pylabrobot.resources import set_volume_tracking
from pylabrobot.resources.coordinate import Coordinate
from pylabrobot.resources.resource import Resource
from pylabrobot.resources.resource_holder import ResourceHolder
from pylabrobot.resources.plate import Plate
from pylabrobot.resources.hamilton import (
    STARLetDeck, TIP_CAR_480_A00, PLT_CAR_L5AC_A00,
    Trough_CAR_4R200_A00, hamilton_1_trough_200mL_Vb,
    hamilton_96_tiprack_300uL_filter, hamilton_96_tiprack_1000uL,
    hamilton_96_tiprack_1000uL_filter, hamilton_96_tiprack_10uL_NTR,
    hamilton_96_tiprack_50uL_NTR, hamilton_96_tiprack_300uL_NTR,
    hamilton_mfx_carrier_L5_base, hamilton_mfx_resourceholder_ntr,
    hamilton_mfx_tiprackholder_standard, hamilton_tip_carrier_L5_ntr_a00,
)
from pylabrobot.resources.biorad import biorad_96_wellplate_200uL_Vb
from pylabrobot.resources.corning import cor_96_wellplate_360uL_Fb
from pylabrobot.visualizer3D.facility import Facility
from pylabrobot.visualizer3D.server import Viewer3D
```

### STARlet factory

```python
def STARlet(
    deck: Optional[HamiltonSTARDeck] = None,
    simulation: bool = False,
    declared_configuration_json: Optional[str] = None,
    driver: Optional[STARDriver] = None,
    name: str = "STARlet",
    size_x: float = STARLET_SIZE_X,
    size_y: float = MANUAL_SIZE_Y,
    size_z: float = SIZE_Z,
    extension_housing: bool = True,
    left_side_panel_installed: bool = False,
) -> STARDevice
```

`simulation=True` picks `STARSimulationDriver` and a recorded configuration
(`RECORDING_STARLET`), so no hardware is touched. If `deck is None` it builds
`STARLetDeck(name=f"{name}_deck")`.

`STARDevice(Resource)` accessors, all `Optional`, all built only if the (simulated) device
says it is fitted — the package's own rule is "nothing exists until the device says it is
fitted": `left_side_panel`, `left_extension_housing`, `left_x_arm`, `right_x_arm`,
`x_arm`, `pipettes`, `front_cover`, `head96`, `head384`, `iswap`, `core_grippers`,
`autoload`. Plus `async def setup(..., skip_iswap: bool = False)` and `async def stop()`.

Confirmed by running: `STARlet(simulation=True)` then `star.children` gives
`['STARlet_deck', 'STARlet_left_extension_housing']` — the deck IS a child of the device,
so device + deck + labware is one coordinate tree.

`hamilton/star/design.md` is worth reading: it documents the layers
(`device.py` / `driver/master.py` / `driver/features/` / `driver/simulator.py` /
`resource_model/` / `recordings/`) and 20-odd numbered patterns the integration follows.

### Deck assignment

```python
HamiltonSTARDeck.assign_child_resource(
    resource, location=None, reassign=False,
    track=None, rails=None, replace=False, ignore_collision=False)
```

`rails` or `track` or `location`, not more than one of rails/track. The shipped demo uses
both `rails=` and `track=` on different carriers — **UNVERIFIED** what the difference is
(suspect `track` is the newer name and `rails` the legacy alias; `rails=1/7/13` worked in
my probes).

Carriers take labware by index: `tip_carrier[0] = hamilton_96_tiprack_300uL_filter(name=...)`.

- `Trough_CAR_4R200_A00` — 4 slots. Took two troughs fine at `rails=7`.
- `PLT_CAR_L5AC_A00` — 5 slots. `pc[0] = plate`; the slot resource is addressable as
  `pc[0]` and is named `plate_carrier-0` (that is what `plate.parent.name` printed after
  the plate was moved back).
- `Trough_CAR_5R60_A00(name)` exists in `resources/hamilton/trough_carriers.py` — **measured
  2026-12-18: it has only 4 sites despite the name**, so it does not solve the fifth-trough
  problem (the guess was wrong). A second `Trough_CAR_4R200_A00` at `track=10` beside the first at
  `track=7` assigns cleanly; Phase 1 uses two carriers for six troughs.

### Labware that looked right for this project

- tips: `hamilton_96_tiprack_300uL_filter` (prints as 360 µL max, filter, 59.9 mm length,
  8 mm fitting depth) — works.
- troughs: `hamilton_1_trough_200mL_Vb`, also `hamilton_1_trough_120mL_Vb`,
  `hamilton_1_trough_60mL_Vb`. Returns a `Trough`, which **is** a `Container` and can be
  aspirated from directly (confirmed).
- PCR plate: `biorad_96_wellplate_200uL_Vb` from `pylabrobot.resources.biorad` — 96 items,
  127.76 × 85.48 × 16.06 mm. Used it; works.
  Other candidates seen but not used: `azenta_96_wellplate_200uL_Vb_4titudeframestar`,
  `greiner_96_wellplate_200uL_Vb`, `bioer_96_wellplate_2200uL_Vb`,
  `agenbio_96_wellplate_Ub_2200uL`.
- `cor_96_wellplate_360uL_Fb` is what the shipped demo uses.

### Tecan, for the record

`resources/tecan/` has `PCR_Plate_96_Well`, `PCR_Plate_96_Well_Lid`, `MP_3Pos_PCR`, tip
carriers, `Washstation_2Grid_Trough_DiTi`, `DiTi_Waste_station_6_Trough`. The DECISIONS
note about all 61 Tecan tip definitions having `diameter=None` was not re-tested — the
project has moved to Hamilton.

### The shipped worked example

`pylabrobot/visualizer3D/demo.py` — read in full; it is the best reference in the package.
Run with `python -m pylabrobot.visualizer3D.demo`. It builds a `Facility`, puts a
`STARlet(simulation=True)` on a bench `Resource`, loads five carriers (tip carrier at
`rails=1`, plate carriers at `track=7` and `track=13`, NTR carrier at `track=19`, MFX
carrier at `track=25`), then animates the X-arm and the iSWAP. Two details worth stealing:

- it overrides the deck's drawn height, because `deck.size_z` (900 mm) is the working
  envelope and not the physical extent:
  ```python
  DECK_HEIGHT = 334.7 + 140.0
  star.deck._size_z = DECK_HEIGHT
  star.deck._local_size_z = DECK_HEIGHT
  ```
- it sets `star.deck.access_bands` by hand (depths 465 / 393 / 321 mm for 4/8, 12, 16
  channels) because "no capability publishes it". Viewer-only cosmetics.

Its main() is the template for ours:

```python
logging.disable(logging.WARNING)
set_volume_tracking(True)
facility = build_facility()
star = star_of(facility)
await star.setup()
declare_channel_access(star)
viewer = Viewer3D(facility, name="demo.py")
await viewer.start()
await viewer.wait_for_browser()      # nothing moves before a page is drawing
await run(facility)
await asyncio.gather(sweep_arm(star), turn_the_arm(star), work_the_jaws(star))
```

---

## The iSWAP gripper

`star.iswap` → `Optional[iSWAP]`, class in
`pylabrobot/hamilton/star/driver/features/iswap.py`. Read the whole method list.

**There is no high-level "move this plate" on the iSWAP.** It is a joint-level API only.
The public async methods:

```
initialize(), initialize_gripper_drive(current_limit=None)
declare_front_limit()
make_space()
elbow_request_x_position() / elbow_move_to_x_position(...)
elbow_request_y_position() / elbow_move_to_y_position(y, ...)
elbow_request_z_position() / elbow_move_to_z_position(...) / elbow_move_to_safe_z_height(...)
elbow_drive_request_angle() / elbow_drive_rotate_to_angle(...)
wrist_drive_request_angle() / wrist_drive_rotate_to_angle(...)
rotate_to_angles(elbow_absolute_angle=..., gripper_absolute_angle=...)
gripper_request_width() / gripper_move_to_jaw_position(mm)
gripper_open() / gripper_close()
gripper_close_with_force_sensed_width_window(...) / gripper_probe_for_object(...)
gripper_request_counters() / gripper_request_latest_force_applied()
request_plate_gripped() -> bool
request_joint_state() / request_pose() / request_is_parked(tolerance_increments=2)
park(traverse_height=None)
recover_gripper_drive(...)
request_firmware_version(), discover()
elbow_request_x_offset(), elbow_drive_request_positions(), wrist_drive_request_positions(),
elbow_request_y_stops(), request_link_1_length(), request_tool_center_point_xy_length(),
elbow_request_predefined_z_positions(), gripper_drive_request_widths()
```

Plus `iswap.configuration` (an `iSWAPConfiguration` dataclass) with unit conversions:
`gripper_increments_to_mm`, `gripper_mm_to_increments`, `gripper_range_increments`,
`elbow_z_range`, `elbow_y_max`, `elbow_drive_swept_radius`, `y_increments_to_mm`,
`z_increments_to_mm`, `wrist_deg_to_increments`, and a pile of `*_speed_default` /
`*_acceleration_default` properties. Supporting dataclasses: `CartesianPose`, `iSWAPAxis`,
`iSWAPPose`, `iSWAPYPositions`, `iSWAPZPositions`, `iSWAPElbowPositions`,
`iSWAPWristPositions`, `iSWAPGripperPositions`.

How the demo drives it (the pattern to copy):

```python
iswap = star.iswap
await iswap.make_space()                      # clears channels/head out of the way, once
parked = await iswap.elbow_request_y_position()
await iswap.elbow_move_to_y_position(parked - 200.0)   # ROOM_TO_TURN; needs link-1's length
await iswap.rotate_to_angles(elbow_absolute_angle="front", gripper_absolute_angle="front")
# elbow_absolute_angle takes the strings "front" / "left" / "right"
c = iswap.configuration
closed, opened = (c.gripper_increments_to_mm(e) for e in c.gripper_range_increments)
await iswap.gripper_move_to_jaw_position(opened)
```

The demo wraps every pose in `try/except ValueError` because the reachability guards
genuinely refuse poses ("the arm may not go to left: ..."). Convention: guards raise
`ValueError` for an out-of-range value and `RuntimeError` for a precondition not yet read;
never `assert`.

**Measured 2026-12-18:** `gripper_open()` / `gripper_close()` take no arguments and are
accepted from the parked pose; `make_space()`, `rotate_to_angles(...)` and `park()` return without
raising in simulation. Note `gripper_close()` shuts all the way, as if nothing were there — to
hold a plate use `gripper_close_with_force_sensed_width_window(width=...)`, which stops on what it
meets.

### The iSWAP can travel — reach and aim (measured 2026-12-18)

- `elbow_move_to_safe_z_height()`, `elbow_move_to_x_position(x)`, `elbow_move_to_y_position(y)`
  and `elbow_move_to_z_position(z)` all run in simulation; `request_pose()` returns an `iSWAPPose`
  with `elbow_joint_location`, `wrist_joint_location`, `gripper_center_location`,
  `gripper_deck_orientation` and `joints`.
- **Reach.** Elbow x 62.2–767.4 mm, enforced: `ValueError: x must be between 62.2 and 767.4 mm
  for the elbow`. Elbow z 11–299 mm (`configuration.elbow_z_range`). Facing front, elbow y ≤ 150 mm
  is refused (the wrist would pass the front of the deck); y 400 and 600 worked.
- **The position commands place the elbow, not the fingers.** After
  `rotate_to_angles(elbow_absolute_angle="front", gripper_absolute_angle="front")` the finger
  centre is at elbow + **(0, −275.5, −13.0) mm**, facing −90°. Elbow sent to *target − offset* put
  the fingers on the plate's centre within 0.02 mm. Rotate first: the offset depends on the angles.
- **Deck frame.** `STARLetDeck` is 1005 × 653.5 mm, 32 rails; `deck.rails_to_location(r).x` =
  100.0 (rail 1), 370.0 (13), 505.0 (19), 662.5 (26), 752.5 (30). Deck locations are relative to a
  deck origin at about (116.2, 97.8, 80.5) in the arm's frame. The plate carrier on rail 13 spans
  absolute x 486.2–621.2.
- **Settled (twin Task 7, 2026-12-18) — two frames.** Every drive reading and command (elbow x/y/z,
  `request_pose()`, the channels' x/y/z) is in the **STAR's deck frame**; the driver's docstrings
  say so. Resources' `get_absolute_location()` is the **facility frame** = deck frame + the deck's
  absolute location (116.2, 97.8, 80.5). Measured: at every pose the drawn iSWAP pads sit at
  `request_pose().gripper_center_location` + that origin (X exact, Y +3.7 mm from the pads' own
  shape, Z = the pads' underside). The earlier "gripper model stands ~250 mm away" was this: grip
  points were absolute but sent as deck-frame commands. The twin (`src/twin/motion.py`, `Arm`)
  now converts; `test_drawn_gripper_is_at_the_fingers` holds it within 5 mm.
- **Not fixed on purpose: the fast `move_plate_to` in `src/lab/workcell.py`** still sends absolute
  grip points as deck-frame commands, so its (undrawn, instant) arm path is offset by the deck's
  origin; the plate's bookkeeping is right because `lh.move_plate` files it. Spec criterion 12
  keeps that function unchanged; fix it only with Sirio's say-so (its test
  `test_the_fingers_not_the_elbow_land_over_the_plate` compares in the same mixed frame).
- **The channels can be driven directly**, and the 3D view draws them where the drives say:
  `star.driver.pipettes.move_to_x_position(x)` (the whole arm, iSWAP included),
  `move_to_y_positions({ch: y})`, `move_stop_disc_to_z_positions({ch: z})`; Z range
  99.98–334.7 mm (`pipettes.configuration.z_range`). Channel 0 is the backmost. Liquid handling
  through `LiquidHandlerChatterboxBackend` still moves none of them: the twin drives them itself
  for the picture (`motion.channels_to`), and the volumes come from the liquid handler.

### The big finding about the gripper

`LiquidHandlerChatterboxBackend` does **not** drive `star.iswap`. It only prints. So
`lh.move_plate(...)` correctly re-parents the plate in the resource tree (which the viewer
does show) but the arm does not animate. `OVERVIEW.md` / `DECISIONS.md` say "the shipped
visualizer3D demo already animates it" — true, but the demo animates it *directly*, not
via any liquid-handling call. To get both, call `lh.move_plate` for the bookkeeping and
then drive `star.iswap` by hand for the animation.

There is also `legacy/liquid_handling/backends/hamilton/STAR_backend.py` with
`STARBackend` (line 640), `STAR` (line 14325), and `STARChatterboxBackend` (in
`STAR_chatterbox.py`, line 73) — a ~14,000-line legacy USB backend with its own
`iSWAPInformation` dataclass. Not pursued: it is the old STAR integration with a different
resource model from the new `STARDevice`, and it would not animate the new device either.
**UNVERIFIED** whether it could.

---

## Viewer3D

`pylabrobot/visualizer3D/server.py`. Two servers: static HTTP for the page, websocket for
the scene, its state and moves.

```python
def __init__(self,
    root: Resource,
    host: str = "127.0.0.1",
    fs_port: int = 1338,
    ws_port: int = 2122,
    open_browser: bool = True,
    name: str = "facility",
    models_root: Optional[str] = None,
    allowed_hosts: Iterable[str] = ())
```

```python
async def start(self) -> None
async def wait_for_browser(self, timeout: Optional[float] = None) -> None
async def stop(self) -> None
@property def url(self) -> str
```

- `root` can be **any** `Resource`, not just a deck. The demo passes a `Facility`.
- `start()` prints `viewer on <url>  (websocket <port>)` and opens a browser if
  `open_browser`. It walks up to `PORT_TRIES = 20` ports if one is taken. Websocket binds
  first, because the file server bakes its port into the page.
- Access control: a per-run token handed out only in the URL fragment (`#token=`), plus a
  `Host`/`Origin` hostname allowlist (`localhost`, the machine hostname, `<host>.local`,
  any IP literal).
- `wait_for_browser()` raises `RuntimeError` if the viewer was not started and
  `asyncio.TimeoutError` if nothing connects in time. The docstring is explicit: a
  simulated run takes milliseconds, so call this *before* the run.
- 3D models: it walks the whole package for `*.glb` and matches them by model name; a name
  found twice is logged as a clash and drawn as a box instead. Per DECISIONS, only the
  Hamilton STAR has a model.
- `Facility(name=..., size_x=..., size_y=..., size_z=...)` from
  `pylabrobot.visualizer3D.facility` — just a container resource. Confirmed constructible.

Confirmed by running: `Viewer3D(Facility(...), open_browser=False, name="probe")`
constructs and exposes `.url`. I never started a server or looked at a browser.

Other files in `visualizer3D/`: `scene.py` (`build_scene`, `collect_state`, `pack_state`,
`state_signature`, `all_names`, `legacy_size`, `STATE_DECIMALS`), `grids.py`,
`model_demo.py`, `facility.py`, `browser_tests.py`, `client_tests.py`, `server_tests.py`,
`scene_tests.py`, `static/`, `README.md`, `biome.json`.

---

## LiquidHandler and volume tracking

`pylabrobot/legacy/liquid_handling/liquid_handler.py`, `class LiquidHandler(Resource, Machine)`.
(`pylabrobot/liquid_handling/liquid_handler.py` does **not** exist.)

```python
def __init__(self,
    backend: LiquidHandlerBackend,
    deck: Deck,
    default_offset_head96: Optional[Coordinate] = None,
    name: Optional[str] = None,          # defaults to f"lh_{deck.name}"
    metadata: Optional[Mapping[str, Any]] = None)
```

Method list (async unless noted): `setup`, `pick_up_tips`, `drop_tips`, `return_tips`,
`discard_tips`, `move_tips`, `aspirate`, `dispense`, `transfer`, `use_tips`,
`pick_up_tips96`, `drop_tips96`, `return_tips96`, `discard_tips96`, `aspirate96`,
`dispense96`, `stamp`, `pick_up_resource`, `move_picked_up_resource`, `drop_resource`,
`move_resource`, `move_lid`, `move_plate`, `prepare_for_manual_channel_operation`,
`move_channel_x/y/z`, `probe_tip_presence_via_pickup`, `probe_tip_inventory`,
`consolidate_tip_inventory`.

Signatures needed here:

```python
async def pick_up_tips(self, tip_spots: List[TipSpot], use_channels=None, offsets=None, **kw)

async def drop_tips(self, tip_spots: Sequence[Union[TipSpot, Trash]], use_channels=None,
                    offsets=None, allow_nonzero_volume: bool = False, **kw)

async def aspirate(self, resources: Sequence[Container], vols: List[float],
                   use_channels=None, flow_rates=None, offsets=None, liquid_height=None,
                   blow_out_air_volume=None, spread: Literal["wide","tight","custom"]="wide",
                   mix=None, **kw)

async def dispense(self, resources, vols, use_channels=None, flow_rates=None, offsets=None,
                   liquid_height=None, blow_out_air_volume=None, spread="wide", mix=None, **kw)

async def move_plate(self, plate: Plate,
                     to: Union[ResourceStack, ResourceHolder, Resource, Coordinate],
                     intermediate_locations=None,
                     pickup_offset=Coordinate.zero(), destination_offset=Coordinate.zero(),
                     drop_direction=GripDirection.FRONT, pickup_direction=GripDirection.FRONT,
                     pickup_distance_from_top=13.2-3.33, **kw)
```

`LiquidHandlerChatterboxBackend(num_channels: int = 8)` from
`legacy/liquid_handling/backends/chatterbox.py`. Implements `pick_up_tips`, `drop_tips`,
`aspirate`, `dispense`, the four 96-head variants, `pick_up_resource`,
`move_picked_up_resource`, `drop_resource`, `request_tip_presence` — so `move_plate` works
through it. It prints a formatted table per operation and nothing else.

Other backends present: `opentrons_backend`, `opentrons_chatterbox`,
`opentrons_simulator`, `serializing_backend`, `hamilton/` (STAR, Vantage, Nimbus), `tecan/`.

Also exported from `pylabrobot.legacy.liquid_handling`: `Drop`, `DropTipRack`,
`MultiHeadAspirationPlate`, `MultiHeadDispensePlate`, `Pickup`, `PickupTipRack`,
`ResourceMove`, `SingleChannelAspiration`, `SingleChannelDispense`, `Strictness`,
`get_strictness`, `set_strictness`.

### Construction order — the thing that would have cost a day

`LiquidHandler.__init__` ends with
`super().assign_child_resource(deck, location=deck.location or Coordinate.zero())`,
which **re-parents the deck to the LiquidHandler**. Measured both orders:

```
order A: deck = star.deck; lh = LiquidHandler(deck=deck)
  star.children -> ['STARlet_left_extension_housing']      # deck is GONE from the STAR
  lh.children   -> ['STARlet_deck']

order B: deck = STARLetDeck(name="deckB"); lh = LiquidHandler(deck=deck); star = STARlet(deck=deck)
  star.children -> ['deckB', 'STARlet2_left_extension_housing']
  lh.children   -> []
  lh.deck       -> deckB, parent STARlet2
```

**Order B is the one to use:** the deck ends up under the STAR (so the facility → STAR →
deck → labware tree renders in 3D and absolute coordinates are right), and `lh.deck` still
points at it, which is all the LiquidHandler actually needs for addressing.

### `move_plate` destination must be inside the deck's subtree

Assigning the thermocycler to the *facility* and calling `lh.move_plate(plate, cycler)`
raises, from `drop_resource` → `destination.get_location_wrt(self.deck)`:

```
ValueError: Resources 'qpcr' is not in the subtree of 'deck'.
            This operation is not currently supported.
```

Fix that worked — dock the instrument on the deck:

```python
deck.assign_child_resource(cycler, location=Coordinate(900, 150, 100), ignore_collision=True)
```

After that, `await lh.move_plate(plate, cycler)` printed a `ResourcePickup` and a
`ResourceDrop` and gave `plate.parent.name == 'qpcr'` and
`[c.name for c in cycler.children] == ['pcr_plate']`. Moving it back to `pc[0]` gave
`plate.parent.name == 'plate_carrier-0'`. So `OVERVIEW.md`'s "docked at the deck edge" has
to mean a literal child of the deck, not of the facility.

Observed drop coordinates, for sanity: destination `Coordinate(x=910.0, y=160.0, z=200.0)`
onto the cycler (deck location 900,150,100 + child_location 10,10,100), and
`Coordinate(x=374.0, y=71.5, z=184.9)` back onto `plate_carrier-0`.
`pickup_distance_from_top` resolved to 9.87 for the BioRad plate.

### Itemised slicing — bitten by this

`tips["A1":"H1"]` (python slice of two strings) yields **7** spots, A1..G1, and then
`aspirate` fails with
`pylabrobot.resources.errors.NoTipError: Channel 7 does not have a tip`.
`tips["A1:H1"]` (one string, colon inside) yields **8**. Use the string form everywhere.

### Volume tracking

`from pylabrobot.resources import set_volume_tracking`; call `set_volume_tracking(True)`
before anything. `pylabrobot/resources/volume_tracker.py`:

```
set_volume(volume)                       set_liquids([(Liquid|None, volume), ...])
get_used_volume() -> float               get_free_volume() -> float
add_liquid(volume=...)                   remove_liquid(volume)
validate_add_liquid / validate_remove_liquid
get_liquids(top_volume) -> List[Tuple[Optional[Liquid], float]]
commit() / rollback() / serialize() / load_state() / register_callback()
is_disabled / disable() / enable()
module level: set_volume_tracking(enabled), does_volume_tracking(), no_volume_tracking()
```

There is **no** `.liquids` attribute (tried it; `AttributeError`). Use `get_liquids(vol)`.

Full pipetting round-trip, confirmed working end to end on the order-B workcell:

```python
mm = deck.get_resource("mastermix"); mm.tracker.set_liquids([(None, 100_000.0)])
await lh.setup()
await lh.pick_up_tips(deck.get_resource("tips_0")["A1:H1"])
await lh.aspirate([mm]*8, vols=[20.0]*8, use_channels=[0,1,2,3,4,5,6,7])
await lh.dispense(plate["A1:H1"], vols=[20.0]*8)
await lh.drop_tips(deck.get_resource("tips_0")["A1:H1"])
plate.get_item("A1").tracker.get_used_volume()  -> 20.0
plate.get_item("A1").tracker.get_liquids(20.0)  -> [(None, 20.0)]
```

**Consequence for `truth.py`:** the tracker carries a total volume and an anonymous liquid
stack. It does not carry per-component composition — there is no way to ask a well "how
much Mg is in you". So the project has to keep its own record of what is really in each
well (post-noise concentrations), with PyLabRobot tracking only the total volume. The
demo's `fill()` helper does `well.tracker.set_volume(volume)` directly, which is also how
to reset the plate between simulated runs.

---

## Thermocycler and sealer options

Both are under `pylabrobot/legacy/`. The top-level `pylabrobot.thermocycling` and
`pylabrobot.sealing` are deprecation shims containing nothing but an `__init__.py`.

### Thermocycler

```python
from pylabrobot.legacy.thermocycling import (
    Thermocycler, ThermocyclerBackend, ThermocyclerChatterboxBackend,
    OpentronsThermocyclerModuleV1, OpentronsThermocyclerModuleV2,
    OpentronsThermocyclerBackend, Step)
```

(`legacy/thermocycling/` also has `inheco/` and `thermo_fisher/` subpackages.)

`class Thermocycler(ResourceHolder, Machine)` — it **is** a resource holder, so a plate can
be dropped straight onto it by `move_plate`.

```python
def __init__(self, name: str, size_x: float, size_y: float, size_z: float,
             backend: ThermocyclerBackend, child_location: Coordinate,
             category: str = "thermocycler", model: Optional[str] = None)
```

Methods: `open_lid`, `close_lid`, `set_block_temperature(List[float])`,
`set_lid_temperature(List[float])`, `deactivate_block`, `deactivate_lid`,
`run_protocol(protocol, block_max_volume)`, `run_pcr_profile(...)`,
`get_block_current_temperature`, `get_block_target_temperature`,
`get_lid_current_temperature`, `get_lid_target_temperature`, `get_lid_open`,
`get_lid_status`, `get_block_status`, `get_hold_time`, `get_current_cycle_index`,
`get_total_cycle_count`, `get_current_step_index`, `get_total_step_count`,
`wait_for_block(timeout=600, tolerance=0.5)`, `wait_for_lid(timeout=1200, tolerance=0.5)`,
`is_profile_running`, `wait_for_profile_completion(poll_interval=60.0)`, `serialize`.

```python
async def run_pcr_profile(self,
    denaturation_temp: List[float], denaturation_time: float,
    annealing_temp:    List[float], annealing_time: float,
    extension_temp:    List[float], extension_time: float,
    num_cycles: int, block_max_volume: float,
    lid_temperature: List[float],
    pre_denaturation_temp=None, pre_denaturation_time=None,
    final_extension_temp=None, final_extension_time=None,
    storage_temp=None, storage_time=None, **kw)
```

**The temperature arguments are lists, one entry per block zone.** That maps exactly onto
the per-row gradient the design calls for: 8 zones, 8 annealing temperatures. This is the
single nicest fit between the design and the library.

`ThermocyclerChatterboxBackend(name="thermocycler_chatterbox", num_zones: int = 1)`.
The default `num_zones=1` makes the call fail:

```
ValueError: Expected 1 lid temperatures, got 8
```

With `num_zones=8`, a 35-cycle profile with
`annealing_temp=[50,53,56,59,62,65,68,71]` ran and printed every step of every repeat
("Step 2/3 (repeat 35/35): temperature(s) = 50.0, 53.0, ... 71.0°C, hold = 30.0s").
It **returns `None`** — confirming the DECISIONS note that the chatterbox backends log and
produce no results, so the result model is ours to write. It does keep a
`ThermocyclerState(num_zones=...)` dataclass internally and answers the getters off it.

`Step`, `Stage`, `Protocol` dataclasses in `legacy/thermocycling/standard.py`:
`Step(temperature: List[float], hold_seconds: float, rate: Optional[float] = None)`,
`Stage(steps: List[Step], repeats: int)`, `Protocol(stages: List[Stage])` with
`serialize()` / `deserialize()`. Plus `LidStatus` and `BlockStatus` enums, values
`IDLE` / `HOLDING_AT_TARGET`.

### Sealer

```python
from pylabrobot.legacy.sealing import Sealer, A4SBackend, a4s
from pylabrobot.legacy.sealing.backend import SealerBackend
```

`class Sealer(Machine)` — **NOT a ResourceHolder. It cannot hold a plate.**
Confirmed by running: `isinstance(sealer, ResourceHolder) == False`.
`def __init__(self, backend: SealerBackend)` — it does not even take a name or a size.
Methods: `seal(temperature: int, duration: float)`, `open()`, `close()`,
`set_temperature(float)`, `get_temperature() -> float`.

So a sealer needs a separate `ResourceHolder` dock on the deck for the plate to land on.

`SealerBackend` abstract methods to implement for a simulated one:
`setup`, `stop`, `seal(temperature, duration)`, `open`, `close`, `set_temperature`,
`get_temperature`. Seven. I wrote one in a probe and
`await s.setup(); await s.seal(temperature=170, duration=2.0)` worked.

The only real backend is Azenta's A4S roll heat sealer (`a4s(port) -> Sealer`),
222 × 500 × 276 mm per the datasheet comment in the source — useful numbers for sizing the
simulated one.

```python
ResourceHolder.__init__(name, size_x, size_y, size_z, rotation=None,
    category="resource_holder", model=None, child_location=Coordinate.zero(),
    preferred_pickup_location=None, metadata=None)
```

### No scheduler

Re-confirms DECISIONS: nothing resembling a workcell or scheduler module. The only
scheduling file is `legacy/liquid_handling/pipette_batch_scheduling.py`, which groups
pipetting steps inside one liquid handler.

---

## Real sealer and qPCR machine for a STARlet (researched 2026-12-19)

Three research subagents (iSWAP reach, sealer, qPCR) in parallel; Claude spot-checked the
figures marked ✓ against the source text. Confidence: high = maker's manual or datasheet,
medium = distributor / snippet / integrator, low = inferred. Scope (Sirio): beside the robot is
fine, as long as the STARlet's own iSWAP carries the plate there.

### Where the iSWAP can put a plate

- ✓ Hamilton Operator's Manual 627043_04 (2020) §7.15, iSWAP range "on a STAR 8/iSWAP":
  **X −206 to +1578 mm** ("at xmin 58 mm space between microplate and deck", "at xmax half plate
  on the deck"), **Y −185 to +605 mm**, Z 0 to +282 mm (new iSWAP; deck surface at Z 100, §2.3.4)
  → set-down height **−100 to +182 mm relative to the deck surface**. High, but for a STAR.
  Copy: gmc.vu.lt/images/GMKC/Bioinzinerijos_lab/Microlab_STAR_Line_Operators_Manual_.pdf
- ✓ Older User Manual 610766/02 p.35: loads "a plate stacker on the left side of the instrument
  outside the working area (with some restrictions, this can also be done on the right side)".
- STARlet: left limit the same (same arm start); right limit ≈ 1040 mm, i.e. only ~35 mm past the
  deck: **on a STARlet, "beside the robot" means the left side only**, a strip about 0–210 mm left
  of the deck's edge, nothing behind the deck. Inferred (low) from the STAR figures; ✓ PyLabRobot's
  recordings agree (grip centre X −213 … 1043 mm on the STARlet; the STARlet file is derived from
  a real STAR's).
- ✓ PyLabRobot models a **left extension housing** (265 × 779 × 855 mm at x = −265,
  `hamilton/star/device.py`, on by default): the space the arm reaches into on the left.
- No documented case found of an iSWAP loading a sealer or a qPCR machine standing beside a STAR
  or STARlet. ✓ The one real STARlet + qPCR product, Seegene STARlet-AIOS (2021), joins a STARlet
  to a CFX96 Dx with a **custom-built robotic arm and an elevator**, not the iSWAP
  (seegene.com press release; GenomeWeb).
- Not found: the deck surface's height above the bench; which point the manual's X/Y/Z refer to.

### Sealer

- **No heat sealer fits on the deck**: Hamilton gives 140 mm as the deck's labware height limit
  (medium, brochure snippet); heat sealers are 276–584 mm tall.
- **Azenta a4S** (4ti-0665): ✓ body 222 × 500 × 263 mm, 230 × 507 × 276 mm with bezel and feet
  (Azenta drawing TD-automated-roll-heat-sealer.pdf, high); 27 kg (medium); front shuttle
  ~165 mm out; plate ~75 mm above the bench (scaled, low); no compressed air; RS-232;
  ✓ PyLabRobot drivers `azenta/a4s.py` and `legacy/sealing/a4s.py`. No CAD (2D PDF only, "no
  reproduction"). No Hamilton integration found.
- **Thermo ALPS 5000**: 235 × 506 × 518 mm, 25 kg; shuttle 275 mm out, top 165.4 mm above the
  bench (datasheet drawing, high); PyLabRobot driver untested on hardware.
- **Hamilton Plate Sealer** (93005-01, *adhesive*, not heat): 580 × 124 × 128.5 mm, 6.6 kg;
  open-top plate nest; optically clear 50 µm seal 67765-01 rated for RT-qPCR; CAN/Ethernet/USB;
  works with STAR (Hamilton integrated-devices brochure 2024 pp. 28–29, high). Sits on the deck
  (QIAGEN layout drawing: back-left, partly over the left edge; medium). US only. No PyLabRobot
  driver.
- Others (PlateLoc, Ultraseal PRO, ALPS 3000) need compressed air or lack drawings.
- Seal settings for a clear seal on a 96 PCR plate: ~170–180 °C for 1.5–3 s (medium).

### qPCR machine

- **Bio-Rad CFX Opus 96**: 33 × 56 × 36 cm, 22 kg (Instrument Guide 10000119983, high);
  motorised retractable lid, plate set in from above, lid driven by an API; shown loaded by a
  Hudson SciClops arm. ✓ Gradient "across the **rows** of the block" (8 temperatures, one per
  row), span up to 24 °C, 30–100 °C (Bio-Rad support guide). 6 channels 450–730 nm; melt curve
  (HRM software optional); ramp 5 °C/s max; low-profile 0.2 mL plates incl. Hard-Shell HSP9601.
  Not published: the plate's height with the lid open, which way the lid retracts, which row is
  hottest. No CAD to download. No Hamilton integration found.
- CFX96 Touch: same row gradient, motorised lid; discontinued, support ends Dec 2026.
- Analytik Jena qTOWER³ auto: front drawer built for robots (112 mm travel, ±0.15 mm), but **no
  gradient** (high: absent from datasheet and manual).
- Thermo QuantStudio 7 Pro: robot drawer, but VeriFlex has 6 zones along the columns: cannot give
  8 row temperatures.
- Inheco ODTC (on-deck cycler): no optics, so no Cq or melt by itself.
- ✓ PyLabRobot 1.0.0b1 has **no qPCR driver** of any make.

**Layout chosen (Sirio, 2026-12-19; plan 2b):** Hamilton Plate Sealer on the deck's back-left;
CFX Opus 96 as a mock beside the robot on its left, on a lower shelf; every carry grips from the
left. Facing left the jaws close along Y (PyLabRobot's STAR backend: front/back grips take the
plate's X size, left/right its Y size). Simulator reach facing left: grip = elbow + (−275.5, 0,
−13); grip X down to −213 mm in the deck frame (~97 mm left of the chassis). Exact positions in
`src/lab/workcell.py`.

For the truth model: with a CFX Opus the protocol's 48–69 °C rows (21 °C span) fit the 24 °C
limit; the instrument computes the middle rows itself, so they may not be evenly spaced (to check).

---

## primer3 API and the numbers computed

`primer3 2.4.0`. Both snake_case and camelCase names exist
(`calc_tm` / `calcTm`, `calc_heterodimer` / `calcHeterodimer`, plus `calc_hairpin`,
`calc_homodimer`, `calc_end_stability`, and `*_tm` variants). Use snake_case.

```python
primer3.calc_tm(seq, mv_conc=50.0, dv_conc=1.5, dntp_conc=0.6, dna_conc=50.0,
                dmso_conc=0.0, dmso_fact=0.6, formamide_conc=0.0,
                annealing_temp_c=-10.0, max_nn_length=60,
                tm_method='santalucia', salt_corrections_method='santalucia') -> float

primer3.calc_heterodimer(seq1, seq2, mv_conc=50.0, dv_conc=1.5, dntp_conc=0.6,
                         dna_conc=50.0, temp_c=37.0, max_loop=30,
                         output_structure=False) -> ThermoResult
```

`ThermoResult` attributes: `dg`, `dh`, `ds`, `tm`, `structure_found`, `ascii_structure`,
`ascii_structure_lines`, `todict()`, `check_exc`.

- `mv_conc` = monovalent cation, mM. `dv_conc` = **divalent**, i.e. Mg²⁺, mM.
  `dntp_conc` mM. `dna_conc` nM.
- **`dg` is in cal/mol, not kcal/mol.** `-2683` means −2.68 kcal/mol. This will bite
  someone.
- `tm` on a heterodimer result is the melting temperature of the primer-primer duplex, and
  can be strongly negative (i.e. no dimer at any usable temperature).

Nice property worth exploiting: because Tm depends on `dna_conc`, passing the recipe's
primer concentration as `dna_conc` makes the agent's primer-concentration knob do real
physical work instead of being decoration.

### Project buffer convention used for every number below

`mv_conc=50.0` (mM KCl), `dntp_conc=0.2` (mM), `dna_conc=250.0` (nM), `dv_conc` = the Mg.

### Template and primers chosen

Template **pUC19** (ordinary 2686 bp cloning plasmid).

Clean pair — the M13 universal primers, which really do flank pUC19's MCS:

```
F  5'-GTAAAACGACGGCCAGT-3'   17 nt
R  5'-CAGGAAACAGCTATGAC-3'   17 nt
```

Dimer-prone pair — the same priming sites plus a GC-rich 3′ tail that is the reverse
complement of the other primer's tail, so the two pair over their last 8 bases:

```
F  5'-GTAAAACGACGGCCAGTGGCGCCTC-3'   25 nt
R  5'-CAGGAAACAGCTATGACGAGGCGCC-3'   25 nt
```

### Computed numbers (all actually run)

At 1.5 mM Mg, 250 nM primer:

| pair | Tm F | Tm R | limiting Tm | heterodimer ΔG (cal/mol) | dimer Tm |
|---|---|---|---|---|---|
| clean | 57.92 | 52.30 | **52.30** | **−2698.0** | **−35.66 °C** |
| dimer-prone | 72.70 | 70.25 | **70.25** | **−10507.1** | **+38.24 °C** |

Limiting Tm (= min of the two primers) vs Mg²⁺, at 250 nM primer:

| Mg²⁺ mM | 0.5 | 1.0 | 1.5 | 2.0 | 3.0 | 4.0 |
|---|---|---|---|---|---|---|
| clean | 50.02 | 51.48 | 52.30 | 52.89 | 53.72 | 54.32 |
| dimer-prone | 67.80 | 69.37 | 70.25 | 70.87 | 71.77 | 72.41 |

So **+4.30 °C across 0.5 → 4.0 mM Mg** for the clean pair. That is the measured physical
basis of the temperature × magnesium interaction the agent has to discover.

Limiting Tm vs primer concentration (clean pair, 1.5 mM Mg): 50.82 °C at 100 nM,
52.30 at 250 nM, 53.43 at 500 nM. Dimer pair: 69.19 / 70.25 / 71.05.

Hairpin and homodimer, at 1.5 mM Mg / 250 nM, cal/mol:

```
clean F  hairpin   0.0   homodimer -5529.6
clean R  hairpin   0.0   homodimer -3084.1
dimer F  hairpin -2198.5 homodimer -9694.8
dimer R  hairpin   0.0   homodimer -8556.4
```

(Not used by the plan — the truth model only uses the heterodimer — but recorded in case
homodimers are wanted later.)

### Tail search, for the record

Appended various GC tails to M13F, with the reverse complement on M13R. All at 1.5 mM Mg,
250 nM:

```
tail      len  TmF    TmR    dG        dimerTm
GGCC       21  67.18  64.17   -4747.0    -0.77
GGGCCC     23  70.94  68.21   -7548.3    21.40
GGCGCC     23  71.56  68.89   -8288.6    26.44
GCCGGC     23  71.56  68.89   -8288.6    26.44
CGGCCG     23  71.03  68.41   -8402.5    27.09
GCGCGC     23  72.15  69.54   -9028.8    30.87
GGCGCCT    24  72.49  68.62   -9014.7    30.50
GGCGCCTC   25  72.70  70.25  -10507.1    38.24   <- chosen
GCGGCCGC   25  75.17  72.78  -12301.9    45.80
```

Also swept 5′ trims of 0–8 bases on both primers crossed with three tails, looking for a
dimer-prone pair with both Tm in 57–62 °C and within 2 °C of each other. **No hits** — the
M13 base primers are only 17-mers, so any GC tail strong enough to dimerise pushes Tm to
~70. That is why the chosen pair sits 18 °C above the clean pair.

### Sanity check against the existing LOG entry

`LOG.md` records a 24-mer going 60.6 / 62.1 / 63.6 °C at 1 / 2 / 4 mM Mg. My arbitrary
24-mer (`ACGTACGTAAGGCCTTACGTACGT`) at primer3 defaults (mv 50, dntp 0.6, dna 50) gives
63.15 / 65.28 / 67.04. Direction and magnitude (~1.5–2 °C per doubling) both hold; the
absolute values belong to whichever sequence was used then, which was not recorded. Not a
contradiction, but **do not cite the LOG numbers as a reference value**.

---

## Things that turned out not to exist / not to work

- No scipy, no sklearn in the venv → GP must be numpy-only.
- No `pytest-asyncio` → async tests have to be driven with `asyncio.run` inside sync test
  functions.
- `pylabrobot/sealing/` and `pylabrobot/thermocycling/` are empty deprecation shims; the
  real code is under `legacy/`.
- `pylabrobot/liquid_handling/liquid_handler.py` does not exist — it moved to
  `legacy/liquid_handling/liquid_handler.py`.
- `VolumeTracker.liquids` does not exist (it is `get_liquids(top_volume)`).
- `Sealer` is not a `ResourceHolder` and cannot hold a plate.
- No high-level plate-move on the iSWAP; joint-level only.
- No scheduler / workcell module anywhere.
- `tips["A1":"H1"]` silently gives 7 spots instead of 8.
- `lh.move_plate` refuses any destination outside the deck subtree.
- `ThermocyclerChatterboxBackend()` with default `num_zones=1` refuses a gradient profile.
- `pylabrobot.__version__` is a plain string, `"1.0.0b1"` (measured 2026-12-18).

### More things that will bite (measured 2026-12-18)

- **Deprecated names — use the new ones:** `TIP_CAR_480_A00` → `hamilton_tip_carrier_L5`,
  `PLT_CAR_L5AC_A00` → `hamilton_plate_carrier_L5_ac`, `rails=` → `track=`,
  `tracker.set_liquids([(None, v)])` → `tracker.set_volume(v)`. `Trough_CAR_4R200_A00` and
  `hamilton_1_trough_200mL_Vb` are not deprecated.
- `run_pcr_profile`'s `denaturation_temp`, `annealing_temp`, `extension_temp` and
  `lid_temperature` are all `List[float]` of length `num_zones`; it returns `None`.
- Tall docks warn `Resource '...' is very high on the deck: N mm`. Harmless, expected.
- `move_plate`'s refusal reads `Resources 'stray' is not in the subtree of 'deck'. This operation
  is not currently supported.` A holder assigned to the facility with `location=None` is accepted,
  so the refusal can be tested that way.
- `plate.parent` after assignment to a carrier is a `PlateHolder` named `plate_carrier-0`, the
  carrier's site, not the carrier.
- Docks placed beyond the iSWAP's reach (as in the first Phase 1 draft, x 760 / 900) make every
  arm move there raise `ValueError`.

---

## Corrections to the other docs

1. **`OVERVIEW.md` / `DECISIONS.md`: "the shipped visualizer3D demo already animates the
   iSWAP"** — true, but it animates it directly. No liquid-handling call animates it.
2. **`OVERVIEW.md`: sealer and cycler "docked at the deck edge"** — they must be literal
   children of the deck resource, or `move_plate` refuses them.
3. **`LOG.md`'s magnesium numbers** are not a reference value (see above).
4. **`OVERVIEW.md` lists "LLM tokens and €" as a scoring metric** — it cannot be measured.
   A Claude Code subagent reports no token count to the run directory.

## Open questions for Sirio

1. **The two primer pairs' melting temperatures differ by 18 °C.** Both optima fit inside a
   48–72 °C block (24 °C span, a real gradient block's maximum), but the pairs are not
   interchangeable: an agent that solved one learns little about the other. Possibly
   intended — "swapping the primers gives a genuinely different optimum" — but worth a
   decision. If a tighter pairing is wanted, the dimer-prone primers need their 5′ ends
   trimmed and a 10–12 nt complementary 3′ tail instead of 8 nt.
2. **The clean pair's optimum sits near the bottom of the block range** (limiting Tm
   52.3 °C, so the optimum annealing temperature is around 48–51 °C). Authentic for M13
   primers, but it leaves little room *below* the optimum, which is exactly where the
   specificity cliff lives for that pair.
3. **"LLM tokens and €" cannot be measured.** Drop the metric, or have the agent
   self-report rounds?
4. **`pytest-asyncio`** — confirm that driving async tests with `asyncio.run` is acceptable
   rather than installing the plugin.

---

## Probe scripts

Four throwaway probes, in
`C:\Users\Sirio\AppData\Local\Temp\claude\s\854953185323\scratchpad\probe1.py` …
`probe4.py`. Scratch directory — they can vanish on reboot, and everything they
established is written above.
