"""Canonical equipment inventory and sensor constraints."""

SENSORS = ["temperature", "vibration", "pressure", "rpm", "voltage", "current", "lubrication_level"]
UNITS = dict(zip(SENSORS, ["°C", "mm/s", "PSI", "RPM", "V", "A", "%"]))
RANGES = {
    "temperature": (-40, 250),
    "vibration": (0, 50),
    "pressure": (0, 500),
    "rpm": (0, 20000),
    "voltage": (0, 600),
    "current": (0, 150),
    "lubrication_level": (0, 100),
}
NAMES = [
    "Hydraulic Press",
    "Industrial Conveyor",
    "CNC Milling Machine",
    "Industrial Compressor",
    "Cooling Pump",
    "Electric Motor",
    "Industrial Fan",
    "Injection Molding Machine",
    "Industrial Turbine",
    "Production Mixer",
]
MACHINES = [
    dict(
        machine_id=f"MCH-{i + 1:03d}",
        name=name,
        equipment_type=name,
        baseline=dict(zip(SENSORS, [60 + i * 1.5, 2 + i * 0.08, 95 + i * 3, 1450 + i * 35, 230, 10 + i * 0.5, 90])),
    )
    for i, name in enumerate(NAMES)
]
PROFILES = {m["machine_id"]: m for m in MACHINES}
SCENARIOS = [
    "normal",
    "overheating",
    "vibration",
    "pressure",
    "overload",
    "electrical",
    "lubrication",
    "multiple",
    "missing",
    "drift",
    "spikes",
    "failure",
    "recovery",
    "high_velocity",
]
