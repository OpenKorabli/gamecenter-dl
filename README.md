# gamecenter-dl

A command-line tool and Python library for browsing game catalogs and downloading patch archives from Wargaming Game Center (WGC), Lesta Game Center (LGC), and 360 WGC (China).

## Install

Requires Python 3.10+ and uses only the standard library.

```sh
python -m pip install gamecenter-dl
```

To install from source, run `python -m pip install .` in the project directory.

## Usage

List games and their application IDs. The default catalog is WGC Europe (`wgc`).

```sh
gamecenter-dl games
gamecenter-dl -b lgc games
gamecenter-dl -b cn360 games
```

Use `-b wgc-asia` or `-b wgc-na` for the Asian or North American WGC catalog.

Get a JSON manifest with patch versions, parts, archive names, sizes in bytes, and download URLs.

```sh
gamecenter-dl list WOT.EU.PRODUCTION
gamecenter-dl -b lgc list MT.RU.PRODUCTION
gamecenter-dl -b cn360 list WOT.CN.PRODUCTION
```

Download a part, a single archive by name, or all patches for the selected client type.

```sh
gamecenter-dl download WOT.EU.PRODUCTION --part sdcontent -o patches
gamecenter-dl download WOT.EU.PRODUCTION --file "<archive-name>" -o patches
gamecenter-dl -b cn360 download WOT.CN.PRODUCTION --all -o cn360
```

Repeat `--part` or `--file` to select multiple items. Both `list` and `download` accept `--client-type` with a value from `client_types` in the manifest.

Downloads stop if a destination file already exists. A full download can take tens of gigabytes.

## Python API

Download the smallest available archive for World of Tanks in China.

```python
from gamecenter_dl import Client, download

client = Client("cn360")
manifest = client.manifest("WOT.CN.PRODUCTION")
archives = (
    f for patch in manifest["patches"] for f in patch["files"]
    if f["url"] and f["size"]
)
path = download(min(archives, key=lambda f: f["size"]), "patches")
print(path)
```

## Credits

Based on the Game Center protocols documented by [wgc-download](https://github.com/Monstrofil/wgc-download) and [gc-download](https://github.com/OpenKorabli/gc-download).
