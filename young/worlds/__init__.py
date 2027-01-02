"""Hidden experimental world families (adversarial spec §14).

Each module exposes `intensity(physics, apparatus, x_um)` returning relative
intensity at detector coordinates (any array shape), with the public
convention that 1 is the fully coherent on-axis far-field peak of the
untagged apparatus. `apparatus` is a plain dict parsed from the integer
manifest by benchmarks/world.py. Only W0 shares code with the scientist.
"""
FAMILIES = dict(W0="worlds.analytical", W1="worlds.fresnel", W2="worlds.transport",
                W3="worlds.response")


def load(family):
    import importlib
    if family not in FAMILIES:
        raise ValueError(f"unknown world family {family}")
    return importlib.import_module(FAMILIES[family])
