# nouPix: Control (MIDI, OSC and DMX in)

Play a project from a MIDI controller, an OSC app or a lighting desk, all in one window, **Control**: faders on zone
levels and macros, pads, buttons, addresses and desk channels on scenes, cue lists and more. MIDI, OSC and DMX in are
learnt, mapped and saved the same way. This page covers nouPix 1.8.0; it is also a [PDF](nouPix-control.pdf).

![The Control window with MIDI, OSC and DMX in on: the controllers, OSC's port and DMX in's universe on the left, the mappings in their colours in the middle, the monitor on the right](images/control-list.webp)

## 1. Turn it on

1. Click the faders button in the top bar: the **Control** window opens. Choose **Turn MIDI on**, **Turn OSC on** or
   **Turn DMX in on**. After that each has its own **On** / **Off** switch, in its section on the left: one that is off
   keeps its mappings, faded. For MIDI the browser may ask whether nouPix can use your MIDI devices: allow it. MIDI
   works in the nouPix app, Chrome and Edge.
2. Your MIDI controllers show under **MIDI**. Untick one to ignore it. They can be plugged in or out at any time.
3. No controller at hand? Open the **Virtual controller** at the foot of the window (see 9).

**OSC.** In OSC's section: its **Port** (8000 at first). It says where to send: this computer's address and the port.
Point your OSC app (TouchOSC, QLab, Resolume, TouchDesigner…) there.

**DMX in.** In DMX in's section: **Art-Net** or **sACN**, and the **Universe** as your desk counts it. It says when it is
receiving and from where. DMX arriving on another universe is said, with a button to listen there. Another program on
this computer (QLC+ sending to 127.0.0.1) works too.

## 2. Learn a mapping

![Learning: the control just moved waits at the top of the list for what it should move](images/control-learn.webp)

1. Click **Learn**. Everything a control can drive is outlined, in both windows.
2. Move a control on your controller, send an OSC address, or move a channel on your desk. It shows at the top of the
   mappings, marked **new** (of several desk channels moving together, the one that moved most).
3. Click what it should move: a slider, a scene, a button, in the Control window or in the main window. Or choose it from
   the control's list, **Choose what it moves…**
4. Press **Esc** or **Stop learning** when you are done.

Moving a control of an input you have used before but is off now asks whether to turn it on, then goes on learning it.

It works the other way round too: click the target first, then move the control.

- A control can drive several things: learning it onto something new adds to what it drives. **Alt**-click replaces
  them instead.
- Learning a control onto something another control drives takes it over from that control.
- What a control drives shows a thin line and a tag with its name in its colour: `CC 7` in yellow, an OSC address in
  cyan, a DMX channel in violet.
- With two kinds in use, the head shows **All**, **MIDI**, **OSC** or **DMX in** (All at every start; **Show all**
  brings back what a filter hides). A control you learn is never hidden.

## 3. What a control can drive

| Target | What it does |
|---|---|
| Master, a zone's level, a group's dimmer, the X-Fader | A fader sets it |
| Blackout | On or off |
| A scene | A press plays it, with its fade |
| Next scene | A press plays the zone's next scene |
| A playlist | Play and pause |
| A playlist's next step | Each press plays the next step (and starts it) |
| A cue list | A press is its GO, or Back |
| Scene, cue or step by value | The value picks which one: Value = number, or Steps of 5 |
| A timeline | A press plays it from the start |
| Cue lists master, Timelines master | A fader dims the zones that row plays now |
| Tap tempo | Each press is a tap |
| A macro | Speed, Intensity, Saturation, the shared controls: for all zones or one zone (see 4) |
| A colour macro's part | Hue, Saturation or Value (or Red, Green, Blue in RGB mode) |
| A control of an effect | That control in every zone that plays the effect |

## 4. Macros, for all zones or one zone

Every zone has its own macros. The tabs over the macros choose which ones you see and map: **All zones**, or a zone.

- **On a zone's tab**, a control learnt on a macro drives that zone's macro only.
- **On All zones**, it sets that macro in every zone.
- If both are mapped, whichever moved last sets the zone. nouPix says so when you make the second mapping.
- A small **≠** on an All zones slider means some zone has its own value now.
- Macros and controls mapped onto an effect act on **stored scenes only**. Content you put in a zone but haven't stored
  as a scene keeps its own values, so you can prepare a look without the controller moving it.
- A colour picked for one layer in the Content tab stays that layer's until its macro moves again. The small link
  next to its name makes it follow the macro again at once.

## 5. How each mapping moves

Each mapping has its options in its row (or on its wire in the patch bay).

| Control | On | Options |
|---|---|---|
| A fader or knob | Anything with a level | **Pickup**: it takes over once the fader reaches the value (a mark shows where). **Jump**: it goes where the fader is at once. |
| A fader or knob | Something on or off | **Follow**: on while the fader is past the middle. **Toggle**, **Flash**. |
| A button or pad | A scene, next scene | **Press**: plays it. **Flash**: plays while held, and what played before comes back when let go. |
| A button or pad | Something on or off | **Toggle**: each press. **Hold**: on while held. **Flash**: on while held, back as it was when let go. |
| A button or pad | A level | **Toggle**: full, then off. **Hold**: full while held. **Flash**: full while held, back where it was. |
| A DMX channel | Something played or switched | Fires **at** its value (128 at first), again once back below it (see 7). |
| Any control | Scene, cue or step by value | **Value = number** (1 the first, 0 nothing) or **Steps of 5** (1–5 the first…). |

Remove a mapping with its **×**. Every change is a step of undo.

## 6. OSC without learning

Any OSC address can be learnt. These work without learning (**Addresses…** lists them for your project); a zone, scene,
playlist, cue list or timeline by its name (any case), its id, or its number from 1 as the interface lists them (zones top
first):

| Address | Does |
|---|---|
| `/noupix/master 0.8` | The master, 0 to 1 |
| `/noupix/blackout 1` | Blackout on (0 off; nothing: in turn) |
| `/noupix/xfade 0.5` | The X-Fader |
| `/noupix/tap` | Tap tempo |
| `/noupix/zone/Rings/level 1` | A zone's level |
| `/noupix/zone/Rings/scene 2` | A zone's scene (or its name); `/next`, `/stop` |
| `/noupix/zone/Rings/playlist/Show 1` | A playlist plays (0 pauses) |
| `/noupix/zone/Rings/playlist/Show/next` | A playlist's next step (or starts it); `/stop` |
| `/noupix/cue/Main/go` | A cue list's GO; `/back`, `/stop` |
| `/noupix/group/Rings/level 0.5` | A group's dimmer |
| `/noupix/macro/speed 0.5` | A macro |
| `/noupix/timeline/Show/play` | A timeline from the start; `/pause`, `/stop` |

A number from 0 to 1 moves a fader; true and false are on and off; a message with no value is a press (QLC+, QLab's
network cues). A button that sends 1 then 0 plays once: a trigger at 0 does nothing.

## 7. DMX in on things played

Choose **Art-Net** or **sACN** and the universe the desk sends on (sACN from 1, Art-Net from 0: QLC+'s Universe 1 is
usually Art-Net universe 0). DMX on another universe is said, with **Listen to universe N**.

- **A channel on a fader** follows it, with Pickup or Jump.
- **On something played or switched** (a scene, the next scene, GO, Blackout, a playlist) it fires when the channel
  reaches its value, **at 128** at first, typed in the mapping's row (1–255; 255 only at full). It fires again only once
  the channel has gone back below it by a margin (up to 25), so a slow fade never fires twice.
- **Nothing jumps:** when the desk connects, nouPix only notes where every fader is. A fader already up is no press.
- **When the desk goes quiet**, its last values are held. A program on this computer (QLC+ to 127.0.0.1) is heard.
- **Port 6454 taken** (another nouPix, QLC+): the window says so and listens as soon as it is free.

## 8. The patch bay

![The patch bay: MIDI, OSC and DMX in controls on the left, wired in their colours to the output, zones, cue lists and macros in the middle, effects on the right](images/control-bay.webp)

Switch between **List** and **Patch bay** at the top of the Control window. Both show the same mappings.

- Three columns: your **controls**; what they can drive (**Output**, **Groups**, **Zones** with their scenes and
  playlists, **Macros** with the same tabs); and the **effects** with their controls.
- **Draw a wire** by dragging from a dot to a row, either way round. A wire is a mapping, in its control's colour: yellow MIDI, cyan OSC, violet DMX in.
- **Click a wire** for its settings (Pickup or Jump, Toggle, Hold or Flash) and **Remove** (or press **Delete**).
- Point at or click a macro to see, in thin wires, which effect controls follow it. Draw one from a macro's dot to
  an effect's control to make that control follow it.
- Drag a control up or down to put your controls in order (the list follows). **×** forgets a control.

## 9. The virtual controller and mapping files

![The virtual controller in OSC mode under the mappings: 8 faders and 8 pads, each with its address under it](images/control-virtual.webp)

- **Virtual controller**, at the foot of the Control window: 8 faders and 8 pads on screen (keys 1–8 play the pads), to
  try a show without hardware. Its head chooses **MIDI**, **OSC** or **DMX in**, in that protocol's colour; it sends
  through the same path as the real thing, even where the browser has no MIDI.
- Click a fader's or pad's name to change its CC, note (MIDI's **Channel** is in the head), OSC address (`/noupix/…`
  too) or DMX channel. **Enter** keeps it, **Esc** leaves it; **Reset addresses** brings back the defaults. The value
  above each fader is shown as sent: 0–127, 0–1 or 0–255.
- **Mappings** in the window's top bar (a sheet with faders): **Save mappings…** to a `.noupixmidi` file, **Load
  mappings…** (**Replace** or **Add**), **Remove all mappings** (asking first; one step of undo). One show, several
  controllers or desks: save a set per controller, load tonight's. MIDI mappings answer only their own controller, so
  several sets can stay loaded.

## Good to know

- Mappings are saved with the project, and undo works on them.
- MIDI's controls are yellow, OSC's cyan, DMX in's violet.
- Whether MIDI, OSC and DMX in are on, and which controllers are ignored, belong to the computer.
- On Windows a MIDI port works in one program at a time: close other MIDI software first.
- **Monitor**, on the right of the Control window, shows each message as it arrives: handy to find a control's number.
- The main window listens. Phones and tablets on remote control don't take MIDI, OSC or DMX in.
