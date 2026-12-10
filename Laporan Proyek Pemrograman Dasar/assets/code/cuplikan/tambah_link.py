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
