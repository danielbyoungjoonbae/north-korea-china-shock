"""Stable-light histograms and optional pixel-level calibration."""
import math

def histogram_stats(histogram):
    """Exact equally weighted statistics for integer stable-light values 0–63."""
    counts = [0] * 64
    for value, count in (histogram or {}).items():
        v, n = float(value), float(count)
        if not math.isfinite(v) or not v.is_integer() or not 0 <= v <= 63:
            raise ValueError(f"Invalid brightness value: {value}")
        if not math.isfinite(n) or not n.is_integer() or n < 0:
            raise ValueError(f"Invalid unweighted pixel frequency: {count}")
        counts[int(v)] += int(n)
    total = sum(counts)
    if not total:
        return 0, None, None, None
    lower, upper = (total - 1) // 2, total // 2
    cumulative, middle = 0, []
    for value, count in enumerate(counts):
        previous = cumulative
        cumulative += count
        for rank in (lower, upper):
            if previous <= rank < cumulative:
                middle.append(value)
    median = sum(middle) / 2
    mean = sum(value * count for value, count in enumerate(counts)) / total
    maximum = max(value for value, count in enumerate(counts) if count)
    return total, median, mean, maximum


def calibrate_value(value, coefficients):
    """Apply a quadratic calibration to valid positive pixels; clip to 0–63."""
    if value is None or value == 0:
        return value
    a, b, c = coefficients
    return max(0, min(63, a + b * value + c * value**2))


def summarize_histogram(histogram, coefficients=None):
    count, median, mean, maximum = histogram_stats(histogram)
    raw_total = mean * count if count else None
    row = dict(pixel_count=count, median_brightness=median, mean_brightness=mean,
               max_brightness=maximum, raw_total=raw_total)
    if coefficients is not None:
        # Apply the nonlinear correction to each pixel value before summing.
        row["calibrated_total"] = (sum(calibrate_value(int(float(v)), coefficients) * int(float(n))
                                       for v, n in histogram.items()) if count else None)
    return row


def extract(ee, regions, image_id, reference_id=None, coefficients=None):
    """Summarize a user-selected DMSP stable-lights image on its declared grid."""
    source = ee.Image(image_id).select("stable_lights")
    projection = source.projection()
    if reference_id:
        reference = ee.Image(reference_id).select("stable_lights").projection()
        original, target = projection.getInfo(), reference.getInfo()
        transform, t = target["transform"], original["transform"]
        same_spacing = original["crs"] == target["crs"] and all(
            math.isclose(t[i], transform[i], abs_tol=1e-12) for i in (0, 1, 3, 4))
        dx, dy = transform[2] - t[2], transform[5] - t[5]
        expected_shift = (math.isclose(dx, -transform[0] / 2, abs_tol=1e-10)
                          and math.isclose(dy, abs(transform[4]) / 2, abs_tol=1e-10))
        if original != target and (not same_spacing or not expected_shift):
            raise ValueError("Unexpected grid difference; review before exporting.")
        if original != target:
            source = source.changeProj(projection, reference)
        projection = reference
    grid = projection.getInfo()
    reducer = ee.Reducer.frequencyHistogram().unweighted().setOutputs(["brightness_histogram"])
    reduced = source.reduceRegions(collection=regions, reducer=reducer,
                                   crs=grid["crs"], crsTransform=grid["transform"], tileScale=4)
    from workflows.common import get_rows
    return [dict(region_id=row["region_id"], source_image=image_id, source_band="stable_lights",
                 **summarize_histogram(row.get("brightness_histogram"), coefficients))
            for row in get_rows(ee, reduced)]
