#!/bin/sh
# Construit dist/flattrim_<version>_all.deb. Nécessite dpkg-deb et python3.
set -eu
umask 022
cd "$(dirname "$0")/.."

version=$(python3 -c "import flattrim; print(flattrim.__version__)")
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"

# Programme
app=$root/usr/share/flattrim
mkdir -p "$app" "$root/usr/bin" "$root/DEBIAN"
install -m 755 run.py "$app/run.py"
cp -r flattrim "$app/flattrim"
find "$app" -name __pycache__ -type d -prune -exec rm -rf {} +
find "$app" -type d -exec chmod 755 {} +
find "$app/flattrim" -type f -exec chmod 644 {} +
install -m 755 packaging/flattrim.sh "$root/usr/bin/flattrim"

# Menu et icônes
install -D -m 644 packaging/flattrim.desktop "$root/usr/share/applications/flattrim.desktop"
install -D -m 644 flattrim/data/flattrim.png "$root/usr/share/icons/hicolor/256x256/apps/flattrim.png"
install -D -m 644 flattrim/data/flattrim.svg "$root/usr/share/icons/hicolor/scalable/apps/flattrim.svg"

# Licence
install -D -m 644 LICENSE "$root/usr/share/doc/flattrim/copyright"

cat > "$root/DEBIAN/control" <<EOF
Package: flattrim
Version: $version
Section: admin
Priority: optional
Architecture: all
Depends: python3 (>= 3.12), python3-gi, gir1.2-gtk-3.0, python3-yaml, flatpak
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Maintainer: iky_tg <227510694+iky-tg@users.noreply.github.com>
Homepage: https://github.com/iky-tg/FlatTrim
Description: Understand and protect your Flatpaks
 FlatTrim shows what each Flatpak runtime is for, which apps use it and how
 much space it takes. It protects the runtimes you need, spots pinned runtimes
 that seem unused, and lets you choose what to update and what to remove.
EOF

mkdir -p dist
dpkg-deb --build --root-owner-group "$root" "dist/flattrim_${version}_all.deb"
