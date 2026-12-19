"""Choose measured tone representatives with equal weight per contributing scene."""
import numpy as np


def ramp(per_scene):
    """Equal scene weight. Choose real RGB triples near three brightness bands."""
    records = []
    weights = []
    for samples in per_scene:
        if samples:
            records.extend(samples.items())
            weights.extend([1 / len(samples)] * len(samples))
    colors = np.asarray([v[1][0] for v in records], float)
    rgb = colors[:, :3]
    brightness = rgb @ np.array([0.2126, 0.7152, 0.0722])
    weights = np.array(weights)
    weights /= weights.sum()
    order = brightness.argsort(kind="stable")
    upper = np.cumsum(weights[order])
    lower = upper - weights[order]

    def percentile(v):
        return float(brightness[order[np.searchsorted(upper, v)]])

    result = {}
    for label, q in (("Shade", 0.1), ("Body", 0.5), ("Light", 0.9)):
        # A sparse scene can put much of its mass in a single texel. Use the
        # part of each interval inside the band, never just the midpoint.
        mass = np.minimum(upper, q + 0.05) - np.maximum(lower, q - 0.05)
        active = mass > 1e-14
        indices = order[active]
        averages = np.average(rgb[indices], axis=0, weights=mass[active])
        nearest = indices[np.argmin(((rgb[indices] - averages) ** 2).sum(axis=1))]
        (image, x, y), (rgba, (source, obj, tri, mat)) = records[nearest]
        result[label] = dict(
            hex=bytes(rgba[:3]).hex().upper(),
            mean_srgb=[round(float(c), 3) for c in averages],
            band_samples=len(indices),
            alpha=rgba[3],
            scene_index=source,
            object=obj,
            triangle=tri,
            material=mat,
            image_sha256=image,
            x=x,
            y=y,
            brightness_percentile=round(percentile(q), 2),
            witness_brightness=round(float(brightness[nearest]), 2),
        )
    return {
        "samples": len(records),
        "scenes": len(per_scene),
        "images": len({k[0] for k, v in records}),
        "distinct_rgb": len({v[0][:3] for k, v in records}),
        "collapsed": len({row["hex"] for row in result.values()}) < 3,
        "zero_alpha_samples": int((colors[:, 3] == 0).sum()),
        "tones": result,
    }


def aggregate_profile(rows):
    """Round band means to an eight-code grid, without copying individual source witnesses."""
    swatches = []
    for group, row in rows.items():
        for label, record in row["tones"].items():
            rgb = bytes(min(255, 8 * int(x / 8 + 0.5)) for x in record["mean_srgb"])
            swatches.append({"role": group + "_" + label, "group": group, "hex": rgb.hex().upper()})
    return {"version": "1.0", "space": "sRGB", "provenance": "measured", "swatches": swatches}
