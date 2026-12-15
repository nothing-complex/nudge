Name:           nudge-element
Version:        1.3.10
Release:        1
Summary:        Tangent Element controls for DaVinci Resolve Studio
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT
URL:            https://github.com/nothing-complex/nudge
Source0:        nudge-element.tar.gz
Source1:        python_xlib-0.33-py2.py3-none-any.whl
Source2:        jeepney-0.9.0-py3-none-any.whl
Source3:        dbus_next-0.2.3-py3-none-any.whl
Source4:        six-1.17.0-py2.py3-none-any.whl
ExclusiveArch:  x86_64
BuildRequires:  unzip, python3.12, desktop-file-utils
Requires:       (python3.12-tkinter or python3-tkinter >= 3.12)
Requires:       systemd-udev, tesseract
Recommends:     (tesseract-langpack-eng if fedora-release)

# The same Python sources run on each desktop's own interpreter. EL8's
# default byte compiler uses the older system Python.
%global __brp_python_bytecompile %{nil}
%global debug_package %{nil}
%global appdir %{_datadir}/%{name}

%description
Nudge connects Tangent Element panels to the Color and Edit pages in
DaVinci Resolve Studio, with automatic detection for the Tangent Ripple preview.
Edit uses Local scripting and Color uses Resolve's Advanced Remote Panel connection.
The Linux build targets Rocky Linux X11 and
Nobara KDE Plasma 6 Wayland on x86-64. Start with nudge-element doctor.

%prep
%setup -q -n nudge-element

%build

%install
app=%{buildroot}%{appdir}
install -d "$app"
install -m 0644 nudge_linux.py nudge_verify.py eclipse_probe.py mf_offset.py tangent_native.py \
    element_assignments.py element_capture_one.py element_capture_one_stock.py \
    element_calibration.py element_pointer.py fixture_ofx_rows.py element_display.py element_edit*.py element_focus.py element_glyphs.py element_hid.py element_idle.py \
    element_brand.py element_palettes.py element_keys.py element_layout.py element_linux_*.py element_motion.py element_patterns.py element_preferences_window.py element_settings_assets.py element_settings_assets_hidpi.py \
    element_logo.py element_ofx.py element_readout.py element_resolve.py element_ripple.py element_settings.py element_spread.py element_spread_grid.py element_value_map.py \
    element_workers.py element_workflow.py "$app/"
install -Dm0644 docs/nudge-logo.png "$app/docs/nudge-logo.png"
for wheel in "%{SOURCE1}" "%{SOURCE2}" "%{SOURCE3}" "%{SOURCE4}"; do
    unzip -q "$wheel" -d "$app"
done
install -Dm0755 linux/rpm/nudge-element %{buildroot}%{_bindir}/%{name}
install -Dm0644 linux/70-nudge-element.rules %{buildroot}%{_prefix}/lib/udev/rules.d/70-nudge-element.rules
install -Dm0644 docs/nudge-logo.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/nudge-element.svg
install -d %{buildroot}%{_datadir}/applications
install -m 0644 linux/rpm/*.desktop %{buildroot}%{_datadir}/applications/
install -Dm0644 linux/PARITY.md %{buildroot}%{_docdir}/%{name}/linux/PARITY.md
install -Dm0644 linux/INSTALL.md %{buildroot}%{_docdir}/%{name}/linux/INSTALL.md
install -Dm0644 linux/README.md %{buildroot}%{_docdir}/%{name}/linux/README.md
install -Dm0644 linux/RIPPLE-PREVIEW.md %{buildroot}%{_docdir}/%{name}/linux/RIPPLE-PREVIEW.md

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/*.desktop
cd %{buildroot}%{appdir}
python3.12 -B -c 'import element_linux_ocr, element_linux_tray, element_linux_xtray, element_linux_notifier, element_linux_effects, element_linux_input, element_linux_session, element_resolve, element_preferences_window, element_pointer, fixture_ofx_rows, element_linux_hdr, element_linux_hid, element_linux_kwin, element_linux_remote, element_linux_transport, Xlib.display, jeepney, dbus_next.aio, six'
python3.12 -B -c 'from element_settings import APP_VERSION; assert APP_VERSION == "%{version}"'
python3.12 -B nudge_linux.py run --help | grep -q -e '--script-edit'
python3.12 -B nudge_linux.py run --help | grep -q -e '--native-tangent'
python3.12 -B nudge_linux.py doctor
grep -qx 'Terminal=false' %{buildroot}%{_datadir}/applications/nudge-element.desktop
grep -qx 'Exec=nudge-element run --desktop' %{buildroot}%{_datadir}/applications/nudge-element.desktop
PYTHONPATH="%{_builddir}/nudge-element" python3.12 -B -m unittest \
    test_linux.LinuxTests.test_release_launcher_uses_the_workaround_by_default \
    test_linux_hdr test_linux_parity test_linux_tray \
    test_linux_routing.LinuxRoutingTest.test_remote_preview_routes_raw_ripple_input_only_for_the_verified_color_project

%files
%license LICENSE
%doc README.md CHANGELOG.md THIRD_PARTY_NOTICES.md docs
%doc %{_docdir}/%{name}/linux/
%{appdir}/
%{_bindir}/%{name}
%{_prefix}/lib/udev/rules.d/70-nudge-element.rules
%{_datadir}/applications/nudge-element*.desktop
%{_datadir}/icons/hicolor/scalable/apps/nudge-element.svg
