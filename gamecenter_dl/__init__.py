"""Game Center catalogs, patch manifests and archive downloads."""
import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

# Host, catalog version, application, country, language, publisher
SERVICES = {
    "wgc": ("wguscs-wgceu.wargaming.net", 20, "WGC.EU", "US", "EN", "wargaming"),
    "wgc-asia": ("wguscs-wgcasia.wargaming.net", 20, "WGC.ASIA", "SG", "EN", "wargaming"),
    "wgc-na": ("wguscs-wgcna.wargaming.net", 20, "WGC.NA", "US", "EN", "wargaming"),
    "lgc": ("lstuscs-ru.lesta.ru", 21, "LGC.RU", "RU", "RU", "lesta"),
    "cn360": ("wguscs-cn360.wggames.cn", 20, "WGC360.CN", "CN", "ZH_CN", "qihoo"),
}


def _open(url):
    if urlsplit(url).scheme not in ("https", "http"):
        raise ValueError("Expected an HTTP(S) URL")
    return urlopen(Request(url, headers={"User-Agent": "gamecenter-dl/0.1.0"}), timeout=60)


def _read(url, **params):
    with _open(url + "?" + urlencode(params)) as response:
        return response.read()


def _file(node, torrent):
    name = PureWindowsPath((node.findtext("name") or "").strip()).name
    if not name or name == ".." or ":" in name or name.rstrip(". ") != name:
        raise ValueError(f"Invalid archive name {name!r}")
    url = None
    if torrent:
        base = urlsplit(torrent)
        path = base.path.rpartition("/")[0] + "/" + quote(name)
        url = base._replace(path=path).geturl()
    return dict(name=name, url=url, size=int(node.findtext("size") or 0),
                unpacked_size=int(node.findtext("unpacked_size") or 0))


class Client:
    def __init__(self, backend="wgc"):
        if backend not in SERVICES:
            raise ValueError(f"Unknown backend {backend}")
        host, version, app, country, lang, publisher = SERVICES[backend]
        key = "gc_publisher_id" if backend == "lgc" else "wgc_publisher_id"
        self.catalog = f"https://{host}/api/v{version}/content/showroom/"
        self.app = app + ".PRODUCTION"
        self.country = country
        self.params = {"lang": lang, key: publisher}

    def games(self):
        raw = _read(self.catalog, gameid=self.app, country_code=self.country,
                    format="json", **self.params)
        return [
            dict(app_id=item["application_id"], game=group.get("game_name"),
                 region=item.get("name"), service=item["update_service_url"].rstrip("/"))
            for group in json.loads(raw)["data"]["showcase"]
            for item in group.get("instances") or []
            if item.get("application_id") and item.get("update_service_url")
        ]

    def manifest(self, app_id, client_type=None):
        game = next((g for g in self.games() if g["app_id"].lower() == app_id.lower()), None)
        if not game:
            raise ValueError(f"Unknown game {app_id}")
        api = game["service"] + "/api/v1/"
        meta = ET.fromstring(_read(api + "metadata/", guid=game["app_id"],
                                    chain_id="f00", protocol_version="7.10"))
        section = meta.find("predefined_section")
        version = (meta.findtext("version") or "").strip()
        if section is None or not version:
            raise ValueError("Incomplete game metadata")
        chain = (section.findtext("chain_id") or "").strip()
        types = section.find("client_types")
        if types is None or not chain:
            raise ValueError("Missing client types or chain ID")
        selected = client_type or types.get("default")
        parts = {p.attrib["id"] + "_current_version": 0
                 for t in types.findall("client_type") if t.get("id") == selected
                 for p in t.findall("client_parts/client_part")}
        if not parts:
            raise ValueError(f"No parts for client type {selected}")
        root = ET.fromstring(_read(
            api + "patches_chain/", game_id=game["app_id"], protocol_version="1.11",
            metadata_version=version, metadata_protocol_version="7.10",
            client_type=selected, chain_id=chain, game_installation="false",
            **self.params, **parts))
        patches = []
        for patch in root.findall("patches_chain/patch"):
            torrent = (patch.findtext("torrent/urls/url") or "").strip()
            fields = {k: (patch.findtext(k) or "").strip()
                      for k in ("part", "version_from", "version_to")}
            patches.append(dict(**fields, files=[_file(f, torrent)
                                                for f in patch.findall("files/file")]))
        if not patches:
            raise ValueError("Service returned no patches")
        return dict(**game, metadata_version=version, chain_id=chain, client_type=selected,
                    client_types=[t.get("id") for t in types.findall("client_type")],
                    patches=patches)


def download(file, directory="."):
    """Save one manifest file atomically, verifying its declared length."""
    name = file["name"]
    if (not name or PureWindowsPath(name).name != name or ":" in name
            or name.rstrip(". ") != name or not file["url"]):
        raise ValueError(f"Invalid name or missing download URL for {name!r}")
    target = Path(directory) / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Destination already exists: {target}")
    tmp = NamedTemporaryFile(dir=target.parent, delete=False)
    try:
        with tmp, _open(file["url"]) as response:
            shutil.copyfileobj(response, tmp, 1024 * 1024)
            if file["size"] and tmp.tell() != file["size"]:
                raise OSError(f"Unexpected download length for {name}")
        Path(tmp.name).replace(target)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return target
