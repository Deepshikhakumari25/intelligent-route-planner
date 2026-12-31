"""Generate social media PNG cards for the Intelligent Route Planner.

All content is real project data (features actually implemented, measured
benchmarks, actual test counts). No fabricated metrics.

Outputs:
  docs/social/linkedin-1..5.png   1200x1500
  docs/social/instagram-1..6.png  1080x1350
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "social"
OUT.mkdir(parents=True, exist_ok=True)

FONT_DIR = Path("C:/Windows/Fonts")
F_TITLE = FONT_DIR / "arialbd.ttf"
F_BOLD = FONT_DIR / "arialbd.ttf"
F_REG = FONT_DIR / "arial.ttf"

NAVY = (26, 35, 126)
BLUE = (30, 64, 175)
ACCENT = (255, 152, 0)
GREEN = (46, 125, 50)
RED = (198, 40, 40)
WHITE = (255, 255, 255)
LIGHT = (235, 238, 245)
DARK = (30, 34, 45)
GRAY = (110, 116, 130)


def font(size, bold=False):
    return ImageFont.truetype(str(F_BOLD if bold else F_REG), size)


def card(w, h, bg=DARK):
    im = Image.new("RGB", (w, h), bg)
    return im, ImageDraw.Draw(im)


def header(dr, w, title, sub=None, h=140):
    dr.rectangle([0, 0, w, h], fill=NAVY)
    dr.rectangle([0, h - 6, w, h], fill=ACCENT)
    dr.text((48, 44), title, font=font(52, True), fill=WHITE)
    if sub:
        dr.text((50, 110), sub, font=font(24), fill=(200, 208, 235))


def footer(dr, w, h, text="Intelligent Route Planner — graph algorithms routing"):
    dr.rectangle([0, h - 64, w, h], fill=NAVY)
    dr.text((48, h - 46), text, font=font(20), fill=(200, 208, 235))


def bullet(dr, x, y, text, f, fill=LIGHT, marker="•"):
    dr.text((x, y), marker, font=f, fill=ACCENT)
    dr.text((x + 34, y), text, font=f, fill=fill)


def wrap(draw, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if draw.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = wd
    if cur:
        lines.append(cur)
    return lines


# ============ LINKEDIN (1200x1500) ============

def li1():
    w, h = 1200, 1500
    im, dr = card(w, h)
    header(dr, w, "Intelligent\nRoute Planner", "Graph algorithms · full-stack routing engine")
    dr.text((60, 260), "Find the best route through a city road network —", font=font(30), fill=LIGHT)
    dr.text((60, 305), "fastest, shortest, cheapest, eco or weighted.", font=font(30), fill=LIGHT)
    stats = [("5", "routing objectives"), ("4", "path algorithms"),
             ("8", "REST endpoints"), ("37", "automated tests")]
    x = 60
    for num, label in stats:
        dr.rounded_rectangle([x, 420, x + 250, 570], radius=14, fill=BLUE)
        dr.text((x + 30, 445), num, font=font(72, True), fill=ACCENT)
        for i, ln in enumerate(wrap(dr, label, font(22), 190)):
            dr.text((x + 30, 535 + i * 26), ln, font=font(22), fill=WHITE)
        x += 275
    dr.text((60, 680), "Built with", font=font(34, True), fill=WHITE)
    for i, t in enumerate(["Python · FastAPI · Pydantic", "React · Vite · Leaflet · OpenStreetMap",
                           "Dijkstra · A* · Yen's K-shortest · Pareto label-setting"]):
        bullet(dr, 60, 740 + i * 52, t, font(26))
    footer(dr, w, h, "Synthetic city data · simulated traffic · open source")
    return im


def li2():
    w, h = 1200, 1500
    im, dr = card(w, h)
    header(dr, w, "Algorithms", "Implemented from scratch — no routing libraries")
    items = [
        ("Dijkstra", "heapq label-correcting search over (node, prev_edge) states"),
        ("A*", "admissible heuristics for time & distance objectives only"),
        ("Yen's K-shortest", "loopless alternative routes, turn penalties preserved"),
        ("Pareto frontier", "exact multi-criteria label setting, dominance pruning"),
        ("Turn-aware", "bearing-based straight/slight/left/right/U-turn penalties"),
    ]
    y = 220
    for name, desc in items:
        dr.rounded_rectangle([60, y, w - 60, y + 150], radius=12, fill=(40, 46, 66))
        dr.text((90, y + 30), name, font=font(32, True), fill=ACCENT)
        for i, ln in enumerate(wrap(dr, desc, font(24), w - 240)):
            dr.text((90, y + 85 + i * 30), ln, font=font(24), fill=LIGHT)
        y += 175
    footer(dr, w, h)
    return im


def li3():
    w, h = 1200, 1500
    im, dr = card(w, h)
    header(dr, w, "Dynamic routing", "Traffic, closures & consistent snapshots")
    cols = [("Simulated congestion", "Seeded random or per-edge traffic factors (x0.25–5.0)"),
            ("Road closures", "Close/reopen by edge ID — static graph never mutated"),
            ("Recovery", "Base travel times preserved; recovery is exact"),
            ("Snapshots", "Versioned immutable state — concurrent requests can't corrupt each other")]
    x, y = 60, 240
    for title, desc in cols:
        dr.rounded_rectangle([x, y, x + 510, y + 300], radius=14, fill=BLUE)
        dr.text((x + 30, y + 30), title, font=font(30, True), fill=WHITE)
        for i, ln in enumerate(wrap(dr, desc, font(23), 450)):
            dr.text((x + 30, y + 95 + i * 30), ln, font=font(23), fill=LIGHT)
        x += 540
        if x > 600:
            x = 60; y += 330
    dr.text((60, y + 20), "Every response carries a state_version so clients", font=font(26), fill=LIGHT)
    dr.text((60, y + 60), "always know whether their route is stale.", font=font(26), fill=LIGHT)
    footer(dr, w, h, "All traffic is simulated — no live provider")
    return im


def li4():
    w, h = 1200, 1500
    im, dr = card(w, h)
    header(dr, w, "Measured benchmarks", "Real runs — scripts/benchmark.py")
    rows = [
        ("Nodes", "Edges", "Load s", "A* med ms", "A* p95 ms"),
        ("25", "75", "0.005", "1.5", "1.7"),
        ("100", "323", "0.022", "8.9", "12.7"),
        ("500", "1,699", "0.109", "59.2", "77.6"),
        ("1,000", "3,660", "0.25", "176", "230"),
        ("5,000", "18,415", "1.51", "1,042", "1,218"),
    ]
    y = 230
    colw = [200, 180, 160, 180, 180]
    xs = [60]
    for cw in colw[:-1]:
        xs.append(xs[-1] + cw)
    for ri, row in enumerate(rows):
        rh = 90 if ri == 0 else 80
        bg = NAVY if ri == 0 else ((40, 46, 66) if ri % 2 else (34, 40, 58))
        dr.rectangle([60, y, w - 60, y + rh], fill=bg)
        for ci, cell in enumerate(row):
            f = font(26, ri == 0)
            col = ACCENT if ri == 0 else WHITE
            dr.text((xs[ci] + 16, y + (rh - 30) // 2 + 4), cell, font=f, fill=col)
        y += rh
    dr.text((60, y + 30), "Graph load time measured separately from route latency.", font=font(24), fill=LIGHT)
    dr.text((60, y + 65), "Windows 11 · Python 3.14 · 20 runs/query · seed=7", font=font(22), fill=GRAY)
    footer(dr, w, h, "No fabricated numbers — regenerate anytime")
    return im


def li5():
    w, h = 1200, 1500
    im, dr = card(w, h)
    header(dr, w, "Full stack", "Frontend <-> backend, independently maintainable")
    layers = [
        ("React + Vite + Leaflet", "Interactive OSM map · route comparison · traffic & closure controls", ACCENT),
        ("FastAPI", "8 REST endpoints · Pydantic validation · typed errors · logging", BLUE),
        ("RoutingService", "Objective dispatch · A* vs Dijkstra · payload assembly", GREEN),
        ("Graph + GraphState", "Immutable graph · versioned snapshots · SQLite event log", RED),
    ]
    y = 240
    for name, desc, col in layers:
        dr.rounded_rectangle([60, y, w - 60, y + 190], radius=14, fill=(40, 46, 66))
        dr.rectangle([60, y, 76, y + 190], fill=col)
        dr.text((110, y + 28), name, font=font(32, True), fill=WHITE)
        for i, ln in enumerate(wrap(dr, desc, font(24), w - 220)):
            dr.text((110, y + 85 + i * 30), ln, font=font(24), fill=LIGHT)
        y += 215
    dr.text((60, y + 10), "Honest scope: synthetic city, simulated traffic,", font=font(25), fill=ACCENT)
    dr.text((60, y + 48), "eco = estimated proxy. Planned: OSM import, live traffic, EV routing.", font=font(25), fill=LIGHT)
    footer(dr, w, h)
    return im


# ============ INSTAGRAM (1080x1350) ============

def ig1():
    w, h = 1080, 1350
    im, dr = card(w, h)
    header(dr, w, "Intelligent\nRoute Planner", "graph algorithms in action", 170)
    dr.text((54, 250), "One API call. Optimal route.", font=font(44, True), fill=WHITE)
    dr.text((54, 320), "Dijkstra · A* · Yen's · Pareto — from scratch.", font=font(28), fill=ACCENT)
    # paste real screenshot strip
    try:
        shot = Image.open(OUT.parent / "screenshots" / "03-fastest-route.png").convert("RGB")
        shot = shot.crop((300, 0, 1300, 950)).resize((900, 534))
        im.paste(shot, (90, 420))
        dr.rectangle([90, 420, 990, 954], outline=BLUE, width=3)
    except Exception:
        pass
    dr.text((54, 1000), "5 objectives  ·  4 algorithms  ·  8 endpoints", font=font(28, True), fill=WHITE)
    dr.text((54, 1060), "37 tests passing  ·  real benchmarks", font=font(26), fill=LIGHT)
    footer(dr, w, h, "@intelligent-route-planner")
    return im


def ig2():
    w, h = 1080, 1350
    im, dr = card(w, h)
    header(dr, w, "5 ways to\nroute", "one engine, five objectives", 170)
    objs = [("FASTEST", "time = distance ÷ speed × traffic", GREEN),
            ("SHORTEST", "pure distance minimization", BLUE),
            ("CHEAPEST", "toll-aware routing", ACCENT),
            ("ECO", "emission proxy (estimated)", (46, 125, 50)),
            ("WEIGHTED", "normalized multi-criteria", RED)]
    y = 260
    for name, desc, col in objs:
        dr.rounded_rectangle([54, y, w - 54, y + 170], radius=16, fill=(40, 46, 66))
        dr.rectangle([54, y, 110, y + 170], fill=col)
        dr.text((140, y + 30), name, font=font(36, True), fill=WHITE)
        dr.text((140, y + 95), desc, font=font(24), fill=LIGHT)
        y += 195
    footer(dr, w, h)
    return im


def ig3():
    w, h = 1080, 1350
    im, dr = card(w, h)
    header(dr, w, "Algorithm\ndeep-dive", "state space: (node, previous edge)", 170)
    cards = [("Dijkstra", "exact · heapq · non-negative costs"),
             ("A*", "admissible h for time/distance only"),
             ("Yen's", "k loopless paths, turn-aware"),
             ("Pareto", "label setting + dominance pruning")]
    y = 260
    for i, (name, desc) in enumerate(cards):
        x = 54 + (i % 2) * 486
        yy = y + (i // 2) * 300
        dr.rounded_rectangle([x, yy, x + 462, yy + 260], radius=16, fill=NAVY)
        dr.text((x + 30, yy + 30), name, font=font(38, True), fill=ACCENT)
        for j, ln in enumerate(wrap(dr, desc, font(24), 400)):
            dr.text((x + 30, yy + 100 + j * 30), ln, font=font(24), fill=WHITE)
    dr.text((54, 900), "Turn penalties: straight 0s · slight 2s · right 5s", font=font(26), fill=LIGHT)
    dr.text((54, 945), "left 8s · U-turn 25s — from edge geometry bearings", font=font(26), fill=LIGHT)
    footer(dr, w, h, "Verified against an exhaustive path oracle")
    return im


def ig4():
    w, h = 1080, 1350
    im, dr = card(w, h)
    header(dr, w, "Dynamic\nrouting", "the city changes — routes adapt", 170)
    steps = [("1", "Simulate congestion", "seeded traffic factors on random edges"),
             ("2", "Close a road", "click any edge on the map"),
             ("3", "Recalculate", "new optimal route at new state_version"),
             ("4", "Recover", "traffic restored, roads reopened — exact")]
    y = 260
    for num, t, d in steps:
        dr.ellipse([54, y + 10, 110, y + 66], fill=ACCENT)
        dr.text((66, y + 18), num, font=font(30, True), fill=NAVY)
        dr.text((140, y + 8), t, font=font(34, True), fill=WHITE)
        dr.text((140, y + 62), d, font=font(24), fill=LIGHT)
        y += 160
    dr.rounded_rectangle([54, y + 10, w - 54, y + 180], radius=14, fill=(40, 46, 66))
    dr.text((80, y + 40), "state_version increments on every change —", font=font(26), fill=WHITE)
    dr.text((80, y + 85), "responses always reflect one consistent snapshot", font=font(26), fill=WHITE)
    footer(dr, w, h, "Simulated traffic — clearly labeled, never fake-live")
    return im


def ig5():
    w, h = 1080, 1350
    im, dr = card(w, h)
    header(dr, w, "Benchmarks", "measured, not marketing", 170)
    data = [("5,000 nodes", "18,415 edges", "1.04 s", "A* p95"),
            ("1,000 nodes", "3,660 edges", "230 ms", "A* p95"),
            ("500 nodes", "1,699 edges", "78 ms", "A* p95"),
            ("100 nodes", "323 edges", "13 ms", "A* p95")]
    y = 270
    for nodes, edges, t, lbl in data:
        dr.rounded_rectangle([54, y, w - 54, y + 130], radius=14, fill=(40, 46, 66))
        dr.text((84, y + 30), nodes, font=font(36, True), fill=WHITE)
        dr.text((84, y + 82), edges, font=font(24), fill=GRAY)
        dr.text((700, y + 35), t, font=font(44, True), fill=ACCENT)
        dr.text((700, y + 88), lbl, font=font(22), fill=LIGHT)
        y += 155
    dr.text((54, y + 20), "Load time reported separately from query latency.", font=font(24), fill=LIGHT)
    dr.text((54, y + 58), "20 runs per size · corner-to-corner fastest route", font=font(22), fill=GRAY)
    footer(dr, w, h, "docs/BENCHMARKS_RESULTS.md — reproducible")
    return im


def ig6():
    w, h = 1080, 1350
    im, dr = card(w, h)
    header(dr, w, "Quality\n& honesty", "what's real — and what's next", 170)
    dr.rounded_rectangle([54, 260, w - 54, 560], radius=16, fill=GREEN)
    dr.text((86, 290), "SHIPPED & VERIFIED", font=font(32, True), fill=WHITE)
    for i, t in enumerate(["37/37 pytest tests passing", "3/3 Playwright E2E passing",
                           "Full React+Leaflet dashboard live", "Real API data only — no mocks"]):
        bullet(dr, 86, 350 + i * 48, t, font(25), fill=WHITE)
    dr.rounded_rectangle([54, 610, w - 54, 960], radius=16, fill=(60, 40, 20))
    dr.text((86, 640), "ROADMAP (not yet built)", font=font(32, True), fill=ACCENT)
    for i, t in enumerate(["Real OSM import", "Live traffic provider",
                           "EV battery + charging optimization", "Multimodal transit"]):
        bullet(dr, 86, 700 + i * 48, t, font(25), fill=LIGHT)
    dr.text((54, 1030), "Eco routing = estimated proxy, not measured CO2.", font=font(26, True), fill=ACCENT)
    dr.text((54, 1080), "City network is synthetic; all traffic is simulated.", font=font(24), fill=LIGHT)
    footer(dr, w, h, "Documented, tested, reproducible")
    return im


def main():
    jobs = [
        ("linkedin-1.png", li1, (1200, 1500)),
        ("linkedin-2.png", li2, (1200, 1500)),
        ("linkedin-3.png", li3, (1200, 1500)),
        ("linkedin-4.png", li4, (1200, 1500)),
        ("linkedin-5.png", li5, (1200, 1500)),
        ("instagram-1.png", ig1, (1080, 1350)),
        ("instagram-2.png", ig2, (1080, 1350)),
        ("instagram-3.png", ig3, (1080, 1350)),
        ("instagram-4.png", ig4, (1080, 1350)),
        ("instagram-5.png", ig5, (1080, 1350)),
        ("instagram-6.png", ig6, (1080, 1350)),
    ]
    for name, fn, size in jobs:
        im = fn()
        assert im.size == size, (name, im.size)
        path = OUT / name
        im.save(path, "PNG")
        print("wrote", path)


if __name__ == "__main__":
    main()
