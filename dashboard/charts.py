"""
Small charts drawn on the server as SVG, so the dashboard works offline (no chart library needed).
"""
from django.utils.html import escape
from django.utils.safestring import mark_safe


def _nice_max(v):
    """Round the top of the axis up to a tidy number (e.g. 3,780 -> 4,000)."""
    if v <= 0:
        return 1
    for p in range(0, 12):
        for step in (1, 2, 2.5, 5):
            top = step * 10 ** p
            if top >= v:
                return top
    return v


def line_chart(labels, values, money=False, width=720, height=240):
    """Area line chart. Every 5th label is printed on the x axis."""
    pad_l, pad_r, pad_t, pad_b = 54, 12, 12, 28
    w, h = width - pad_l - pad_r, height - pad_t - pad_b
    top = _nice_max(max(values or [0]))
    n = max(len(values) - 1, 1)
    pts = [(pad_l + i * w / n, pad_t + h - (v / top) * h) for i, v in enumerate(values)]
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart-svg" role="img" aria-label="line chart">']
    for k in range(5):  # grid + y labels
        y = pad_t + h - k * h / 4
        val = top * k / 4
        label = f"৳{val:,.0f}" if money else f"{val:,.0f}"
        out.append(f'<line x1="{pad_l}" x2="{width - pad_r}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>')
        out.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" class="axis">{label}</text>')
    if pts:
        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        area = f"{pts[0][0]:.1f},{pad_t + h} {line} {pts[-1][0]:.1f},{pad_t + h}"
        out.append(f'<polygon points="{area}" class="area"/>')
        out.append(f'<polyline points="{line}" class="line"/>')
        for (x, y), v, lab in zip(pts, values, labels):
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" class="dot"><title>{escape(lab)}: '
                       f'{"৳" if money else ""}{v:,.0f}</title></circle>')
    for i, lab in enumerate(labels):
        if i % 5 == 0 or i == len(labels) - 1:
            x = pad_l + i * w / n
            out.append(f'<text x="{x:.1f}" y="{height - 6}" text-anchor="middle" class="axis">{escape(lab)}</text>')
    out.append("</svg>")
    return mark_safe("".join(out))


def bars(rows, money=False):
    """rows: [(label, value)] -> list of dicts with a width % for simple CSS bars."""
    top = max([v for _, v in rows] or [0]) or 1
    return [{"label": lab, "value": v, "pct": round(v / top * 100, 1), "money": money} for lab, v in rows]


def donut(parts):
    """parts: [(label, value, css colour)] -> conic-gradient CSS + legend rows."""
    total = sum(v for _, v, _ in parts) or 1
    stops, start, legend = [], 0, []
    for label, value, colour in parts:
        end = start + value / total * 100
        stops.append(f"{colour} {start:.2f}% {end:.2f}%")
        legend.append({"label": label, "value": value, "pct": round(value / total * 100), "colour": colour})
        start = end
    return {"css": f"conic-gradient({', '.join(stops)})" if stops else "#e2e8ec", "legend": legend, "total": sum(v for _, v, _ in parts)}
