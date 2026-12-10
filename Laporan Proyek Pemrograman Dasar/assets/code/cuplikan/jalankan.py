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
