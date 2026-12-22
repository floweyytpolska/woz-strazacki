"""Czopy i gniazda laczace czesci, oraz kupon do sprawdzenia pasowania."""
from __future__ import annotations

from mathutils import Vector

from . import geom


def _pin(point: Vector, axis: Vector, radius: float, length: float,
         overlap: float, chamfer: float):
    obj = geom.revolve([(0, -overlap), (radius, -overlap), (radius, length - chamfer),
                        (radius - chamfer, length), (0, length)], 32, "czop")
    return geom.place_along(obj, point, axis)


def _socket(point: Vector, axis: Vector, radius: float, depth: float,
            mouth: float = 0.35, up=None):
    if up is not None:   # poziomy otwor: ksztalt lzy, czubek do gory wydruku
        return geom.teardrop(point - axis * 0.5, point + axis * depth, radius, up)
    obj = geom.revolve([(0, -0.5), (radius + mouth, -0.5), (radius + mouth, 0),
                        (radius, mouth), (radius, depth), (0, depth)], 32, "gniazdo")
    return geom.place_along(obj, point, axis)


def joint(male, female, point, axis, diameter: float = 3.0, length: float = 3.0,
          clearance: float = 0.2, overlap: float = 0.8, up=None) -> None:
    """Dodaje czop do `male` i gniazdo w `female`.

    point: srodek czopa na plaszczyznie styku, axis: od `male` w glab `female`.
    clearance to luz na strone (promien gniazda = promien czopa + luz).
    Gniazdo jest o 0,4 mm glebsze niz czop, wejscie ma fazke na "stope slonia".
    """
    point, axis = Vector(point), Vector(axis).normalized()
    if male is not None:
        geom.union(male, [_pin(point, axis, diameter / 2, length, overlap, 0.4)])
    if female is not None:
        geom.difference(female, [_socket(point, axis, diameter / 2 + clearance,
                                         length + 0.4, up=up)])


def square_joint(male, female, point, axis, side: float = 1.4, length: float = 2.5,
                 clearance: float = 0.2, overlap: float = 0.6) -> None:
    """Kwadratowy czop dla drobiazgow drukowanych na plasko (os wzdluz X, Y lub Z)."""
    point, axis = Vector(point), Vector(axis).normalized()

    def block(half: float, start: float, end: float):
        lo, hi = point + axis * start, point + axis * end
        bounds = []
        for i in range(3):
            if abs(axis[i]) > 0.99:
                bounds += sorted((lo[i], hi[i]))
            else:
                bounds += [point[i] - half, point[i] + half]
        return geom.box(*bounds)

    if male is not None:
        geom.union(male, [block(side / 2, -overlap, length)])
    if female is not None:
        geom.difference(female, [block(side / 2 + clearance, -0.5, length + 0.4)])


def d_rod(x: float, y0: float, y1: float, z: float, diameter: float = 3.0,
          flat: float = 0.4, name: str = "os"):
    """Os wzdluz Y ze splaszczonym spodem - drukuje sie lezaco bez podpor."""
    radius = diameter / 2
    rod = geom.cylinder((x, y0, z), (x, y1, z), radius, 32, name=name)
    cut = geom.box(x - radius - 1, x + radius + 1, y0 - 1, y1 + 1,
                   z - radius - 1, z - radius + flat)
    return geom.difference(rod, [cut])


def fit_coupon(clearances=(0.1, 0.15, 0.2, 0.25, 0.3), diameter: float = 3.0,
               length: float = 3.0):
    """Plytka z gniazdami o roznych luzach i osobny czop: wydruk testowy.

    Liczba naciec przy gniezdzie = numer gniazda (1 = najmniejszy luz).
    """
    pitch = diameter + 5.0
    width = pitch * len(clearances)
    plate = geom.box(0, width, 0, 11.0, 0, length + 1.6, "kupon_plytka")
    for index, clearance in enumerate(clearances):
        centre = Vector((pitch * (index + 0.5), 6.5, length + 1.6))
        geom.difference(plate, [_socket(centre, Vector((0, 0, -1)),
                                        diameter / 2 + clearance, length + 0.4)])
        ticks = [geom.box(centre.x - index * 0.6 + k * 1.2 - 0.3,
                          centre.x - index * 0.6 + k * 1.2 + 0.3,
                          -0.5, 1.6, length + 1.0, length + 2.2) for k in range(index + 1)]
        geom.difference(plate, ticks)
    handle = geom.box(0, 8.0, -12.0, -6.0, 0, 3.0, "kupon_czop")
    joint(handle, None, (4.0, -9.0, 3.0), (0, 0, 1), diameter, length)
    plate.name = "kupon_plytka"
    handle.name = "kupon_czop"
    return plate, handle
