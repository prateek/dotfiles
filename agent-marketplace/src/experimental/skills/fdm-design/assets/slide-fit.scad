// Two separate parts, mm. Slide the key in from the open side in the XY plane.
// One, two and three holes identify slots in the order of the clearances array.
key = 3.0;
clearances = [0.10, 0.20, 0.30]; // per side, proposed experiments only
height = 4.8;
depth = 16;
part = "both"; // [both,comb,key]

assert(key > 0 && height > 0 && depth > 2);
assert(len(clearances) == 3 && min(clearances) >= 0);
assert(part == "both" || part == "comb" || part == "key");

pitch = max(12, key + 2 * max(clearances) + 5);
back = 8;
grip = key + 7;
eps = 0.02;

module comb() {
    difference() {
        square([3 * pitch, depth + back]);
        for (i = [0:2]) {
            x = (i + 0.5) * pitch;
            width = key + 2 * clearances[i];
            echo(slot = i + 1, opening = width, per_side = clearances[i]);
            translate([x - width / 2, -eps]) square([width, depth + eps]);
            for (j = [0:i])
                translate([x + (j - i / 2) * 3, depth + back / 2])
                    circle(d = 2, $fn = 32);
        }
    }
}

module slider() {
    union() {
        translate([(grip - key) / 2, 0]) square([key, depth - 1 + eps]);
        translate([0, depth - 1]) square([grip, back]);
    }
}

linear_extrude(height = height, convexity = 10) {
    if (part != "key") comb();
    if (part != "comb")
        translate([part == "both" ? 3 * pitch + 6 : 0, 0]) slider();
}
