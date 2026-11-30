# Compatibility and verification

**Tested configuration.** DaVinci Resolve Studio 21.0.4.5 on Windows with Element Tk, Mf, Kb and Bt panels, each reporting USB revision `0120`.

| Area | Verification |
| --- | --- |
| Panel connection and OLEDs | All four physical modules connected. Resolve returned native display data. A live sweep checked 16 menu views and 83 populated label rows. |
| Navigation | Injected button reports in live Resolve exercised A/B page changes, Log, node navigation and the Bt Last Tool route. |
| Grading and feedback | The live test read 26 supported values in both Primaries Color Wheels and Color Bars. Physical Kb and Tk movement produced live OLED readouts in Color Wheels. |
| Mf Offset | Live tests verified the ring’s Master Offset and restore path on Primary B. A physical Mf ball test changed RGB Offset and updated the display. |
| Project and USB recovery | The bridge connected to the foreground project in follow mode. Tests simulate switching projects and unplugging and replugging individual modules. |
| OLED animations | Tests cover the square’s path and timing, the two gaps, settings persistence and restoring the latest labels on wake. |

Live switching between two projects, physical USB replug, and a full press and turn sweep of every physical button and knob are open checks. Other Windows versions, Resolve builds, the non-Studio edition, macOS, Linux and other Tangent hardware have no published compatibility test results here.

Panel Beater controls tools available through the Element profile and reads values exposed by the visible Primaries view. Arbitrary OFX parameters and other view-specific standalone readouts are unsupported. Resolve sets the minimum visible Gallery Wipe increment. Last Tool recalls a tool’s main page within the current project session.

## Resolve Edit development

The development build uses Resolve Studio’s Local scripting setting for Edit. The Windows test reached a live Edit page and read its enabled video tracks. Isolated tests cover clip and timeline markers, jog and navigation, selection changes, locked tracks, fractional reframing and reset. The Mf jog threshold and fast-turn curve were calibrated from physical ring samples. Live acceptance of the full Edit workflow, especially keyframes and Undo during reframing, remains open.

## Settings development

The four Settings pages were rendered in the rebuilt Windows app. An isolated UI check exercised slider drags, toggle state, presets, retaining drafts across pages, reset, apply, and profile import and export. The current development suite passes 148 isolated tests. [Settings screenshots](https://lukakauzlaric.com/nudge/#features)

## Capture One development

The Capture One integration is part of the Nudge development build. It targets Windows x64 Capture One **16.4.6.2414** and **16.9.1.3943**.

| Route | Verified scope |
| --- | --- |
| Stock Capture One | Both installed versions have matching definitions for the 36 mapped adjustments and 11 commands. Local loopback tests covered registration, routing to the foreground process, readback, resets and commands. |
| Spektrafilm bridge | Nudge compiled separate bridges against Spektrafilm source `bca8819` for 16.4 (.NET 8) and 16.9 (.NET 10). Launcher preflight passed on both. Isolated routing tests covered switching a docked or floating tool, discarding stale replies and restoring the previous Capture One bank. |

Nudge’s development bridge uses the four Tangent Element modules over USB. Generic MIDI controllers and live Tangent input, display feedback and Undo with the Spektrafilm 1.0 release are unverified.

On **Capture One 16.4.6.2414**, Spektrafilm reproduced severe darkening in both the Viewer and native TIFF export with Lens active on an edited Fuji RAW.

Spektrafilm’s Capture One Windows downloads are paused while optical-data redistribution rights are reviewed. [Public v1.0.0 status notice](https://github.com/nothing-complex/spektrafilm-for-capture-one/releases/tag/v1.0.0)
