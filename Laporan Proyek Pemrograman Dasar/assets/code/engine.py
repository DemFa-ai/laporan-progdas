"""Engine: mengubah Proyek menjadi jaringan pandapower, menjalankan power flow,
lalu mengembalikan hasil sebagai dict biasa (tanpa GUI).

hasil = {
  "bus":   {id_bus:   {"vm": pu, "va": derajat}},
  "line":  {id_line:  {"loading": %, "p_mw": MW, "q_mvar": MVAr, "rugi_kw": kW, "i_ka": kA}},
  "trafo": {id_trafo: {"loading": %, "p_mw": MW, "q_mvar": MVAr, "rugi_kw": kW}},
  "grid":  {id_grid:  {"p_mw": MW, "q_mvar": MVAr}},
  "gen":   {id_gen:   {"p_mw": MW, "q_mvar": MVAr}},
  "load":  {id_load:  {"p_mw": MW, "q_mvar": MVAr}},
  "ringkas": {"vmin", "vmaks", "loading_maks", "rugi_total_kw", "rugi_persen",
              "beban_mw", "gen_mw", "grid_mw", "grid_mvar"},
}
Nilai yang tidak terhitung (misalnya bus terisolasi) bernilai None.

pandapower baru diimpor saat power flow dijalankan, jadi validasi() bisa dipakai
dan dites tanpa pandapower.
"""
import math

def _f(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x

def _jumlah(seri):
    return float(seri.fillna(0).sum())

def validasi(proj):
    """Kembalikan daftar pesan galat. Daftar kosong berarti model siap dijalankan."""
    galat = []
    buses = [n for n in proj.nodes.values() if n["tipe"] == "bus"]
    if not buses:
        return ["Belum ada bus."]

    grids = [n for n in proj.nodes.values() if n["tipe"] == "grid"]
    if not grids:
        galat.append("Tambahkan minimal satu Grid (sumber) lalu hubungkan ke sebuah bus.")

    for b in buses:
        if b["params"]["vn_kv"] <= 0:
            galat.append(f"{b['label']}: tegangan nominal harus lebih besar dari 0.")

    for n in proj.nodes.values():
        t, label = n["tipe"], n["label"]
        if t in ("grid", "load", "gen") and len(proj.bus_terhubung(n["id"])) != 1:
            galat.append(f"{label} harus terhubung ke tepat satu bus.")
        if t == "grid" and n["params"]["vm_pu"] <= 0:
            galat.append(f"{label}: tegangan sumber harus lebih besar dari 0.")
        if t == "trafo":
            bs = proj.bus_terhubung(n["id"])
            if len(bs) != 2:
                galat.append(f"{label} harus terhubung ke tepat dua bus.")
            elif proj.nodes[bs[0]]["params"]["vn_kv"] == proj.nodes[bs[1]]["params"]["vn_kv"]:
                galat.append(
                    f"{label}: kedua bus punya tegangan nominal sama. "
                    "Atur tegangan agar sisi HV dan LV berbeda."
                )
            p = n["params"]
            if p["sn_mva"] <= 0:
                galat.append(f"{label}: daya nominal harus lebih besar dari 0.")
            if not (p["vk_percent"] > p["vkr_percent"] >= 0):
                galat.append(f"{label}: vk harus lebih besar dari vkr, dan vkr tidak boleh negatif.")

    for l in proj.links.values():
        if l["tipe"] != "line":
            continue
        p, nama = l["params"], l["label"]
        if p["length_km"] <= 0:
            galat.append(f"{nama}: panjang harus lebih besar dari 0.")
        if p["max_i_ka"] <= 0:
            galat.append(f"{nama}: arus maksimum harus lebih besar dari 0.")
        if p["r_ohm_per_km"] < 0 or p["x_ohm_per_km"] < 0:
            galat.append(f"{nama}: R dan X tidak boleh negatif.")
        a, b = proj.nodes[l["dari"]], proj.nodes[l["ke"]]
        if a["params"]["vn_kv"] != b["params"]["vn_kv"]:
            galat.append(
                f"{nama}: menghubungkan {a['label']} ({a['params']['vn_kv']:g} kV) dengan "
                f"{b['label']} ({b['params']['vn_kv']:g} kV). Saluran harus menghubungkan "
                "bus bertegangan sama; pakai trafo untuk beda tegangan."
            )

    bus_sumber = [proj.bus_terhubung(g["id"])[0] for g in grids
                  if len(proj.bus_terhubung(g["id"])) == 1]
    if bus_sumber:
        tetangga = {b["id"]: set() for b in buses}
        for l in proj.links.values():
            if l["tipe"] == "line":
                tetangga[l["dari"]].add(l["ke"])
                tetangga[l["ke"]].add(l["dari"])
        for n in proj.nodes.values():
            if n["tipe"] == "trafo":
                bs = proj.bus_terhubung(n["id"])
                if len(bs) == 2:
                    tetangga[bs[0]].add(bs[1])
                    tetangga[bs[1]].add(bs[0])
        terjangkau = set()
        antrean = list(bus_sumber)
        while antrean:
            cur = antrean.pop()
            if cur in terjangkau:
                continue
            terjangkau.add(cur)
            antrean.extend(tetangga[cur] - terjangkau)
        for b in buses:
            if b["id"] not in terjangkau:
                galat.append(f"{b['label']} tidak terhubung ke sumber (Grid).")
    return galat

def bangun_net(proj):
    import pandapower as pp

    net = pp.create_empty_network()
    peta = {k: {} for k in ("bus", "line", "trafo", "grid", "load", "gen")}

    for n in proj.nodes.values():
        if n["tipe"] == "bus":
            peta["bus"][n["id"]] = pp.create_bus(
                net, vn_kv=n["params"]["vn_kv"], name=n["label"])

    for l in proj.links.values():
        if l["tipe"] != "line":
            continue
        p = l["params"]
        peta["line"][l["id"]] = pp.create_line_from_parameters(
            net,
            from_bus=peta["bus"][l["dari"]],
            to_bus=peta["bus"][l["ke"]],
            length_km=p["length_km"],
            r_ohm_per_km=p["r_ohm_per_km"],
            x_ohm_per_km=p["x_ohm_per_km"],
            c_nf_per_km=p["c_nf_per_km"],
            max_i_ka=p["max_i_ka"],
            name=l["label"],
        )

    for n in proj.nodes.values():
        t, p = n["tipe"], n["params"]
        if t in ("grid", "load", "gen"):
            bus = peta["bus"][proj.bus_terhubung(n["id"])[0]]
            if t == "grid":
                peta["grid"][n["id"]] = pp.create_ext_grid(
                    net, bus=bus, vm_pu=p["vm_pu"], name=n["label"])
            elif t == "load":
                peta["load"][n["id"]] = pp.create_load(
                    net, bus=bus, p_mw=p["p_mw"], q_mvar=p["q_mvar"], name=n["label"])
            else:
                peta["gen"][n["id"]] = pp.create_sgen(
                    net, bus=bus, p_mw=p["p_mw"], q_mvar=p["q_mvar"], name=n["label"])
        elif t == "trafo":
            bs = sorted(proj.bus_terhubung(n["id"]),
                        key=lambda b: proj.nodes[b]["params"]["vn_kv"], reverse=True)
            hv, lv = bs[0], bs[1]
            peta["trafo"][n["id"]] = pp.create_transformer_from_parameters(
                net,
                hv_bus=peta["bus"][hv],
                lv_bus=peta["bus"][lv],
                sn_mva=p["sn_mva"],
                vn_hv_kv=proj.nodes[hv]["params"]["vn_kv"],
                vn_lv_kv=proj.nodes[lv]["params"]["vn_kv"],
                vkr_percent=p["vkr_percent"],
                vk_percent=p["vk_percent"],
                pfe_kw=0.0,
                i0_percent=0.0,
                name=n["label"],
            )
    return net, peta

def kumpulkan_hasil(net, peta):
    hasil = {k: {} for k in ("bus", "line", "trafo", "grid", "gen", "load")}
    for bid, idx in peta["bus"].items():
        hasil["bus"][bid] = {
            "vm": _f(net.res_bus.at[idx, "vm_pu"]),
            "va": _f(net.res_bus.at[idx, "va_degree"]),
        }
    for lid, idx in peta["line"].items():
        hasil["line"][lid] = {
            "loading": _f(net.res_line.at[idx, "loading_percent"]),
            "p_mw": _f(net.res_line.at[idx, "p_from_mw"]),
            "q_mvar": _f(net.res_line.at[idx, "q_from_mvar"]),
            "rugi_kw": (_f(net.res_line.at[idx, "pl_mw"]) or 0.0) * 1000,
            "i_ka": _f(net.res_line.at[idx, "i_ka"]),
        }
    for tid, idx in peta["trafo"].items():
        hasil["trafo"][tid] = {
            "loading": _f(net.res_trafo.at[idx, "loading_percent"]),
            "p_mw": _f(net.res_trafo.at[idx, "p_hv_mw"]),
            "q_mvar": _f(net.res_trafo.at[idx, "q_hv_mvar"]),
            "rugi_kw": (_f(net.res_trafo.at[idx, "pl_mw"]) or 0.0) * 1000,
        }
    for gid, idx in peta["grid"].items():
        hasil["grid"][gid] = {
            "p_mw": _f(net.res_ext_grid.at[idx, "p_mw"]),
            "q_mvar": _f(net.res_ext_grid.at[idx, "q_mvar"]),
        }
    for gid, idx in peta["gen"].items():
        hasil["gen"][gid] = {
            "p_mw": _f(net.res_sgen.at[idx, "p_mw"]),
            "q_mvar": _f(net.res_sgen.at[idx, "q_mvar"]),
        }
    for lid, idx in peta["load"].items():
        hasil["load"][lid] = {
            "p_mw": _f(net.res_load.at[idx, "p_mw"]),
            "q_mvar": _f(net.res_load.at[idx, "q_mvar"]),
        }

    vm = [r["vm"] for r in hasil["bus"].values() if r["vm"] is not None]
    loading = [r["loading"] for k in ("line", "trafo")
               for r in hasil[k].values() if r["loading"] is not None]
    rugi_kw = (_jumlah(net.res_line.pl_mw) + _jumlah(net.res_trafo.pl_mw)) * 1000
    grid_mw = _jumlah(net.res_ext_grid.p_mw)
    gen_mw = _jumlah(net.res_sgen.p_mw)
    pembangkitan = grid_mw + gen_mw
    hasil["ringkas"] = {
        "vmin": min(vm) if vm else None,
        "vmaks": max(vm) if vm else None,
        "loading_maks": max(loading) if loading else 0.0,
        "rugi_total_kw": rugi_kw,
        "rugi_persen": rugi_kw / 1000 / pembangkitan * 100 if pembangkitan > 1e-9 else 0.0,
        "beban_mw": _jumlah(net.res_load.p_mw),
        "gen_mw": gen_mw,
        "grid_mw": grid_mw,
        "grid_mvar": _jumlah(net.res_ext_grid.q_mvar),
    }
    return hasil

def jalankan(proj):
    """Kembalikan (ok, pesan, hasil)."""
    galat = validasi(proj)
    if galat:
        return False, "\n".join(galat), {}
    try:
        import pandapower as pp
        from pandapower.auxiliary import LoadflowNotConverged
    except ImportError:
        return False, ("Paket pandapower belum terpasang. "
                       "Jalankan: pip install -r requirements.txt"), {}
    try:
        net, peta = bangun_net(proj)
        pp.runpp(net)
    except LoadflowNotConverged:
        return False, (
            "Power flow tidak konvergen. Periksa beban yang terlalu besar, "
            "saluran terlalu panjang, atau tegangan nominal yang tidak cocok."
        ), {}
    except Exception as e:
        return False, f"Gagal menjalankan pandapower: {e}", {}
    return True, "Power flow konvergen.", kumpulkan_hasil(net, peta)
