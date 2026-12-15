"""A closer look at one event of a slice: the slice fetched again and searched as the slice step searches it, the event
taken by its number, and what can be measured about it set out for whoever is judging it.

    python3 look/look.py <cadence> <slice number> <event number>
    python3 look/look.py <cadence> <slice number> --at <MHz>

The event's number counts from 1 in the order the slice's answer lists its events, lowest frequency first. With --at
it looks instead at whatever stands at a frequency of the first scan on the target, an event or not: a line the slice
step set aside, or an event an earlier slice step found. It prints one line of JSON and, where matplotlib is
installed, writes look-<slice>-<event>.png where it runs, or look-<slice>-<MHz>.png: six panels, one a scan in the
order the telescope took them, each the noise-whitened power around the event with the line its drift carries it
along, dashed, and between two dotted lines the track it was followed along from scan to scan, on the target and
off it. It reads the same 300 MB as the slice did, and the same SECOND_LISTEN_ARCHIVE and SECOND_LISTEN_MANIFEST.

The JSON's fields:
    event      the event as the slice step found it: its frequency at the first moment of the first scan on the
               target, its drift, the search that found it (steady, curved or blinking), and its strength in each
               scan on the target, in units of the noise; its number is null where it was taken by its frequency
    scans      for each of the six scans in order: whether the telescope was on the target, the strongest sum of the
               event's own search within reach of it, in units of the noise, and the steady drift at that place;
               within reach is where its drift carries a steady event, and within the slice step's wide window of
               where a curved or blinking event was, since their searches give no drift
    hit        the height the event's search counts as a hit; seen_off, the height that counts as seen off the target
    width_hz   the line's width at half its height in the first scan on the target, once its drift is taken out. A
               blinking event's is the width of the box it stands highest in over the three time samples it is on
               there, in units of the noise, among boxes of 1, 2, 4 and so on to 256 channels: a narrow line stands
               highest in a box of one or two, and a burst in one many times wider
    bands      the bands from look/bands.json the frequency is in, each with its kind: transmitters, or protected
    place      the line where it stands with no drift. `hz` is how far the channel it stands highest in, summed down
               the whole of the first scan on the target, is from the event's frequency; `heights` is that channel's
               sum in each of the six scans in order, in units of the noise, three channels wide and a channel
               either side. Noise alone gives about 1 or 2 there. A signal from the sky has left the channel by the
               next scan, so heights that stand in the later scans on the target are a line that has not moved, and
               heights that stand off the target, even under seen_off, are the same line seen there
    sky        what the telescope's own motion does to a signal of the event's frequency from the target's
               direction: `drift_hz_s`, the drift Earth's turning and its orbit give it at the first scan, and
               `moves_hz`, how far that has carried it by the start of each scan on the target. A far transmitter's
               own motion adds its part, and nothing in the sky keeps its frequency unless the two cancel; a
               transmitter on the ground or standing over the equator moves with the telescope and keeps it. Null
               where the header gives no pointing or names a telescope look/sky.py does not know
    belt       for each of the six scans, at its middle: `degrees`, how far the telescope pointed from the belt of
               satellites that stand still over the equator, as the telescope sees it, and `over`, the longitude
               the nearest point of that belt stands over, in degrees east. A strong satellite is picked up some
               degrees off the beam, and differently in each pointing. It reads the manifest's place for a scan's
               target, or the header's north of the equator: the recordings of 2016 give a southern declination
               with the sign on its degrees alone, so a header's is not trusted there and the scan's entry is null
    still_lines  the lines of the slice that keep their frequency. `count` is how many the first scan on the target
               holds: channels whose sum with no drift stands above 8, twenty channels apart. `pattern` is the
               median, over the fifty strongest, of each one's height in each of the six scans as a share of its
               height in the first, or null under five lines. An event whose place.heights rise and fall as the
               pattern does is one of those lines, and where the pattern stands off the target they are seen there
    crowd      how crowded the spectrum around the event is with hits of its own search. Of the hundred and one
               windows centred on the event, each as wide as the slice step's wide window, `off` is the share that
               hold a hit in the scans off the target, and `on` the share that hold one in the later scans on it. An
               event alone in clean spectrum gives 0.01 on the target, its own window, and 0 off it. Where `on` is
               high a hit falls in the event's window by chance, and one found again there says little; where `off`
               is high, such things are seen off the target all around it, as the bursts of a satellite's band are
    track      the line followed from scan to scan, for a steady or curved event; null for a blinking one, which is
               on for too few samples to follow. `on` is the straight track each scan on the target stands highest
               along, within the slice step's reach of the event: its height in units of the noise, how far its
               start is from the event's frequency, and its drift. A parabola through the line's place at the
               middle of each of those scans is its track across the cadence, and `fits` is the most a scan's own
               drift differs from the track's there, in channels a time sample: where it is small the three are
               one line moving smoothly. Noise alone gives a height of about 4.5 there, so where a scan on the
               target gives no more, the line was not followed and the track says nothing. `off` is that track
               read where the telescope was off the target: where it puts the line at the start of each such
               scan, the drift it has there, and `height`, the highest sum along a straight track that starts
               within 8 channels of that place and moves within 0.3 channels a sample of that drift. `noise` is
               the height the same look reaches in one of a hundred other places of the same scan, and `as_high`
               the share of those places as high. A search looks everywhere, and counts only what stands far above
               its noise; this looks in the one place the line would be, so a height above `noise` there is the
               line seen off the target, faint as it is, and a signal from the target's direction is not there at
               all
    picture    the picture's file, or null where matplotlib is not installed
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "slice"))
sys.path.insert(0, os.path.join(HERE, "..", "search"))
import blinking  # noqa: E402
import cadence  # noqa: E402
import fetch  # noqa: E402
import sky  # noqa: E402
import steady  # noqa: E402

SIDE = 60  # channels shown either side of the window a drift carries the event to
LINE = 8.0  # a sum with no drift, in units of its noise, that counts a channel among a slice's still lines
APART = 20  # channels between two of them
STRONGEST = 50  # the strongest of them the pattern is taken over
AROUND = 50  # windows either side of an event's own that its crowd is counted over
BOXES = (1, 2, 4, 8, 16, 32, 64, 128, 256)  # channels: the widths a blinking event's width is chosen among
SHIFT = 4  # channels a time sample, either way, a blinking event's track is looked for along; 0.5 Hz/s is 3.27
TRACKS = 3.7  # channels a time sample, either way, a line's straight track is looked for along in a scan
STEP = 0.05  # channels a time sample between one trial track and the next
FIRST = 16  # channels either side of the event that its track may start in the first scan on the target
NEARBY = 8  # channels either side of where the track puts the line that it is looked for in a scan off the target
LOOSE = 0.3  # channels a time sample either side of the track's drift that it is looked for along there
FAR = 400  # channels from the line before a place counts as another place of its scan
ELSEWHERE = 6000  # channels either side of the event that the same look is tried over, for what noise gives


def window(c, d, heads, i, first, n, kind="steady"):
    """The channels within reach of channel c of the first scan on the target, in scan i, as the slice step reaches
    for them: where a drift of d channels a sample carries a steady event, or the wide window of a curved or blinking
    one."""
    if kind != "steady":
        return max(0, c - cadence.WIDE), min(n, c + cadence.WIDE + 1), c
    steps = (heads[i]["tstart"] - heads[first]["tstart"]) * 86400.0 / heads[first]["tsamp"]
    p = int(round(c + d * steps))
    w = int(cadence.NEAR + 0.25 * abs(d) * abs(steps))
    return max(0, p - w), min(n, p + w + 1), p


def on_for(z, c):
    """The three consecutive time samples a blinking event at channel c stands highest in: the first of the three,
    and the channels its track moves from one sample to the next, up to SHIFT either way. The track is straight
    through channel c at the middle sample, and each sample is summed over its channel and one either side."""
    k = SHIFT + 1  # the event's channel in the cut, with room for the fastest track and a channel either side
    if c - k < 0 or c + k + 1 > z.shape[1]:
        return None
    cut = z[:, c - k:c + k + 1].astype(np.float64)
    three = cut[:, :-2] + cut[:, 1:-1] + cut[:, 2:]  # three[:, m] is centred on channel m + 1 of the cut
    top, at = -np.inf, None
    for o in range(-SHIFT, SHIFT + 1):
        for s in range(z.shape[0] - 2):
            v = float(three[s, k - 1 - o] + three[s + 1, k - 1] + three[s + 2, k - 1 + o])
            if v > top:
                top, at = v, (s, o)
    return at


def box_hz(z, c, foff):
    """The width of the box a blinking event at channel c stands highest in, over the three time samples it is on:
    among boxes of BOXES channels that hold its channel, each sum in units of its noise, the narrowest of the
    highest."""
    at = on_for(z, c)
    reach = BOXES[-1]
    if at is None:
        return None
    s, o = at
    rows = []
    for t, k in ((s, c - o), (s + 1, c), (s + 2, c + o)):
        if k - reach < 0 or k + reach + 1 > z.shape[1]:
            return None
        rows.append(z[t, k - reach:k + reach + 1].astype(np.float64))
    summed = np.sum(rows, axis=0)
    top, widest = -np.inf, None
    for w in BOXES:
        boxes = np.convolve(summed, np.ones(w), "valid")[reach - w + 1:reach + 1] / np.sqrt(w)
        if float(boxes.max()) > top:
            top, widest = float(boxes.max()), w
    return round(widest * abs(foff) * 1e6, 1)


def width_hz(z, c, d, foff, kind="steady"):
    """The width at half height of the line at channel c drifting d channels a sample, its drift taken out; for a
    blinking event, the width of the box it stands highest in over the samples it is on."""
    if kind == "blinking":
        return box_hz(z, c, foff)
    rows = []
    for t in range(z.shape[0]):
        k = int(round(c + d * t))
        if k - 30 < 0 or k + 31 > z.shape[1]:
            return None
        rows.append(z[t, k - 30:k + 31])
    profile = np.mean(rows, axis=0)
    peak = int(np.argmax(profile))
    half = profile[peak] / 2.0
    lo = peak
    while lo > 0 and profile[lo - 1] >= half:
        lo -= 1
    hi = peak
    while hi < len(profile) - 1 and profile[hi + 1] >= half:
        hi += 1
    return round((hi - lo + 1) * abs(foff) * 1e6, 1)


def crowd(found, on, off, c, kind):
    """The share of the windows around an event that hold a hit of its search, in the scans off the target and in
    the later scans on it: the event's own window and AROUND either side, each as wide as the slice step's wide
    window."""
    w = 2 * cadence.WIDE + 1
    least = cadence.SEARCHES[kind].THRESHOLD

    def share(scans):
        held = []
        for i in scans:
            best = cadence.best_of(found[i], kind)
            lo = max(0, c - cadence.WIDE - AROUND * w)
            hi = min(len(best), c + cadence.WIDE + 1 + AROUND * w)
            held.append(best[lo:lo + (hi - lo) // w * w].reshape(-1, w).max(axis=1) > least)
        return round(float(np.concatenate(held).mean()), 2) if held else None

    return {"off": share(off), "on": share(on[1:])}


def swept(z, drifts):
    """Each channel's sum down a whitened cut along the straight track that starts at it, for each drift given: each
    time sample summed over the channels the drift smears a line across in it and one more, two at the least, in
    units of its noise. A track that leaves the cut comes back in at its other edge, so the edges are not read."""
    steps, n = z.shape
    out = np.empty((len(drifts), n))
    for j, d in enumerate(drifts):
        box = max(2, int(round(abs(d))) + 1)
        zb = uniform_filter1d(z.astype(np.float64), box, axis=1, mode="constant") * np.sqrt(box)
        total = np.zeros(n)
        for t in range(steps):
            total += np.roll(zb[t], -int(round(d * t)))
        out[j] = total / np.sqrt(steps)
    return out


def track(zs, heads, on, c, d, kind):
    """The event's line followed across the scans on the target, and looked for along that track in the scans off
    it: what is said of it, and for the picture each scan's track, the channel it starts at and its drift. Both are
    None for a blinking event and where there are not three scans on the target to fit."""
    if kind == "blinking" or len(on) < 3:
        return None, None
    first = on[0]
    steps, n = zs[first].shape
    a, b = max(0, c - ELSEWHERE), min(n, c + ELSEWHERE + 1)
    edge = int(TRACKS * steps) + NEARBY + 1
    tsamp, foff = heads[first]["tsamp"], heads[first]["foff"]
    start = [(h["tstart"] - heads[first]["tstart"]) * 86400.0 / tsamp for h in heads]
    drifts = np.arange(-TRACKS, TRACKS + STEP / 2, STEP)
    lines, said = [None] * len(heads), {"on": [], "fits": None, "off": []}
    for i in on:
        lo, hi, _p = window(c, d, heads, i, first, n, kind)
        if i == first:
            lo, hi = c - FIRST, c + FIRST + 1
        lo, hi = max(lo, a + edge), min(hi, b - edge)
        if hi <= lo:
            return None, None
        sw = swept(zs[i][:, a:b], drifts)[:, lo - a:hi - a]
        j, k = np.unravel_index(int(np.argmax(sw)), sw.shape)
        lines[i] = (lo + int(k), float(drifts[j]))
        said["on"].append({"scan": i + 1, "height": round(float(sw[j, k]), 2),
                           "hz": round((lines[i][0] - c) * foff * 1e6, 1) + 0.0,
                           "drift_hz_s": round(lines[i][1] * foff * 1e6 / tsamp, 3)})
    coef = np.polyfit([start[i] + steps / 2.0 for i in on], [lines[i][0] + lines[i][1] * steps / 2.0 for i in on], 2)

    def slope(i):
        return float(2 * coef[0] * (start[i] + steps / 2.0) + coef[1])

    said["fits"] = round(max(abs(slope(i) - lines[i][1]) for i in on), 2)
    for i, h in enumerate(heads):
        if h["on"]:
            continue
        m = slope(i)
        k0 = int(round(float(np.polyval(coef, start[i] + steps / 2.0)) - m * steps / 2.0))
        there = {"scan": i + 1, "hz": round((k0 - c) * foff * 1e6, 1) + 0.0,
                 "drift_hz_s": round(m * foff * 1e6 / tsamp, 3),
                 "height": None, "noise": None, "as_high": None}
        said["off"].append(there)
        if not a + edge <= k0 < b - edge or abs(m) > TRACKS:
            continue  # the track has left what was cut, or moves faster than a track is looked for
        lines[i] = (k0, m)
        near = np.arange(m - LOOSE, m + LOOSE + STEP / 2, STEP)
        best = maximum_filter1d(swept(zs[i][:, a:b], near).max(axis=0), 2 * NEARBY + 1, mode="nearest")
        wide = 2 * NEARBY + 1
        centres = np.arange(edge + (k0 - a - edge) % wide, b - a - edge, wide)
        others = best[centres[np.abs(centres - (k0 - a)) > FAR]]
        height = float(best[k0 - a])
        there.update(height=round(height, 2), noise=round(float(np.percentile(others, 99)), 2),
                     as_high=round(float((others >= height).mean()), 3))
    return said, lines


def bands_at(mhz):
    listed = json.load(open(os.path.join(HERE, "bands.json")))["bands"]
    return [{"name": b["name"], "kind": b["kind"]} for b in listed if b["low_mhz"] <= mhz <= b["high_mhz"]]


def standing(found, heads, on, mhz):
    """What stands at a frequency of the first scan on the target, written as an event is: the search that holds it
    highest over its own threshold within the slice step's reach of that channel, where that search holds it
    highest, and its strength in each scan on the target."""
    first = on[0]
    h = heads[first]
    n = len(found[first]["steady"][0])
    c0 = int(round((mhz - h["fch1"]) / h["foff"]))
    lo, hi = max(0, c0 - cadence.REACH), min(n, c0 + cadence.REACH + 1)
    if hi <= lo:
        return None

    def over(k):
        return float(cadence.best_of(found[first], k)[lo:hi].max()) - cadence.SEARCHES[k].THRESHOLD

    kind = max(cadence.KINDS, key=over)
    best = cadence.best_of(found[first], kind)
    c = lo + int(np.argmax(best[lo:hi]))
    d = float(found[first]["steady"][1][c])
    strength = [round(float(best[c]), 1)]
    for i in on[1:]:
        a, b, _p = window(c, d, heads, i, first, n, kind)
        strength.append(round(float(cadence.best_of(found[i], kind)[a:b].max()), 1) if b > a else None)
    return {"frequency_mhz": round(h["fch1"] + h["foff"] * c, 6),
            "drift_hz_s": round(d * h["foff"] * 1e6 / h["tsamp"], 2), "kind": kind, "strength": strength}


def pointing(head):
    """Where the telescope pointed for a scan: right ascension and declination in degrees, and whether the
    declination is to be trusted. The manifest's place for the scan's target is; a header's is north of the equator
    alone."""
    if "ra_deg" in head and "dec_deg" in head:
        return head["ra_deg"], head["dec_deg"], True
    if "header_ra_deg" in head and "header_dec_deg" in head:
        return head["header_ra_deg"], head["header_dec_deg"], head["header_dec_deg"] >= 0
    return None


def still_lines(plain, first):
    """The lines of a slice that keep their frequency: how many the first scan on the target holds, and how the
    strongest of them rise and fall across the six scans."""
    p0 = plain[first]
    peaks = np.flatnonzero((p0 > LINE) & (p0 == maximum_filter1d(p0, 2 * APART + 1)))
    out = {"count": int(len(peaks)), "pattern": None}
    if len(peaks) >= 5:
        top = peaks[np.argsort(-p0[peaks])][:STRONGEST]
        shares = [[float(p[max(0, k - 1):k + 2].max()) / float(p0[k]) for p in plain] for k in top]
        out["pattern"] = [round(float(v), 2) for v in np.median(np.array(shares), axis=0)]
    return out


def picture(zs, heads, c, d, first, slice_number, label, kind, lines=None):
    """Six panels of whitened power around the event, or None where matplotlib is not installed. With `lines`, each
    scan's track runs between two dotted lines, NEARBY channels either side of it: where the line was followed on
    the target, and where its track puts it off it."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    fig, axes = plt.subplots(6, 1, figsize=(8, 11), sharex=False)
    for i, (z, h) in enumerate(zip(zs, heads)):
        lo, hi, p = window(c, d, heads, i, first, z.shape[1], kind)
        a, b = max(0, lo - SIDE), min(z.shape[1], hi + SIDE)
        ax = axes[i]
        ax.imshow(z[:, a:b], aspect="auto", origin="upper", cmap="viridis", vmin=-2, vmax=8,
                  extent=(a - p, b - p, z.shape[0], 0))
        steps = np.arange(z.shape[0] + 1)
        ax.plot(d * steps, steps, color="white", lw=0.8, ls="--")
        if lines and lines[i]:
            for side in (-NEARBY, NEARBY):
                ax.plot(lines[i][0] - p + side + lines[i][1] * steps, steps, color="white", lw=0.9, ls=":")
        ax.set_ylabel(f"scan {i + 1}\n{'on' if h['on'] else 'off'}", rotation=0, labelpad=24, va="center")
        ax.set_xlim(a - p, b - p)
    axes[-1].set_xlabel("channels from where the drift carries the event (one channel is %.2f Hz)"
                        % (abs(heads[0]["foff"]) * 1e6))
    named = f"event {label}" if isinstance(label, int) else f"at {label} MHz"
    second = "whitened power, time down, the dashed line the straight track that fits it best"
    if lines:
        second = "whitened power, time down; dashed, the event's drift; between the dotted lines, its track"
    fig.suptitle(f"slice {slice_number}, {named} ({kind})\n{second}", fontsize=11)
    path = f"look-{slice_number}-{label}.png"
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)
    return path


def main(argv):
    name, number = argv[0], int(argv[1])
    at = float(argv[argv.index("--at") + 1]) if "--at" in argv else None
    which = None if at is not None else int(argv[2])
    xs, heads, samples, _cost = fetch.fetch(name, number)
    found = [cadence.searched(x) for x in xs]
    on = [i for i, h in enumerate(heads) if h["on"]]
    first = on[0]
    h0 = heads[first]
    if at is None:
        evs, _counts = cadence.events(xs, heads)
        if not 1 <= which <= len(evs):
            print(json.dumps({"error": f"slice {number} of {name} has {len(evs)} events, so there is no event {which}; "
                                       "--at <MHz> looks at whatever stands at a frequency"}))
            return 1
        e = evs[which - 1]
    else:
        e = standing(found, heads, on, at)
        if e is None:
            print(json.dumps({"error": f"{at} MHz is not in slice {number} of {name}"}))
            return 1
    c = int(round((e["frequency_mhz"] - h0["fch1"]) / h0["foff"]))
    d = e["drift_hz_s"] * h0["tsamp"] / (h0["foff"] * 1e6)
    kind = e.get("kind", "steady")
    scans = []
    for i, h in enumerate(heads):
        best = cadence.best_of(found[i], kind)
        drift = found[i]["steady"][1]
        lo, hi, _p = window(c, d, heads, i, first, len(best), kind)
        k = lo + int(np.argmax(best[lo:hi]))
        scans.append({"on": h["on"], "strongest": round(float(best[k]), 1),
                      "drift_hz_s": round(float(drift[k]) * h["foff"] * 1e6 / h["tsamp"], 2)})
    zs = [steady.whiten(x) for x in xs]
    # A blinking event's width is taken in the blinking search's own whitening, the steady search's where they share it.
    zw = zs[first] if kind != "blinking" or cadence.SHARED["blinking"] else blinking.whiten(xs[first])
    plain = [found[i]["plain"] for i in range(len(heads))]
    n = len(plain[first])
    lo, hi = max(0, c - cadence.REACH), min(n, c + cadence.REACH + 1)
    k = lo + int(np.argmax(plain[first][lo:hi]))
    place = {"hz": round((k - c) * h0["foff"] * 1e6, 1),
             "heights": [round(float(p[max(0, k - 1):k + 2].max()), 1) for p in plain]}
    site = sky.SITES.get(h0.get("telescope"))
    where = pointing(h0)
    moving = None
    if site and where:
        mhz = e["frequency_mhz"]
        moving = {"drift_hz_s": round(sky.drift(where[0], where[1], h0["tstart"], mhz, site), 3),
                  "moves_hz": [round(sky.moved(where[0], where[1], h0["tstart"], heads[i]["tstart"], mhz, site), 1)
                               for i in on]}
    belt = []
    for z, h in zip(zs, heads):
        p = pointing(h)
        if site and p and p[2]:
            apart, over = sky.belt(p[0], p[1], h["tstart"] + 0.5 * z.shape[0] * h["tsamp"] / 86400.0, site)
            belt.append({"degrees": round(apart, 2), "over": round(over, 1)})
        else:
            belt.append(None)
    label = which if at is None else f"{e['frequency_mhz']:.3f}"
    followed, lines = track(zs, heads, on, c, d, kind)
    out = {
        "cadence": name,
        "slice": number,
        "samples": samples,
        "event": {"number": which, **e},
        "scans": scans,
        "hit": cadence.SEARCHES[kind].THRESHOLD,
        "seen_off": round(cadence.SEARCHES[kind].THRESHOLD - cadence.SEEN[kind], 2),
        "width_hz": width_hz(zw, c, d, h0["foff"], kind),
        "bands": bands_at(e["frequency_mhz"]),
        "place": place,
        "sky": moving,
        "belt": belt if any(b is not None for b in belt) else None,
        "still_lines": still_lines(plain, first),
        "crowd": crowd(found, on, [i for i, h in enumerate(heads) if not h["on"]], c, kind),
        "track": followed,
        "picture": picture(zs, heads, c, d, first, number, label, kind, lines),
    }
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
