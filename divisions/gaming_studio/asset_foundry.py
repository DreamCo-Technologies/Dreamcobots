"""Deterministic original low-poly creator props, independent of game runtime.

Assets are visual models, not operational vehicles, animal AI, safety certifications,
or functioning course simulations. All units are approximate meters.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

Vec3 = tuple[float, float, float]
RGB = tuple[float, float, float]
BLUE = (0.12, 0.43, 0.64)
DARK = (0.12, 0.15, 0.19)
METAL = (0.58, 0.63, 0.67)
GOLD = (0.86, 0.53, 0.14)
GREEN = (0.25, 0.53, 0.32)
RED = (0.72, 0.18, 0.17)
WOOD = (0.56, 0.37, 0.21)
GLASS = (0.26, 0.52, 0.66)


@dataclass(frozen=True)
class Asset:
    category: str
    name: str
    shape: str
    size: Vec3
    color: RGB


# Original authored prop recipes; not an occupation taxonomy or a rights certification.
def _catalog() -> tuple[Asset, ...]:
    entries: list[Asset] = []

    def group(category, rows):
        entries.extend(Asset(category, *row) for row in rows)

    group(
        "vehicles",
        [
            ("compact_sedan", "car", (1.8, 1.45, 4.3), BLUE),
            ("sports_coupe", "car", (1.9, 1.2, 4.4), RED),
            ("police_interceptor", "car", (2, 1.65, 5), DARK),
            ("ambulance_icu", "van", (2.3, 2.8, 6), RED),
            ("fire_engine_ladder", "truck", (2.5, 3.1, 8), RED),
            ("semi_tractor_trailer", "truck", (2.55, 3.7, 12), BLUE),
            ("box_delivery_van", "van", (2.1, 2.6, 5.4), METAL),
            ("pickup_utility_truck", "pickup", (2.1, 1.85, 5.5), GREEN),
            ("excavator_heavy", "excavator", (3, 3.2, 5.7), GOLD),
            ("counterbalance_forklift", "forklift", (1.25, 2.3, 2.9), GOLD),
            ("agricultural_tractor", "tractor", (1.9, 2.5, 3.6), GREEN),
            ("city_transit_bus", "van", (2.55, 3.2, 10.5), BLUE),
            ("cargo_container_ship", "ship", (8, 6, 22), RED),
            ("regional_turboprop_aircraft", "plane", (16, 3.8, 13), METAL),
            ("electric_scooter", "scooter", (0.55, 1.2, 1.1), GREEN),
        ],
    )
    group(
        "animals",
        [
            ("companion_dog", "quadruped", (0.3, 0.62, 0.85), WOOD),
            ("companion_cat", "quadruped", (0.21, 0.34, 0.48), METAL),
            ("working_k9_patrol", "quadruped", (0.34, 0.8, 1.05), DARK),
            ("dairy_cattle", "quadruped", (0.72, 1.5, 2.2), METAL),
            ("beef_cattle", "quadruped", (0.85, 1.6, 2.3), WOOD),
            ("quarter_horse", "quadruped", (0.65, 1.7, 2.2), WOOD),
            ("poultry_flock", "bird", (0.25, 0.42, 0.42), GOLD),
            ("honeybee_apiary", "insect", (0.09, 0.07, 0.12), GOLD),
            ("whitetail_deer", "quadruped", (0.44, 1.2, 1.4), WOOD),
            ("red_tailed_hawk", "bird", (0.9, 0.5, 0.6), WOOD),
            ("freshwater_trout", "fish", (0.12, 0.21, 0.45), BLUE),
            ("veterinary_patient_equine", "quadruped", (0.68, 1.75, 2.35), METAL),
        ],
    )
    group(
        "tools_and_machines",
        [
            (name, shape, size, color)
            for name, shape, size, color in [
                ("total_station", "tripod", (0.65, 1.4, 0.65), GOLD),
                ("floor_jack", "jack", (0.45, 0.18, 0.72), BLUE),
                ("lug_wrench", "cross_wrench", (0.4, 0.045, 0.4), METAL),
                ("wheel_wedges", "wheel_wedge", (0.2, 0.16, 0.28), GOLD),
                ("engine_air_filter", "filter", (0.25, 0.07, 0.32), METAL),
                ("desktop_computer", "desktop", (0.65, 0.65, 0.52), DARK),
                ("laptop_computer", "laptop", (0.36, 0.23, 0.25), METAL),
                ("tablet_computer", "slate", (0.19, 0.25, 0.015), DARK),
                ("smartphone", "slate", (0.075, 0.15, 0.012), BLUE),
                ("digital_camera", "camera", (0.13, 0.09, 0.12), DARK),
                ("desktop_printer", "printer", (0.42, 0.23, 0.35), METAL),
                ("calculator", "calculator", (0.09, 0.15, 0.02), DARK),
                ("cad_workstation", "screen", (0.6, 0.55, 0.25), BLUE),
                ("soil_penetrometer", "handle", (0.3, 0.95, 0.12), METAL),
                ("cnc_mill", "machine", (1.6, 1.8, 1.2), METAL),
                ("micrometer", "handle", (0.16, 0.15, 0.035), METAL),
                ("fea_simulator", "screen", (0.8, 0.65, 0.3), BLUE),
                ("oscilloscope", "screen", (0.45, 0.3, 0.35), DARK),
                ("lidar_rig", "tripod", (0.5, 1.1, 0.5), BLUE),
                ("ros2_controller", "panel", (0.25, 0.12, 0.2), GREEN),
                ("soldering_station", "panel", (0.24, 0.15, 0.19), DARK),
                ("obd2_scanner", "screen", (0.12, 0.21, 0.07), BLUE),
                ("two_post_lift", "rack", (2.8, 3.2, 1.5), BLUE),
                ("torque_wrench", "handle", (0.08, 0.48, 0.05), METAL),
                ("multimeter", "screen", (0.09, 0.18, 0.045), GOLD),
                ("manifold_gauge", "panel", (0.24, 0.2, 0.12), BLUE),
                ("vacuum_pump", "machine", (0.35, 0.24, 0.17), METAL),
                ("refrigerant_recovery_unit", "machine", (0.46, 0.31, 0.25), BLUE),
                ("conduit_bender", "handle", (0.12, 1.05, 0.13), METAL),
                ("insulation_tester", "screen", (0.13, 0.21, 0.07), GOLD),
                ("voltage_detector", "handle", (0.035, 0.17, 0.035), RED),
                ("wire_stripper", "handle", (0.075, 0.17, 0.025), RED),
                ("vital_signs_monitor", "screen", (0.34, 0.32, 0.24), GREEN),
                ("infusion_pump", "panel", (0.18, 0.28, 0.16), METAL),
                ("ehr_terminal", "screen", (0.47, 0.41, 0.27), DARK),
                ("ultrasound_scanner", "screen", (0.6, 1.15, 0.65), METAL),
                ("surgical_autoclave", "machine", (0.6, 0.52, 0.65), METAL),
                ("animal_scale", "panel", (1.15, 0.22, 0.6), METAL),
                ("eld_telematics", "screen", (0.2, 0.13, 0.05), DARK),
                ("air_brake_tester", "panel", (0.22, 0.16, 0.1), GOLD),
                ("pallet_jack", "rack", (0.65, 0.9, 1.4), GOLD),
                ("barcode_rf_scanner", "handle", (0.08, 0.18, 0.16), DARK),
                ("gpu_cluster", "rack", (0.8, 2.1, 0.95), DARK),
                ("dataset_sanitizer_terminal", "screen", (0.55, 0.45, 0.4), GREEN),
            ]
        ],
    )
    group(
        "osha_safety_equipment",
        [
            ("loto_breaker_lockout_station", "panel", (0.5, 0.65, 0.2), RED),
            ("ppe_rack", "rack", (1.1, 1.8, 0.5), GOLD),
            ("eyewash_station", "tripod", (0.55, 1.2, 0.55), GREEN),
            ("fall_arrest_harness_anchor", "rack", (0.8, 2.3, 0.7), GOLD),
            ("confined_space_gas_detector", "screen", (0.07, 0.14, 0.04), GOLD),
            ("fire_extinguisher_cabinet", "rack", (0.42, 0.8, 0.24), RED),
            ("safety_barrier_cone_kit", "cone", (0.36, 0.65, 0.36), GOLD),
            ("hazcom_kiosk", "screen", (0.65, 1.45, 0.52), BLUE),
        ],
    )
    group(
        "buildings_and_districts",
        [
            (name, "building", size, color)
            for name, size, color in [
                ("ai_college_lecture_hall", (18, 8, 12), METAL),
                ("automotive_repair_bay_lift", (12, 6, 18), BLUE),
                ("welding_and_cnc_fabrication_lab", (15, 5, 12), METAL),
                ("hospital_clinical_sim_ward", (22, 12, 18), METAL),
                ("veterinary_clinic_barn", (11, 6, 9), WOOD),
                ("global_shipping_container_port", (20, 7, 28), BLUE),
                ("automated_3pl_fulfillment_warehouse", (24, 9, 33), METAL),
                ("b2b_trade_networking_center", (15, 10, 18), BLUE),
                ("suburban_smart_home", (9, 6, 11), WOOD),
                ("downtown_highrise_apartment", (14, 31, 14), METAL),
                ("retail_electronics_storefront", (12, 5, 10), BLUE),
                ("police_precinct_dispatch", (15, 7, 15), DARK),
                ("fire_station_bay", (16, 8, 13), RED),
                ("hydroponic_vertical_farm", (10, 10, 10), GREEN),
            ]
        ],
    )
    group(
        "hobbies_and_hustles",
        [
            (name, shape, size, color)
            for name, shape, size, color in [
                ("mobile_auto_detailing", "bench", (1.2, 0.9, 0.6), BLUE),
                ("ecommerce_fulfillment", "rack", (1.5, 1.8, 0.5), WOOD),
                ("custom_3d_printing_farm", "machine", (0.58, 0.65, 0.6), METAL),
                ("indie_game_dev_studio", "bench", (1.6, 1, 0.67), DARK),
                ("woodworking_furniture_shop", "bench", (1.8, 0.95, 0.7), WOOD),
                ("urban_hydroponic_farming", "rack", (0.8, 1.55, 0.46), GREEN),
                ("music_beat_production", "bench", (1.45, 0.88, 0.6), DARK),
                ("photography_and_videography", "tripod", (0.6, 1.7, 0.6), DARK),
                ("thrift_flipping_and_refurb", "bench", (1.3, 0.92, 0.7), GOLD),
                ("freelance_web_and_ai_automation", "bench", (1.2, 0.96, 0.62), BLUE),
                ("food_truck_culinary_stand", "van", (2.2, 2.9, 5.6), GREEN),
                ("aquarium_aquascaping", "rack", (0.95, 1.25, 0.45), BLUE),
            ]
        ],
    )
    group(
        "college_course_labs",
        [
            (name, "bench", size, color)
            for name, size, color in [
                ("mathematics", (1.1, 0.8, 0.55), BLUE),
                ("physics", (1.2, 0.9, 0.65), METAL),
                ("chemistry", (1.3, 0.92, 0.7), GREEN),
                ("biology", (1.32, 0.96, 0.73), GREEN),
                ("reading_composition", (1.22, 0.81, 0.56), WOOD),
                ("world_history", (1.25, 0.83, 0.58), WOOD),
                ("computer_literacy", (1.42, 0.91, 0.66), DARK),
                ("data_structures", (1.55, 0.91, 0.71), BLUE),
                ("robotics_kinematics", (1.8, 1, 0.8), GOLD),
                ("control_theory", (1.55, 0.96, 0.76), METAL),
                ("electrical_circuits", (1.34, 0.94, 0.73), GOLD),
                ("thermodynamics", (1.45, 0.95, 0.71), RED),
                ("fluid_mechanics", (1.58, 0.93, 0.67), BLUE),
                ("machine_learning", (1.6, 0.92, 0.64), DARK),
                ("clinical_diagnostics", (1.75, 0.98, 0.8), METAL),
                ("automotive_repair", (2, 0.95, 0.92), BLUE),
                ("industrial_safety", (1.7, 1.1, 0.83), GOLD),
                ("accounting", (1.28, 0.8, 0.61), GREEN),
                ("global_procurement", (1.6, 0.85, 0.72), WOOD),
                ("freight_logistics", (1.8, 0.87, 0.77), BLUE),
            ]
        ],
    )
    return tuple(entries)


CATALOG = _catalog()


class Mesh:
    def __init__(self):
        self.triangles: list[tuple[Vec3, Vec3, Vec3, RGB]] = []

    def triangle(self, a, b, c, color):
        self.triangles.append((a, b, c, color))

    def box(self, center, size, color):
        x, y, z = center
        w, h, d = (v / 2 for v in size)
        p = [
            (x - w, y - h, z - d),
            (x + w, y - h, z - d),
            (x + w, y + h, z - d),
            (x - w, y + h, z - d),
            (x - w, y - h, z + d),
            (x + w, y - h, z + d),
            (x + w, y + h, z + d),
            (x - w, y + h, z + d),
        ]
        for a, b, c, d in [
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 4, 7, 3),
            (1, 2, 6, 5),
            (0, 1, 5, 4),
            (3, 7, 6, 2),
        ]:
            self.triangle(p[a], p[b], p[c], color)
            self.triangle(p[a], p[c], p[d], color)

    def cylinder(self, center, size, color, axis="y", sides=10, taper=1.0):
        x, y, z = center
        w, h, d = (v / 2 for v in size)

        def point(i, top):
            t = i * math.tau / sides
            r = taper if top else 1.0
            if axis == "x":
                return (
                    x + (w if top else -w),
                    y + h * r * math.cos(t),
                    z + d * r * math.sin(t),
                )
            return (
                x + w * r * math.cos(t),
                y + (h if top else -h),
                z + d * r * math.sin(t),
            )

        lo = (x - w, y, z) if axis == "x" else (x, y - h, z)
        hi = (x + w, y, z) if axis == "x" else (x, y + h, z)
        for i in range(sides):
            a, b, c, e = (
                point(i, False),
                point(i + 1, False),
                point(i + 1, True),
                point(i, True),
            )
            if axis == "x":
                self.triangle(a, b, c, color)
                self.triangle(a, c, e, color)
                self.triangle(lo, b, a, color)
                self.triangle(hi, e, c, color)
            else:
                self.triangle(a, c, b, color)
                self.triangle(a, e, c, color)
                self.triangle(lo, a, b, color)
                self.triangle(hi, c, e, color)

    def ellipsoid(self, center, size, color):
        x, y, z = center
        w, h, d = (v / 2 for v in size)

        def p(j, i):
            lat = -math.pi / 2 + j * math.pi / 6
            lon = i * math.tau / 10
            return (
                x + w * math.cos(lat) * math.cos(lon),
                y + h * math.sin(lat),
                z + d * math.cos(lat) * math.sin(lon),
            )

        for j in range(6):
            for i in range(10):
                a, b, c, e = p(j, i), p(j, i + 1), p(j + 1, i + 1), p(j + 1, i)
                if j != 0:
                    self.triangle(a, c, b, color)
                if j != 5:
                    self.triangle(a, e, c, color)

    def bounds(self):
        values = [p for tri in self.triangles for p in tri[:3]]
        return tuple(min(p[i] for p in values) for i in range(3)), tuple(
            max(p[i] for p in values) for i in range(3)
        )


def build_mesh(asset: Asset) -> Mesh:
    mesh = Mesh()
    c = asset.color

    # Author recipes in normalized local coordinates then scale to the prop size.
    def box(pos, size, color=c):
        mesh.box(
            tuple(a * b for a, b in zip(pos, asset.size)),
            tuple(a * b for a, b in zip(size, asset.size)),
            color,
        )

    def pipe(pos, size, color=c, axis="y", taper=1.0):
        mesh.cylinder(
            tuple(a * b for a, b in zip(pos, asset.size)),
            tuple(a * b for a, b in zip(size, asset.size)),
            color,
            axis,
            taper=taper,
        )

    def orb(pos, size, color=c):
        mesh.ellipsoid(
            tuple(a * b for a, b in zip(pos, asset.size)),
            tuple(a * b for a, b in zip(size, asset.size)),
            color,
        )

    shape = asset.shape
    if shape in {"car", "van", "truck", "pickup", "tractor", "forklift", "excavator"}:
        box((0, 0.23, 0), (0.82, 0.24, 0.92))
        for x in (-0.46, 0.46):
            for z in (-0.32, 0.32):
                pipe((x, 0.17, z), (0.13, 0.34, 0.22), DARK, "x")
                pipe((x * 1.07, 0.17, z), (0.045, 0.17, 0.11), METAL, "x")
        if shape == "car":
            box((0, 0.49, 0.04), (0.68, 0.37, 0.51), GLASS)
            box((0, 0.69, 0.04), (0.72, 0.055, 0.50))
        elif shape in {"van", "truck"}:
            box((0, 0.54, 0.16), (0.85, 0.48, 0.62))
            box((0, 0.55, -0.33), (0.76, 0.39, 0.30), GLASS)
        elif shape == "pickup":
            box((0, 0.55, -0.17), (0.74, 0.42, 0.37), GLASS)
            box((0, 0.4, 0.22), (0.85, 0.1, 0.46), METAL)
            for x in (-0.39, 0.39):
                box((x, 0.47, 0.2), (0.07, 0.2, 0.48))
        elif shape == "tractor":
            box((0, 0.58, -0.2), (0.55, 0.27, 0.5))
            box((0, 0.58, 0.17), (0.48, 0.42, 0.36), GLASS)
        elif shape == "forklift":
            for x in (-0.33, 0.33):
                box((x, 0.55, -0.14), (0.06, 0.62, 0.06), DARK)
            box((0, 0.88, -0.14), (0.75, 0.055, 0.48))
            for x in (-0.29, 0.29):
                box((x, 0.13, -0.51), (0.08, 0.05, 0.55), METAL)
        else:
            box((0, 0.56, 0.1), (0.65, 0.48, 0.4), GLASS)
            box((0, 0.62, -0.28), (0.18, 0.5, 0.14))
            box((0, 0.83, -0.51), (0.18, 0.12, 0.52))
        for x in (-0.32, 0.32):
            box((x, 0.32, -0.47), (0.16, 0.095, 0.025), GOLD)
    elif shape == "ship":
        orb((0, 0.2, 0), (0.93, 0.38, 1), DARK)
        box((0, 0.42, 0.2), (0.75, 0.25, 0.43))
        for z in (-0.31, -0.1, 0.1):
            box((0, 0.47, z), (0.79, 0.32, 0.18), BLUE)
        box((0, 0.75, 0.27), (0.45, 0.27, 0.18), GLASS)
    elif shape == "plane":
        orb((0, 0.44, 0), (0.19, 0.5, 1))
        box((0, 0.38, 0), (0.96, 0.08, 0.24))
        box((0, 0.67, 0.37), (0.055, 0.38, 0.19))
        box((0, 0.52, 0.39), (0.38, 0.06, 0.12))
        for x in (-0.26, 0.26):
            orb((x, 0.33, -0.05), (0.11, 0.2, 0.38), DARK)
    elif shape == "scooter":
        box((0, 0.11, 0), (0.55, 0.08, 0.74))
        box((0, 0.53, -0.31), (0.10, 0.8, 0.08), METAL)
        box((0, 0.94, -0.31), (0.95, 0.06, 0.09))
        for z in (-0.41, 0.41):
            pipe((0, 0.14, z), (0.21, 0.28, 0.14), DARK, "x")
    elif shape == "quadruped":
        orb((0, 0.55, 0.04), (0.76, 0.44, 0.61))
        orb((0, 0.79, -0.28), (0.47, 0.34, 0.36))
        for x in (-0.23, 0.23):
            for z in (-0.22, 0.23):
                pipe((x, 0.29, z), (0.18, 0.55, 0.16), c, taper=0.72)
            orb((x * 0.6, 0.94, -0.25), (0.14, 0.13, 0.13), DARK)
        orb((0, 0.75, -0.43), (0.23, 0.15, 0.18), DARK)
        box((0, 0.56, 0.48), (0.09, 0.09, 0.26))
    elif shape in {"bird", "insect", "fish"}:
        orb((0, 0.48, 0), (0.46, 0.5, 0.74))
        orb((0, 0.64, -0.28), (0.31, 0.31, 0.28))
        for x in (-0.33, 0.33):
            orb((x, 0.49, 0.03), (0.48, 0.1, 0.44), DARK)
        if shape == "bird":
            for x in (-0.12, 0.12):
                pipe((x, 0.17, 0.05), (0.08, 0.33, 0.08), GOLD)
            orb((0, 0.61, -0.43), (0.18, 0.12, 0.18), GOLD)
        elif shape == "insect":
            for x in (-0.22, 0.22):
                box((x, 0.23, 0), (0.08, 0.22, 0.42), DARK)
            box((0, 0.53, 0.25), (0.5, 0.4, 0.08), DARK)
        else:
            box((0, 0.47, 0.43), (0.08, 0.42, 0.14), BLUE)
    elif shape == "building":
        box((0, 0.43, 0), (0.94, 0.86, 0.94))
        box((0, 0.89, 0), (1, 0.06, 1), DARK)
        rows = max(1, min(8, round(asset.size[1] / 3)))
        for row in range(rows):
            y = 0.25 + 0.48 * (row + 0.5) / rows
            for x in (-0.3, 0, 0.3):
                box((x, y, -0.477), (0.19, 0.29 / rows, 0.025), GLASS)
        box((0, 0.11, -0.49), (0.21, 0.22, 0.025), DARK)
    elif shape == "jack":
        box((0, 0.2, 0), (0.73, 0.25, 0.85), c)
        for x in (-0.39, 0.39):
            for z in (-0.30, 0.30):
                pipe((x, 0.14, z), (0.13, 0.30, 0.15), DARK, "x")
        box((0, 0.47, -0.19), (0.42, 0.3, 0.52), METAL)
        pipe((0, 0.69, -0.19), (0.57, 0.15, 0.34), DARK)
        box((0, 0.54, 0.31), (0.10, 0.08, 0.55), METAL)
    elif shape == "cross_wrench":
        pipe((0, 0.50, 0), (0.94, 0.40, 0.12), METAL, "x")
        pipe((0, 0.50, 0), (0.12, 0.40, 0.94), METAL, "z")
        for x, z in ((0.43, 0), (-0.43, 0), (0, 0.43), (0, -0.43)):
            pipe((x, 0.50, z), (0.15, 0.75, 0.15), DARK)
    elif shape == "wheel_wedge":
        for i in range(8):
            box((0, (i + 1) / 16, -0.4375 + i * 0.125), (0.92, (i + 1) / 8, 0.125), c)
        box((0, 0.035, 0), (0.99, 0.07, 0.99), DARK)
    elif shape == "filter":
        box((0, 0.12, 0), (0.95, 0.24, 0.95), DARK)
        for x in (-0.45, 0.45):
            box((x, 0.5, 0), (0.10, 0.88, 0.95), DARK)
        for z in (-0.44, 0.44):
            box((0, 0.5, z), (0.92, 0.88, 0.10), DARK)
        for i in range(12):
            box((-0.39 + i * 0.071, 0.50, 0), (0.034, 0.72, 0.80), WOOD)
    elif shape in ("desktop", "laptop"):
        box((0, 0.14, 0), (0.95, 0.22, 0.92), METAL)
        box((0, 0.57, 0.32), (0.82, 0.75, 0.13), DARK)
        box((0, 0.60, 0.245), (0.70, 0.59, 0.015), GLASS)
        for i in range(7):
            for j in range(3):
                box(
                    (-0.32 + i * 0.10, 0.27, -0.25 + j * 0.13),
                    (0.075, 0.035, 0.085),
                    DARK,
                )
        if shape == "desktop":
            box((0.38, 0.55, -0.18), (0.21, 0.84, 0.4), c)
    elif shape == "slate":
        box((0, 0.5, 0), (0.96, 0.96, 0.85), c)
        box((0, 0.56, -0.45), (0.86, 0.78, 0.06), GLASS)
        pipe((0, 0.92, -0.45), (0.10, 0.045, 0.045), DARK, "z")
    elif shape == "camera":
        box((0, 0.49, 0.12), (0.9, 0.76, 0.58), c)
        pipe((0, 0.48, -0.26), (0.56, 0.55, 0.48), DARK, "z")
        pipe((0, 0.48, -0.49), (0.39, 0.40, 0.09), GLASS, "z")
        box((0.29, 0.91, 0.10), (0.16, 0.12, 0.19), METAL)
    elif shape == "printer":
        box((0, 0.38, 0), (0.96, 0.65, 0.91), c)
        box((0, 0.74, 0.01), (0.85, 0.13, 0.75), DARK)
        box((0, 0.35, -0.44), (0.75, 0.15, 0.06), DARK)
        box((0, 0.38, -0.51), (0.68, 0.045, 0.35), METAL)
    elif shape == "calculator":
        box((0, 0.5, 0), (0.95, 0.96, 0.85), c)
        box((0, 0.82, -0.45), (0.78, 0.24, 0.06), GLASS)
        for x in (-0.28, 0, 0.28):
            for y in (0.16, 0.31, 0.46, 0.61):
                box((x, y, -0.46), (0.18, 0.10, 0.045), METAL)
    elif shape == "screen":
        box((0, 0.56, 0), (0.9, 0.7, 0.75), DARK)
        box((0, 0.58, -0.39), (0.77, 0.51, 0.045), GLASS)
        box((0, 0.12, 0), (0.34, 0.22, 0.55), METAL)
        box((0, 0.04, 0.08), (0.76, 0.08, 0.8))
        box((0.28, 0.25, -0.43), (0.12, 0.09, 0.05), c)
    elif shape == "tripod":
        for x, z in ((-0.35, -0.25), (0.35, -0.25), (0, 0.34)):
            pipe((x, 0.36, z), (0.09, 0.72, 0.09), METAL)
        box((0, 0.72, 0), (0.86, 0.08, 0.76), DARK)
        orb((0, 0.86, 0), (0.45, 0.25, 0.45))
    elif shape == "handle":
        pipe((0, 0.39, 0), (0.32, 0.72, 0.29), METAL)
        pipe((0, 0.26, 0), (0.58, 0.43, 0.43), c)
        orb((0, 0.83, 0), (0.93, 0.27, 0.8), DARK)
    elif shape == "cone":
        box((0, 0.035, 0), (0.98, 0.07, 0.98), DARK)
        pipe((0, 0.52, 0), (0.76, 0.97, 0.76), c, taper=0.13)
    elif shape == "rack":
        for x in (-0.42, 0.42):
            for z in (-0.42, 0.42):
                box((x, 0.5, z), (0.09, 1, 0.09))
        for y in (0.12, 0.48, 0.89):
            box((0, y, 0), (0.95, 0.08, 0.93), METAL)
    elif shape == "bench":
        for x in (-0.4, 0.4):
            for z in (-0.38, 0.38):
                box((x, 0.35, z), (0.08, 0.7, 0.08), METAL)
        box((0, 0.73, 0), (0.99, 0.09, 0.95), c)
        box((-0.24, 0.85, 0.08), (0.38, 0.16, 0.45), DARK)
        pipe((0.28, 0.86, -0.1), (0.18, 0.19, 0.21), GOLD)
    elif shape == "panel":
        box((0, 0.46, 0), (0.94, 0.86, 0.84), c)
        for x in (-0.28, 0, 0.28):
            pipe((x, 0.31, -0.47), (0.13, 0.13, 0.09), DARK, "x")
        box((0, 0.71, -0.43), (0.66, 0.24, 0.06), GLASS)
    elif shape == "machine":
        box((0, 0.45, 0), (0.95, 0.82, 0.91), METAL)
        box((0, 0.48, -0.47), (0.73, 0.58, 0.045), DARK)
        box((0.30, 0.75, -0.50), (0.21, 0.14, 0.06), c)
        pipe((0, 0.09, 0), (0.85, 0.18, 0.85), DARK)
    else:
        raise ValueError(f"unknown recipe {shape}")
    return mesh


def _normal(a, b, c):
    u = tuple(b[i] - a[i] for i in range(3))
    v = tuple(c[i] - a[i] for i in range(3))
    n = (
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    )
    length = math.sqrt(sum(x * x for x in n))
    if length <= 1e-12:
        raise ValueError("degenerate triangle")
    return tuple(x / length for x in n)


def _texture_png() -> bytes:
    """Small original neutral checker texture, combined with per-face vertex tint."""

    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    size = 16
    pixels = b"".join(
        b"\x00"
        + bytes(
            v
            for x in range(size)
            for v in (([235] * 3 if (x // 4 + y // 4) % 2 else [196] * 3) + [255])
        )
        for y in range(size)
    )
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(pixels, 9))
        + chunk(b"IEND", b"")
    )


def _write_glb(path: Path, mesh: Mesh):
    bins = bytearray()
    views = []
    accessors = []

    def view(data, target=None):
        bins.extend(b"\x00" * (-len(bins) % 4))
        entry = {"buffer": 0, "byteOffset": len(bins), "byteLength": len(data)}
        if target:
            entry["target"] = target
        bins.extend(data)
        views.append(entry)
        return len(views) - 1

    def append(values, kind, include_bounds=False):
        data = b"".join(struct.pack("<" + "f" * len(v), *v) for v in values)
        acc = {
            "bufferView": view(data, 34962),
            "componentType": 5126,
            "count": len(values),
            "type": kind,
        }
        if include_bounds:
            acc["min"] = [min(v[i] for v in values) for i in range(3)]
            acc["max"] = [max(v[i] for v in values) for i in range(3)]
        accessors.append(acc)
        return len(accessors) - 1

    pos = []
    normals = []
    colors = []
    uv = []
    indices = []
    lookup = {}
    for a, b, c, color in mesh.triangles:
        normal = _normal(a, b, c)
        axis = max(range(3), key=lambda i: abs(normal[i]))
        axes = [i for i in range(3) if i != axis]
        for point in (a, b, c):
            texcoord = tuple(point[i] for i in axes)
            key = (point, normal, color, texcoord)
            if key not in lookup:
                lookup[key] = len(pos)
                pos.append(point)
                normals.append(normal)
                colors.append(color)
                uv.append(texcoord)
            indices.append(lookup[key])
    attrs = {
        "POSITION": append(pos, "VEC3", True),
        "NORMAL": append(normals, "VEC3"),
        "COLOR_0": append(colors, "VEC3"),
        "TEXCOORD_0": append(uv, "VEC2"),
    }
    accessors.append(
        {
            "bufferView": view(struct.pack("<" + "I" * len(indices), *indices), 34963),
            "componentType": 5125,
            "count": len(indices),
            "type": "SCALAR",
            "min": [min(indices)],
            "max": [max(indices)],
        }
    )
    idx = len(accessors) - 1
    image = view(_texture_png())
    bins.extend(b"\x00" * (-len(bins) % 4))
    doc = {
        "asset": {"version": "2.0", "generator": "DreamCo Asset Foundry"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [
            {
                "primitives": [
                    {"attributes": attrs, "indices": idx, "material": 0, "mode": 4}
                ]
            }
        ],
        "materials": [
            {
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.85,
                }
            }
        ],
        "samplers": [
            {"magFilter": 9729, "minFilter": 9729, "wrapS": 10497, "wrapT": 10497}
        ],
        "textures": [{"sampler": 0, "source": 0}],
        "images": [{"bufferView": image, "mimeType": "image/png"}],
        "buffers": [{"byteLength": len(bins)}],
        "bufferViews": views,
        "accessors": accessors,
    }
    payload = json.dumps(doc, separators=(",", ":")).encode()
    payload += b" " * (-len(payload) % 4)
    output = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(payload) + 8 + len(bins))
    output += (
        struct.pack("<I4s", len(payload), b"JSON")
        + payload
        + struct.pack("<I4s", len(bins), b"BIN\x00")
        + bins
    )
    path.write_bytes(output)


def _write_obj(path: Path, mesh: Mesh):
    lines = ["# DreamCo original procedural mesh"]
    for index, (a, b, c, _) in enumerate(mesh.triangles):
        for p in (a, b, c):
            lines.append("v " + " ".join(f"{v:.8g}" for v in p))
        n = index * 3 + 1
        lines.append(f"f {n} {n + 1} {n + 2}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_svg(path: Path, mesh: Mesh, label: str):
    # Isometric projection of the actual mesh, with painter ordering.
    def project(p):
        x, y, z = p
        return x - z * 0.7, -y + 0.36 * (x + z)

    all_points = [project(p) for tri in mesh.triangles for p in tri[:3]]
    minx = min(p[0] for p in all_points)
    maxx = max(p[0] for p in all_points)
    miny = min(p[1] for p in all_points)
    maxy = max(p[1] for p in all_points)
    scale = 96 / max(maxx - minx, maxy - miny)
    svg = Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": "128",
            "height": "128",
            "viewBox": "0 0 128 128",
        },
    )
    SubElement(svg, "title").text = label
    SubElement(
        svg, "rect", {"width": "128", "height": "128", "rx": "12", "fill": "#0f172a"}
    )
    for a, b, c, color in sorted(
        mesh.triangles, key=lambda t: sum(p[0] + p[2] for p in t[:3])
    ):
        points = " ".join(
            f"{64 + (x - (minx + maxx) / 2) * scale:.2f},{64 + (y - (miny + maxy) / 2) * scale:.2f}"
            for x, y in map(project, (a, b, c))
        )
        rgb = "#" + "".join(f"{round(v * 255):02x}" for v in color)
        SubElement(
            svg,
            "polygon",
            {"points": points, "fill": rgb, "stroke": rgb, "stroke-width": ".2"},
        )
    path.write_bytes(tostring(svg, encoding="utf-8", xml_declaration=True))


def _write_scene(path: Path, relative_glb: str, mesh: Mesh, stationary: bool):
    lo, hi = mesh.bounds()
    vec = lambda values: "Vector3(" + ", ".join(f"{x:.8g}" for x in values) + ")"
    header = "[gd_scene load_steps=" + ("3" if stationary else "2") + " format=3]\n"
    content = (
        header
        + '\n[ext_resource type="PackedScene" path="res://'
        + relative_glb
        + '" id="1"]\n'
    )
    if stationary:
        content += (
            '\n[sub_resource type="BoxShape3D" id="BoxShape3D_1"]\nsize = '
            + vec(tuple(hi[i] - lo[i] for i in range(3)))
            + "\n"
        )
    content += '\n[node name="Prop" type="Node3D"]\n\n[node name="Visual" parent="." instance=ExtResource("1")]\n'
    if stationary:
        content += '\n[node name="Collision" type="StaticBody3D" parent="."]\n'
        content += (
            '\n[node name="Bounds" type="CollisionShape3D" parent="Collision"]\nposition = '
            + vec(tuple((hi[i] + lo[i]) / 2 for i in range(3)))
            + '\nshape = SubResource("BoxShape3D_1")\n'
        )
    path.write_text(content, encoding="utf-8")


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_pack(output_root: Path) -> dict:
    """Create a new Godot-importable project/asset pack, never overwrite an existing path."""
    output_root = Path(output_root)
    output_root.mkdir(parents=False, exist_ok=False)
    try:
        entries = []
        project = output_root / "project.godot"
        project.write_text(
            '[application]\nconfig/name="DreamCo Creator Props"\n\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n',
            encoding="utf-8",
        )
        for asset in CATALOG:
            folder = output_root / asset.category / asset.name
            folder.mkdir(parents=True)
            mesh = build_mesh(asset)
            stationary = asset.category == "buildings_and_districts"
            files = {
                kind: folder / f"{asset.name}.{kind}"
                for kind in ("obj", "glb", "svg", "tscn", "png")
            }
            _write_glb(files["glb"], mesh)
            files["png"].write_bytes(_texture_png())
            _write_obj(files["obj"], mesh)
            _write_svg(files["svg"], mesh, asset.name)
            _write_scene(
                files["tscn"],
                files["glb"].relative_to(output_root).as_posix(),
                mesh,
                stationary,
            )
            entries.append(
                {
                    "asset_id": asset.name,
                    "category": asset.category,
                    "recipe": asset.shape,
                    "triangle_count": len(mesh.triangles),
                    "bounds_m": mesh.bounds(),
                    "visual_style": "original_low_poly",
                    "collision": "static_bounding_box" if stationary else "none",
                    "runtime_behavior": "not_included",
                    "files": {
                        k: {
                            "path": v.relative_to(output_root).as_posix(),
                            "sha256": _digest(v),
                        }
                        for k, v in files.items()
                    },
                }
            )
        manifest = {
            "schema_version": 1,
            "pack_name": "DreamCo original creator props",
            "total_assets": len(entries),
            "categories": sorted({x["category"] for x in entries}),
            "assets": entries,
            "project": {"path": "project.godot", "sha256": _digest(project)},
            "rights_status": "owner_review_required_before_distribution",
            "limitations": [
                "Low-poly visual props; approximate dimensions",
                "No vehicle controls, behavior trees, navmeshes, working machinery, or training certifications",
                "Static building collision is a solid bounding box, not an enterable interior",
            ],
        }
        (output_root / "master_asset_catalog.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        return manifest
    except BaseException:
        shutil.rmtree(output_root)
        raise


def verified_pack(output_root: Path) -> tuple[dict, dict[str, Path]]:
    """Bounded local integrity check for the original prop pack, not rights proof."""
    root = Path(output_root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Asset pack directory is unavailable.")
    root = root.resolve()
    catalog_path = root / "master_asset_catalog.json"
    if (
        catalog_path.is_symlink()
        or not catalog_path.is_file()
        or catalog_path.stat().st_size > 1_000_000
    ):
        raise ValueError("Invalid local asset catalog.")
    manifest = json.loads(catalog_path.read_bytes())
    expected = {a.name: a for a in CATALOG}
    if manifest.get("schema_version") != 1 or manifest.get("total_assets") != len(
        expected
    ):
        raise ValueError("Asset catalog identity mismatch.")
    assets = manifest.get("assets")
    if (
        not isinstance(assets, list)
        or {a.get("asset_id") for a in assets} != set(expected)
        or len(assets) != len(expected)
    ):
        raise ValueError("Asset list differs from original prop catalog.")
    files = {}
    total = 0

    def add(path_name, digest, expected_name):
        nonlocal total
        if path_name != expected_name:
            raise ValueError("Unexpected asset path.")
        path = root / path_name
        if any(
            (root / Path(*Path(path_name).parts[:i])).is_symlink()
            for i in range(1, len(Path(path_name).parts) + 1)
        ):
            raise ValueError("Asset path cannot follow symlink.")
        if (
            not path.is_file()
            or not path.resolve().is_relative_to(root)
            or path.stat().st_size > 2_000_000
        ):
            raise ValueError("Missing or oversized asset.")
        total += path.stat().st_size
        if total > 40_000_000 or _digest(path) != digest:
            raise ValueError("Asset integrity or total-byte limit failed.")
        files[path_name] = path

    for asset in assets:
        name = asset["asset_id"]
        category = expected[name].category
        if (
            asset.get("category") != category
            or asset.get("runtime_behavior") != "not_included"
        ):
            raise ValueError("Asset category or runtime claim mismatch.")
        if set(asset.get("files", {})) != {"obj", "glb", "svg", "tscn", "png"}:
            raise ValueError("Incomplete asset format receipts.")
        for suffix, record in asset["files"].items():
            add(record["path"], record["sha256"], f"{category}/{name}/{name}.{suffix}")
    add(manifest["project"]["path"], manifest["project"]["sha256"], "project.godot")
    files["master_asset_catalog.json"] = catalog_path
    return manifest, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output_root", type=Path, help="New directory for generated local assets"
    )
    args = parser.parse_args()
    manifest = generate_pack(args.output_root)
    print(
        json.dumps(
            {
                "total_assets": manifest["total_assets"],
                "categories": manifest["categories"],
            }
        )
    )


if __name__ == "__main__":
    main()
