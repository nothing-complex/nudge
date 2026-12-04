# Third-party notices

Nudge is independent software. Blackmagic Design, DaVinci Resolve, Capture One, Tangent and Element identify the products it works with. Nudge is licensed under GPL-3.0-or-later. [License](LICENSE)

The Windows x64 packages include the Microsoft .NET 10.0.15 and Windows Desktop 10.0.15 runtimes with the `ResolveOffsetFeedback` helper. Their license and third-party notices are in `licenses/dotnet/`. [Microsoft .NET runtime package](https://www.nuget.org/packages/Microsoft.NETCore.App.Runtime.win-x64/10.0.15) · [Microsoft Windows Desktop runtime package](https://www.nuget.org/packages/Microsoft.WindowsDesktop.App.Runtime.win-x64/10.0.15)

The Windows 1.2.0 through 1.2.2 installers were built with NSIS 3.11. Its license and component notices are in `licenses/NSIS-COPYING.txt`. [NSIS licensing](https://nsis.sourceforge.io/License)

On Windows, install Python 3.12 or later separately. The Linux RPM uses the distribution’s Python and Tk packages. It includes the pure Python source of python-xlib 0.33 (LGPL-2.1-or-later), six 1.17.0 (MIT), Jeepney 0.9.0 (MIT) and dbus-next 0.2.3 (MIT) privately under `/usr/share/nudge-element`. Each library’s original license is included in its `.dist-info` directory. The source RPM includes the exact upstream wheels. [python-xlib](https://pypi.org/project/python-xlib/0.33/) · [six](https://pypi.org/project/six/1.17.0/) · [Jeepney](https://pypi.org/project/jeepney/0.9.0/) · [dbus-next](https://pypi.org/project/dbus-next/0.2.3/)
