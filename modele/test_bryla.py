"""BRYLA TESTOWA (nie prawdziwy woz): sprawdza podzial, czopy, rowki i eksport.

Uklad: przod w -X (x = 0 to przedni zderzak), lewy bok w -Y, ziemia z = 0.
Rozklad na czesci jest taki, by kazda drukowala sie bez podpor.
"""
from __future__ import annotations

from bl import czopy, geom
from bl.budowa import Context, Part

RED, BLACK, SILVER, BLUE, RUBBER = "#B0121A", "#26282B", "#C9CCD1", "#1747C0", "#17181A"


def build(ctx: Context) -> list[Part]:
    w = ctx.params["wymiary"]
    mm = ctx.mm
    clear = float(ctx.printer["luz_czopa"])
    groove = float(ctx.printer["rowek_gleb"])
    groove_w = float(ctx.printer["rowek_szer"])

    length, half = mm(w["dlugosc"]), mm(w["szerokosc"]) / 2
    roof, frame_top = mm(w["wysokosc_dachu"]), mm(w["gora_ramy"])
    front_x = mm(w["zwis_przedni"])
    rear_x = front_x + mm(w["rozstaw_osi"])
    cab_end = mm(w["dlugosc_kabiny"])
    body_start = cab_end + 2.0
    tyre_r, tyre_w = mm(w["opona_srednica"]) / 2, mm(w["opona_szerokosc"])
    front_w, rear_w = tyre_w, 2 * tyre_w + 0.4
    rail_y = 8.0

    wheels = {"przod": (front_x, front_w), "tyl": (rear_x, rear_w)}

    # ------------------------------------------------------------ podwozie
    frame_lo = frame_top - 6.0
    chassis = geom.box(12, length - 2, -rail_y, -2.5, frame_lo, frame_top)
    adds = [geom.box(12, length - 2, 2.5, rail_y, frame_lo, frame_top)]
    for x in (13, 44, 76, 122, length - 6):
        adds.append(geom.box(x, x + 3, -3, 3, frame_lo, frame_top))
    # Belki osi nie wystaja poza rame: podwozie drukuje sie odwrocone bez podpor,
    # a dalej do kol siega juz sama os.
    for x, _width in wheels.values():
        adds.append(geom.box(x - 3.25, x + 3.25, -rail_y, rail_y, tyre_r - 3.25, tyre_r + 3.25))
        for side in (-1, 1):
            adds.append(geom.box(x - 3.25, x + 3.25, side * 2.6, side * rail_y,
                                 tyre_r + 2.5, frame_lo + 0.5))
    adds.append(geom.box(62, 80, -half + 2, -rail_y + 0.5, frame_top - 12, frame_top))  # zbiornik
    adds.append(geom.box(length - 5, length - 1, -half + 1, half - 1, frame_top - 10, frame_top))
    geom.union(chassis, adds)
    for x, _width in wheels.values():   # otwory na osie, lza "do gory" wydruku (-Z)
        geom.difference(chassis, [geom.teardrop((x, -rail_y - 1, tyre_r), (x, rail_y + 1, tyre_r),
                                                1.5 + clear, up=(0, 0, -1))])

    # ------------------------------------------------------------ kabina
    z_low, z_ws, lean = mm(650), mm(2000), mm(180)
    profile = [(0, z_low), (cab_end, z_low), (cab_end, roof), (lean, roof), (0, z_ws)]
    cab = geom.prism(geom.round_polygon(profile, [1.2, 0, 1.2, 3.0, 2.0], bed=(0, 1)),
                     -half, half, "Y", "kabina")     # drukowana dachem do stolu
    cuts = [geom.box(11.8, cab_end + 1, -rail_y - clear, rail_y + clear, -1, frame_top),
            geom.cylinder((front_x, -half - 1, tyre_r), (front_x, half + 1, tyre_r),
                          tyre_r + 1.0, 64)]

    def slope(z):
        return lean * (z - z_ws) / (roof - z_ws)

    za, zb = z_ws + 3.0, roof - 3.5
    cuts.append(geom.prism([(slope(za) - 3, za - 3.6), (slope(za) + 0.6, za),
                            (slope(zb) + 0.6, zb), (slope(zb) - 3, zb + 3.6)],
                           -half + 3, half - 3, "Y"))     # szyba czolowa, skosy 45 st.
    for side in (-1, 1):
        face = side * half
        for x0, x1 in ((7.0, 27.0), (33.0, 52.0)):
            cuts.append(geom.recess("Y", face, side, x0 + 2.0, x1 - 2.0, 42.5, 53.5))
            cuts += geom.panel_grooves("Y", face, side, x0, x1, 24, 56, groove_w, groove)
    cuts += geom.shutter_grooves("X", 0.0, -1, -16, 16, 27, 37, pitch=2.0)
    geom.difference(cab, cuts)

    # ------------------------------------------------------------ zabudowa
    body = geom.prism(geom.round_polygon([(body_start, frame_top), (length, frame_top),
                                          (length, roof), (body_start, roof)],
                                         [0, 0, 1.0, 1.0], bed=(0, 1)), -half, half, "Y", "zabudowa")
    geom.union(body, [geom.box(68, 92, half - 9, half, frame_top - 8, frame_top + 0.5)])
    cuts = []
    for x, width in (wheels["tyl"],):
        for side in (-1, 1):
            cuts.append(geom.cylinder((x, side * (half - 0.2 - width - 1.0), tyre_r),
                                      (x, side * (half + 1), tyre_r), tyre_r + 1.0, 64))
    for side in (-1, 1):
        face = side * half
        for x0, x1, z0 in ((body_start + 2.5, 92.0, 26.0), (94.5, 119.5, 36.0),
                           (122.0, length - 2.5, 26.0)):
            cuts += geom.compartment("Y", face, side, x0, x1, z0, roof - 3, groove_w, groove)
    cuts += geom.compartment("X", length, 1, -half + 4, half - 4, 27, roof - 3, groove_w, groove)
    geom.difference(body, cuts)

    # czopy kabiny i zabudowy (w dol), gniazda w ramie
    for part, xs in ((cab, (16.0, 50.0)), (body, (body_start + 8, length - 12))):
        for x in xs:
            for side in (-1, 1):
                czopy.joint(part, chassis, (x, side * 5.25, frame_top), (0, 0, -1),
                            2.4, 3.0, clear)

    parts = [Part("podwozie", chassis, BLACK), Part("kabina", cab, RED),
             Part("zabudowa", body, RED)]

    # ------------------------------------------------------------ kola i osie
    rods = []
    for label, (x, width) in wheels.items():
        inner = half - 0.2 - width
        for tag, side in (("L", -1), ("P", 1)):
            rim = tyre_r * 0.58
            profile = [(0, 0), (tyre_r - 0.7, 0), (tyre_r, 0.7)]
            if label == "tyl":
                profile += [(tyre_r, width / 2 - 0.8), (tyre_r - 0.8, width / 2),
                            (tyre_r, width / 2 + 0.8)]
            profile += [(tyre_r, width - 0.7), (tyre_r - 0.7, width), (rim, width),
                        (rim - 0.6, width - 1.4), (2.6, width - 1.4), (2.0, width - 0.4),
                        (0, width - 0.4)]
            wheel = geom.revolve(profile, 72, f"kolo_{label}_{tag}")
            geom.place_along(wheel, (x, side * inner, tyre_r), (0, side, 0))
            czopy.joint(None, wheel, (x, side * inner, tyre_r), (0, side, 0), 3.0, 3.0, clear)
            parts.append(Part(f"kolo_{label}_{tag}", wheel, RUBBER))
            ctx.points[f"kolo_{label}_{tag}_srodek"] = [x, side * (half - 0.2), tyre_r]
            ctx.points[f"kolo_{label}_{tag}_ziemia"] = [x, side * (half - 0.2), 0]
        rods.append(czopy.d_rod(x, -inner - 3.0, inner + 3.0, tyre_r, name=f"os_{label}"))
    axles = rods[0]
    geom.union(axles, rods[1:])
    parts.append(Part("osie", axles, SILVER, loose=True))

    # ------------------------------------------------------------ drabina (z czopami)
    rails_z = (roof + 2.0, roof + 3.4)
    ladder = geom.box(body_start + 4, length - 4, -6.7, -5.3, *rails_z)
    adds = [geom.box(body_start + 4, length - 4, 5.3, 6.7, *rails_z)]
    x = body_start + 7
    while x < length - 5:
        adds.append(geom.box(x, x + 1.2, -6, 6, *rails_z))
        x += 6.0
    pads = [(px, side * 6.0) for px in (body_start + 12, length - 14) for side in (-1, 1)]
    for px, py in pads:
        adds.append(geom.box(px - 1.7, px + 1.7, py - 1.7, py + 1.7, roof, rails_z[0] + 0.5))
    geom.union(ladder, adds)
    for px, py in pads:
        czopy.joint(ladder, body, (px, py, roof), (0, 0, -1), 1.8, 2.4, clear)
    parts.append(Part("drabina", ladder, SILVER))

    # ------------------------------------------------------------ belka sygnalowa
    bar = geom.prism(geom.round_polygon([(6, roof), (13, roof), (13, roof + 3.6), (6, roof + 3.6)],
                                        [0, 0, 1.4, 1.4]), -16, 16, "Y", "belka")
    for side in (-1, 1):
        czopy.joint(bar, cab, (9.5, side * 10, roof), (0, 0, -1), 2.0, 2.4, clear)
    parts.append(Part("belka", bar, BLUE))

    # ------------------------------------------------------------ lusterka (plaskie)
    arm = ctx.thick(40) + 0.2
    mirrors = []
    for side in (-1, 1):
        x0, x1 = 3.9, 3.9 + arm      # dalej od czola, by sciana przy gniezdzie byla >= 1,2
        mirror = geom.box(x0, x1, side * half, side * (half + 5.0), 50.0, 50.0 + arm)
        geom.union(mirror, [geom.box(x0, x1, side * (half + 3.0), side * (half + 6.5), 39.0, 51.0),
                            geom.box(x0, x1, side * half, side * (half + 3.5), 40.0, 40.0 + arm)])
        for z in (40.0 + arm / 2, 50.0 + arm / 2):
            czopy.square_joint(mirror, cab, ((x0 + x1) / 2, side * half, z), (0, -side, 0),
                               arm, 2.0, clear)
        mirrors.append(mirror)
    geom.union(mirrors[0], mirrors[1:])
    parts.append(Part("lusterka", mirrors[0], BLACK, loose=True))

    for tag, side in (("L", -1), ("P", 1)):
        ctx.points[f"kabina_przod_dol_{tag}"] = [0, side * half, z_low]
        ctx.points[f"kabina_przod_gora_{tag}"] = [lean, side * half, roof]
        ctx.points[f"zabudowa_tyl_dol_{tag}"] = [length, side * half, frame_top]
        ctx.points[f"zabudowa_tyl_gora_{tag}"] = [length, side * half, roof]
    return parts
