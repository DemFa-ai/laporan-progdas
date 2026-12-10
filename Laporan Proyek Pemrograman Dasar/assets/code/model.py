"""Model data proyek (tanpa GUI). Seluruh isinya bisa disimpan ke JSON.

Struktur:
  nodes[id] = {id, tipe, label, x, y, params}   tipe: bus | grid | load | gen | trafo
  links[id] = {id, tipe, label, dari, ke, params, port_dari?, port_ke?}
              tipe: line (bus-bus) | sambung

port_dari / port_ke bersifat opsional: titik sambung yang dipilih pengguna
(mis. "atas:2" pada bus atau "kanan" pada komponen lain). Jika tidak ada,
kanvas memilih port kosong secara otomatis.

Koordinat x, y adalah titik TENGAH simbol di kanvas.

Versi file:
  1  sumber (slack) berupa centang pada bus; x, y = pojok kiri-atas kotak
  2  sumber berupa komponen Grid tersendiri; x, y = titik tengah
"""
import copy
import json
import re

VERSI = 2

SPEC = {
    "bus": [
        ("vn_kv", "Tegangan nominal (kV)", 20.0),
        ("lebar", "Lebar gambar (px)", 240.0),
    ],
    "grid": [
        ("vm_pu", "Tegangan sumber (pu)", 1.0),
    ],
    "load": [
        ("p_mw", "P (MW)", 0.5),
        ("q_mvar", "Q (MVAr)", 0.1),
    ],
    "gen": [
        ("p_mw", "P (MW)", 1.0),
        ("q_mvar", "Q (MVAr)", 0.0),
    ],
    "trafo": [
        ("sn_mva", "Daya nominal (MVA)", 10.0),
        ("vk_percent", "vk (%)", 6.0),
        ("vkr_percent", "vkr (%)", 0.5),
    ],
    "line": [
        ("length_km", "Panjang (km)", 1.0),
        ("r_ohm_per_km", "R (ohm/km)", 0.3),
        ("x_ohm_per_km", "X (ohm/km)", 0.1),
        ("c_nf_per_km", "C (nF/km)", 10.0),
        ("max_i_ka", "Arus maks (kA)", 0.4),
    ],
}

PREFIX = {"bus": "Bus", "grid": "Grid", "load": "Load", "gen": "PV", "trafo": "Trafo"}
NAMA_TIPE = {
    "bus": "Bus",
    "grid": "Grid (sumber)",
    "load": "Beban",
    "gen": "PV / Generator",
    "trafo": "Trafo",
    "line": "Line (saluran)",
    "sambung": "Sambungan",
}
TIPE_NODE = tuple(PREFIX)
BATAS_SAMBUNGAN = {"grid": 1, "load": 1, "gen": 1, "trafo": 2}

def param_default(tipe):
    return {kunci: awal for kunci, _label, awal in SPEC[tipe]}

def _migrasi(data):
    """Ubah data dari versi lama ke versi sekarang. Data asli tidak diubah."""
    versi = data.get("versi", 1)
    if versi > VERSI:
        raise ValueError(
            f"File dibuat oleh versi aplikasi yang lebih baru (versi data {versi})."
        )
    data = copy.deepcopy(data)
    hitung = data.setdefault("hitung", {})
    nodes, links = data["nodes"], data["links"]

    if versi < 2:
        for n in nodes.values():
            n["x"] += 75
            n["y"] += 25
        for nid, n in list(nodes.items()):
            if n["tipe"] != "bus":
                continue
            p = n["params"]
            adalah_slack = p.pop("slack", False)
            vm = p.pop("vm_pu", 1.0)
            if adalah_slack:
                hitung["grid"] = hitung.get("grid", 0) + 1
                gid = f"grid{hitung['grid']}"
                nodes[gid] = {"id": gid, "tipe": "grid", "label": "Grid",
                              "x": n["x"], "y": n["y"] - 100,
                              "params": {"vm_pu": vm}}
                hitung["conn"] = hitung.get("conn", 0) + 1
                cid = f"conn{hitung['conn']}"
                links[cid] = {"id": cid, "tipe": "sambung", "label": "",
                              "dari": gid, "ke": nid, "params": {}}
        data["versi"] = 2

    for n in nodes.values():
        isi = param_default(n["tipe"])
        isi.update(n["params"])
        n["params"] = isi
    for l in links.values():
        if l["tipe"] == "line":
            isi = param_default("line")
            isi.update(l["params"])
            l["params"] = isi
    return data

class Proyek:
    def __init__(self):
        self.kosongkan()

    def kosongkan(self):
        self.nodes = {}
        self.links = {}
        self._hitung = {}

    def _nomor(self, jenis):
        """Nomor terkecil yang belum dipakai.

        Nomor milik komponen yang sudah dihapus dipakai lagi, sehingga penamaan
        tetap urut (mis. hapus Bus 1 lalu tambah bus baru -> tetap Bus 1).
        """
        pola = re.compile(rf"^{re.escape(jenis)}(\d+)$")
        dipakai = set()
        for kumpulan in (self.nodes, self.links):
            for kunci in kumpulan:
                cocok = pola.match(kunci)
                if cocok:
                    dipakai.add(int(cocok.group(1)))
        n = 1
        while n in dipakai:
            n += 1
        self._hitung[jenis] = max(self._hitung.get(jenis, 0), n)
        return n

    def tambah_node(self, tipe, x, y, label=None, **params):
        if tipe not in TIPE_NODE:
            raise ValueError(f"Tipe komponen tidak dikenal: {tipe}")
        n = self._nomor(tipe)
        nid = f"{tipe}{n}"
        isi = param_default(tipe)
        isi.update(params)
        self.nodes[nid] = {
            "id": nid,
            "tipe": tipe,
            "label": label or f"{PREFIX[tipe]} {n}",
            "x": float(x),
            "y": float(y),
            "params": isi,
        }
        return nid

    def hapus_node(self, nid):
        for lid in [l["id"] for l in self._link_node(nid)]:
            self.links.pop(lid, None)
        self.nodes.pop(nid, None)

    def _link_node(self, nid):
        return [l for l in self.links.values() if nid in (l["dari"], l["ke"])]

    def bus_terhubung(self, nid):
        """Daftar id bus yang tersambung langsung ke komponen ini."""
        hasil = []
        for l in self._link_node(nid):
            lain = l["ke"] if l["dari"] == nid else l["dari"]
            if self.nodes[lain]["tipe"] == "bus":
                hasil.append(lain)
        return hasil

    def komponen_di_bus(self, bus_id, tipe):
        """Daftar node bertipe `tipe` (load / gen / grid / trafo) yang tersambung ke bus."""
        return [n for n in self.nodes.values()
                if n["tipe"] == tipe and bus_id in self.bus_terhubung(n["id"])]

    def tambah_link(self, dari, ke, port_dari=None, port_ke=None, **params):
        if dari not in self.nodes or ke not in self.nodes:
            raise ValueError("Komponen tidak ditemukan.")
        if dari == ke:
            raise ValueError("Tidak bisa menghubungkan komponen ke dirinya sendiri.")
        ta, tb = self.nodes[dari]["tipe"], self.nodes[ke]["tipe"]
        if "bus" not in (ta, tb):
            raise ValueError("Hubungkan komponen ke sebuah bus.")
        for l in self.links.values():
            if {l["dari"], l["ke"]} == {dari, ke}:
                raise ValueError("Kedua komponen sudah terhubung.")
        for nid, tipe in ((dari, ta), (ke, tb)):
            batas = BATAS_SAMBUNGAN.get(tipe)
            if batas and len(self._link_node(nid)) >= batas:
                raise ValueError(
                    f"{self.nodes[nid]['label']} sudah mencapai batas sambungan ({batas})."
                )

        if ta == "bus" and tb == "bus":
            n = self._nomor("line")
            lid, tipe, label = f"line{n}", "line", f"Line {n}"
            isi = param_default("line")
            isi.update(params)
        else:
            n = self._nomor("conn")
            lid, tipe, label, isi = f"conn{n}", "sambung", "", {}
        self.links[lid] = {
            "id": lid,
            "tipe": tipe,
            "label": label,
            "dari": dari,
            "ke": ke,
            "params": isi,
        }
        if port_dari is not None:
            self.links[lid]["port_dari"] = str(port_dari)
        if port_ke is not None:
            self.links[lid]["port_ke"] = str(port_ke)
        return lid

    def hapus_link(self, lid):
        self.links.pop(lid, None)

    def _cari(self, id_):
        """Komponen (node atau link) dengan id ini, atau None."""
        return self.nodes.get(id_) or self.links.get(id_)

    def sejenis(self, id_):
        """Id komponen lain bertipe sama (misalnya semua Line selain yang ini)."""
        asal = self._cari(id_)
        if asal is None or not asal["params"]:
            return []
        semua = list(self.nodes.values()) + list(self.links.values())
        return [e["id"] for e in semua if e["tipe"] == asal["tipe"] and e["id"] != id_]

    def salin_parameter(self, sumber_id, target_ids, kunci):
        """Salin nilai parameter `kunci` dari komponen sumber ke komponen tujuan.

        Tujuan harus bertipe sama dengan sumber. Semua tujuan diperiksa dulu, jadi kalau ada
        yang salah tidak ada yang berubah. Mengembalikan jumlah komponen yang nilainya berubah.
        """
        sumber = self._cari(sumber_id)
        if sumber is None:
            raise ValueError("Komponen sumber tidak ditemukan.")
        kunci = [k for k in kunci if k in sumber["params"]]
        tujuan = []
        for tid in target_ids:
            if tid == sumber_id:
                continue
            t = self._cari(tid)
            if t is None:
                raise ValueError("Komponen tujuan tidak ditemukan.")
            if t["tipe"] != sumber["tipe"]:
                raise ValueError(f"{t['label']} tidak sejenis dengan {sumber['label']}.")
            tujuan.append(t)
        berubah = 0
        for t in tujuan:
            beda = False
            for k in kunci:
                if t["params"].get(k) != sumber["params"][k]:
                    t["params"][k] = sumber["params"][k]
                    beda = True
            berubah += beda
        return berubah

    def jumlah(self):
        """Jumlah tiap jenis komponen: bus, grid, load, gen, trafo, line."""
        h = {t: 0 for t in TIPE_NODE}
        h["line"] = 0
        for n in self.nodes.values():
            h[n["tipe"]] += 1
        for l in self.links.values():
            if l["tipe"] == "line":
                h["line"] += 1
        return h

    def ringkas_teks(self):
        """Contoh: '3 bus, 2 line, 2 beban, 1 PV'. Kosong jika belum ada komponen."""
        j = self.jumlah()
        urut = [("bus", "bus"), ("line", "line"), ("trafo", "trafo"),
                ("load", "beban"), ("gen", "PV"), ("grid", "grid")]
        return ", ".join(f"{j[k]} {nama}" for k, nama in urut if j[k])

    def to_dict(self):
        return {
            "versi": VERSI,
            "nodes": self.nodes,
            "links": self.links,
            "hitung": self._hitung,
        }

    def isi_dari(self, data):
        data = _migrasi(data)
        self.kosongkan()
        self.nodes = dict(data["nodes"])
        self.links = dict(data["links"])
        self._hitung = dict(data.get("hitung", {}))

    def simpan(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    def buka(self, path):
        with open(path, "r", encoding="utf-8") as f:
            self.isi_dari(json.load(f))
