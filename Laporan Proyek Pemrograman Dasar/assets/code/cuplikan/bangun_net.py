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
