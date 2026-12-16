"""Monocular (single camera) depth baseline for comparison with stereo.

Depth is estimated from the known physical width of the target and its
apparent pixel width:

    Z = fx * real_width_cm / pixel_width

This provides an honest baseline to quantify how much stereo depth improves
pointing accuracy (as required by the assignment).
"""


def monocular_depth_cm(pixel_width, fx, real_width_cm):
    if pixel_width is None or pixel_width <= 0:
        return None
    return float(fx) * float(real_width_cm) / float(pixel_width)


def point3d_monocular(centroid, pixel_width, fx, fy, cx, cy, real_width_cm):
    z = monocular_depth_cm(pixel_width, fx, real_width_cm)
    if z is None:
        return None
    x = (centroid[0] - cx) * z / fx
    y = (centroid[1] - cy) * z / fy
    return x, y, z
