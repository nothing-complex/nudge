# Nudge for Linux

> **[Linux 1.3.10 experimental](https://github.com/nothing-complex/nudge/releases/tag/v1.3.10-linux.1)** · [Download the x86-64 RPM](https://github.com/nothing-complex/nudge/releases/download/v1.3.10-linux.1/nudge-element-1.3.10-1.x86_64.rpm) · [Setup](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md) · [Controls and test results](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/PARITY.md)
>
> The instructions below are for the previous Linux 1.2.13 build. For the new tray and live Settings, follow the [experimental guide](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/INSTALL.md#tray-and-settings).

Nudge uses the [Color and Edit layouts](../docs/CONTROLS.md) in DaVinci Resolve Studio on x86-64 Linux. Start with **doctor**, which checks your setup without opening a panel or changing a project.

**Installing on your desktop?** Follow the [RPM installation guide](INSTALL.md). It covers first use, Settings and removal. The source instructions below are for contributors and testers who want to run a checkout.

Open **Assignments** to change Bt, Mf, Tk, Kb and Ripple controls. Ripple has a dedicated Edit layout and B-held Color fine control. In Nudge 1.2, **Displays** adds seven Element screensavers and the bridge prioritizes bank titles and confirmed values. [Settings guide](../docs/SETTINGS.md) · [Ripple control map](../docs/nudge-ripple-controls.png)

**Nudge 1.2.13 for Linux** uses Local scripting for Edit and localhost Remote Panel for selected-node Color. The app-menu launcher selects both automatically. Mf playback, the HDR Wheels button and HDR Black Offset are experimental. [Linux setup](INSTALL.md) · [Supported controls and evidence](RIPPLE-PREVIEW.md)

To build the Linux experiment from source, use [the tagged checkout](https://github.com/nothing-complex/nudge/tree/v1.3.10-linux.1) and follow its [build instructions](https://github.com/nothing-complex/nudge/blob/v1.3.10-linux.1/linux/README.md).

**Upgrading from 1.2.6?** Follow the new Resolve setup. The earlier RPM waited for a native Tangent connection that some Linux Resolve builds never open.

On Element, the startup and idle animations now show the installed Nudge version. The label steps right and drops off the screen. Move a control to restore the usual labels immediately. [Display settings](../docs/SETTINGS.md#displays)

**Earlier installer checks.** On Rocky 8.10 we installed, reinstalled and removed the RPM through DNF, opened Settings and verified that removal preserved the test user’s preferences. On Nobara 44 the earlier RPM installed with Python 3.14.10 and found the KDE library. The Nobara test environment had no attached hardware or running KDE desktop.

| Desktop | What has been tested |
| --- | --- |
| Rocky Linux | Rocky **8.10** user space, Python 3.12 and an isolated X11 display. Project recognition, loss of keyboard focus and rejection of a transient window passed with test windows. Earlier 8.x installations need a compatible Python. |
| Nobara KDE | The Wayland adapter was exercised on **Fedora 44 with KWin 6.8.3**. A real compositor reported a test window, another window and a modal dialog correctly. A complete Nobara installation with Resolve and panels still needs a tester. |
| Other desktops | USB diagnostics work independently of the desktop. Live routing currently has adapters for X11 and KDE Plasma 6 on Wayland. |

**Physical Mf verified on Rocky 8.10 under WSL 2.** A USB-forwarded Tangent Element-Mf (USB revision 1.20) opened through the published Linux adapter. Its unnumbered reports had 15 input bytes and 64 output bytes. Turning the physical ring produced 86 nonzero reports in both directions. The tester saw the labels written to the two OLEDs. This check used the WSL test account with device access and did not exercise a native desktop login's USB permission rules.

Earlier live Resolve Studio checks in Rocky used replayed reports to grade the selected node, move the playhead and add a marker. A tester also graded and navigated Edit with a physical Ripple on Fedora KDE Wayland. A full live Resolve pass with the physical Element set remains open. [Test results](RIPPLE-PREVIEW.md#linux-scanning)

**Initial Resolve Studio 21.0.4 check on the Rocky WSL guest.** Nudge found the Resolve executable and scripting libraries. That first setup used Mesa llvmpipe and Resolve could not select a compute device. Use a native Linux desktop where Resolve already opens projects for a live acceptance test. [Microsoft’s WSL graphics notes](https://github.com/microsoft/wslg#opengl-accelerated-rendering-in-wslg)

**Ripple preview.** A Linux tester supplied raw USB captures of the physical Ripple (04d8:fa0f) and later confirmed live Edit navigation and Color grading on Fedora 44 KDE Wayland. The Ripple declares 11 input and 64 output bytes with unnumbered reports. The adapter opens it read-only and translates the reset-button pairs to the Tk indices documented by Tangent. The Ripple has no hardware display. Nudge selects Ripple automatically when a Tk is absent. The Tk takes priority when connected. The preview command `run --ripple` remains available to select Ripple explicitly. [Ripple setup and tests](INSTALL.md#try-the-tangent-ripple-preview) · [Tangent Developer Support](https://www.tangentwave.co.uk/developer_support/)

## Run from source

Download the source ZIP for your build, extract it, and open a terminal in the folder containing `nudge_linux.py`. You can also clone the main branch. [Published source archives](https://github.com/nothing-complex/nudge/releases)

```sh
git clone https://github.com/nothing-complex/nudge.git
cd nudge
```

## Prepare your desktop

**Rocky Linux 8.10, X11.** Install a separate Python 3.12 alongside Rocky's system Python. The virtual environment keeps the X11 library local to this copy. Activate it again when opening a new terminal.

```sh
sudo dnf install python3.12 python3.12-tkinter
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install python-xlib==0.33 jeepney==0.9.0
```

**Nobara KDE, Plasma 6 on Wayland.** Use the system Python 3.12 or newer so it can find the distribution's D-Bus library. Tk is used only for the optional Settings window. Launch Resolve with Nobara's usual shortcut so its runtime is loaded. [Nobara’s Resolve setup](https://wiki.nobaraproject.org/en/general-usage/additional-software/davinci-resolve)

```sh
sudo dnf install python3-dbus-next python3-tkinter
```

Run the following commands as your desktop user. The Rocky virtual environment and Nobara system interpreter can both use `python3`.

## Check the panels before opening Resolve

1. Connect the Bt, Mf, Tk and Kb. Run `python3 nudge_linux.py doctor`. Look for each panel by name and its USB permissions. An absent panel and a panel with restricted access are reported separately.
2. If the panels are present but need access, install the supplied rule and reload it. Unplug and reconnect the panels while logged into the local desktop, then repeat **doctor**. The rule covers the four Element models and Ripple.

   ```sh
   sudo install -m 0644 linux/70-nudge-element.rules /etc/udev/rules.d/70-nudge-element.rules
   sudo udevadm control --reload-rules
   ```
3. Quit Tangent Hub and any other controller that uses the set. Run `python3 nudge_linux.py monitor mf` and turn the jog ring. The third number in `deltas` should change sign when you reverse. This command only reads input and ends after ten seconds.
4. Run `python3 nudge_linux.py identify mf`. Each Mf screen should show its number for four seconds. The command then clears those two identification rows. Substitute `bt`, `tk` or `kb` to test another module.

## Use it in Resolve Studio

1. Enable Resolve Studio’s Local scripting. To use Color, also configure **DaVinci Resolve Advanced Panel** and the localhost address in the [installation guide](INSTALL.md#3-connect-to-resolve-studio).
2. Run **`python3.12 nudge_linux.py run`** and leave the terminal open. Start Resolve Studio and open a disposable project.
3. On **Edit**, try the Mf jog ring or Ripple’s left ball, then a timeline marker. On **Color**, show **Primaries Color Wheels** and try a small Tk or Ripple ring movement. Switch to another application to check that the panels pause. **Ctrl+C** releases the panels.

To adjust sensitivity, acceleration, fine control or the idle display, stop the running bridge and use **`python3 nudge_linux.py settings`**. Choose a screensaver under **Displays → Pattern**. **Split Pulse** is the default. Choose **Apply changes**, close Settings and run Nudge again. The Linux preferences live at `~/.config/nudge/settings.json` or under your `XDG_CONFIG_HOME`.

## What to expect

- Nudge uses the four-panel layouts, OLED labels, reconnect handling, Edit jog, marker banks, navigation and reframing. A Studio scripting connection and an identifiable foreground project are required. The Remote Panel preview adds confirmed numeric feedback for its supported Color controls. The tray, Warp handoff and Capture One integration are Windows features.
- Remote Panel uses **127.0.0.1:20323** by default. It checks which process owns the socket, the foreground project and the active page. Color stays paused if Linux hides the necessary process information. Legacy mode, `run --native-tangent`, listens on **127.0.0.1:64246**. On KDE, Nudge loads a temporary read-only KWin script for the session and removes it on normal exit.
- For a custom Resolve installation set `NUDGE_RESOLVE_BIN` to its absolute `bin/resolve` path. If needed, also set `RESOLVE_SCRIPT_API` to its `Developer/Scripting` folder and `RESOLVE_SCRIPT_LIB` to its `libs/Fusion/fusionscript.so`. Run **doctor** to check all three paths.
- To release the panels, stop Nudge with **Ctrl+C** in its terminal. To reverse a manual USB access setup, remove only the rule installed at `/etc/udev/rules.d/70-nudge-element.rules`, reload the rules and reconnect the set.

**For the first tester report**, include your distro version, desktop/session type, Resolve Studio version, the output of **doctor**, and which of **monitor**, **identify**, **focus**, **Color** and **Edit** worked. A useful report can be as short as “Nobara KDE, Mf input works in both directions, both screens label correctly, focus stays paused.” Project names may appear in focus or trace output. [Report results](https://github.com/nothing-complex/nudge/issues)

[Linux HID report format](https://docs.kernel.org/hid/hidraw.html) · [KWin scripting API](https://develop.kde.org/docs/plasma/kwin/api/) · [Blackmagic’s Rocky Linux codec reference](https://documents.blackmagicdesign.com/SupportNotes/DaVinci_Resolve_21_Supported_Codec_List.pdf)

## Rebuild the RPM

On Rocky 8.10 install `git rpm-build unzip python3.12 python3.12-pip desktop-file-utils` through DNF. From the repository checkout run `bash linux/rpm/build-rpm.sh` as your normal user. It packages the committed files from HEAD, verifies the four upstream Python wheels against pinned hashes, and writes the installer and source RPM to `dist/linux/`. With the build dependencies installed, `rpmbuild --rebuild nudge-element-1.2.13-1.src.rpm` also builds from the packaged source RPM offline.
