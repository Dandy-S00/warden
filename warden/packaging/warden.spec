%global srcname warden

Name:           warden
Version:        0.1.0
Release:        1%{?dist}
Summary:        Native GTK web security auditing proxy for Fedora

License:        MIT
URL:            https://github.com/you/warden
Source0:        %{srcname}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
BuildRequires:  pyproject-rpm-macros

Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita

%description
Warden is a native, GTK4-based intercepting proxy for web security
auditing: traffic capture, request replay, a filter query language, and
a Python plugin API.

# --- Packaging note ---
# Fedora's repos don't currently ship python3-mitmproxy as an RPM, so the
# straightforward `Requires: python3-mitmproxy` won't resolve on a stock
# system. Two practical options while iterating on this spec:
#
#   1. Vendor mitmproxy's dependency chain via pyproject-rpm-macros'
#      %pyproject_buildrequires -r, which auto-generates BuildRequires
#      from pyproject.toml and expects Fedora python3-dist(*) packages to
#      exist for each dependency (they mostly do — mitmproxy's own deps
#      are common ones like h11, h2, etc; a few may need bundling).
#   2. Skip the RPM's Python dependency resolution for mitmproxy and
#      instead ship/require a bundled virtualenv (similar to how some
#      Electron/PyInstaller-based Fedora packages work) — more portable,
#      less "native package manager" purity.
#
# For distribution to real users, a Flatpak is usually less friction than
# an RPM here, since Flatpak can bundle Python deps freely without
# fighting Fedora's package-per-dependency model. Keep both options in
# mind as this matures.

%prep
%autosetup -n %{srcname}-%{version}

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files warden

install -Dm644 packaging/io.github.you.Warden.desktop \
    %{buildroot}%{_datadir}/applications/io.github.you.Warden.desktop

%files -f %{pyproject_files}
%{_bindir}/warden
%{_datadir}/applications/io.github.you.Warden.desktop

%changelog
* Fri Aug 07 2026 You <you@example.com> - 0.1.0-1
- Initial packaging skeleton
