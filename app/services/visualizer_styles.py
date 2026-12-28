"""Audio-reactive drawings in centred 1280x720 coordinates."""
from math import cos, sin, pi, tau, exp
from colorsys import hsv_to_rgb

CYAN = (.13, .93, 1)
MINT = (.29, 1, .61)
GOLD = (1, .53, .13)
PINK = (1, .13, .48)
VIOLET = (.48, .24, 1)
WHITE = (.81, .97, 1)


def trace(c, points, color, alpha, width):
    c.move_to(*points[0])
    for x, y in points[1:]:
        c.line_to(x, y)
    c.ink(color, alpha, width)


def waveform(c, levels, t, stars, samples):
    # A running window of the real mono waveform with a luminous reflection.
    for i in range(-600, 601, 60):
        c.move_to(i, -255)
        c.line_to(i, 255)
    for i in range(-240, 241, 60):
        c.move_to(-600, i)
        c.line_to(600, i)
    c.ink(CYAN, .13, .65)
    peak = max(.35, max(map(abs, samples)))
    path = []
    for i in range(600):
        u = i/599
        v = samples[i*2]/peak
        y = 235*v*(sin(pi*u)**.55)
        path.append((1200*u-600, y))
    for k in range(5, 0, -1):
        trace(c, [(x, y*(1-.09*k)+k*5) for x,y in path], VIOLET, .33/k, 1.6)
    trace(c, path, CYAN, .28, 8)
    trace(c, path, CYAN, .98, 3.2)
    trace(c, path, WHITE, .94, 1.25)
    for i, v in enumerate(levels):
        x = (i-31.5)*18
        c.move_to(x, 281)
        c.line_to(x, 281-29*v)
    c.ink(CYAN, .75, 4)


def particles(c, levels, t, stars, samples):
    bass = sum(levels[:18])/18
    for i, (x, y, speed, phase) in enumerate(stars):
        band = levels[i%64]
        age = (phase/tau + t*(.04+speed*.04)) % 1
        radius = (20+740*age**1.65)*(1+.17*bass)
        angle = y/720*tau + .25*t + .9*age + .08*sin(t+phase)
        dx, dy = cos(angle), sin(angle)*.72
        px, py = radius*dx, radius*dy
        tail = 1+age*(4+band*26)
        c.move_to(px, py)
        c.line_to(px-tail*dx, py-tail*dy)
        color = WHITE if i%7 == 0 else (GOLD if x < 820 else PINK)
        c.ink(color, (.22+.78*band)*sin(pi*age)**.5, .6+age*speed)
    for i in range(6):
        c.arc(0, 0, (5+7*i)*(1+bass), 0, tau)
        c.ink(GOLD, .64/(i+1), 8+i*2)
    c.arc(0, 0, 4+6*bass, 0, tau)
    c.ink(WHITE, .95, 10)


def energy_sphere(c, levels, t, stars, samples):
    r = 46 + 84*t + 39*sum(levels[:17])/17
    for i in range(38):
        lat = (i-18.5)/19
        width = r*(1-lat*lat)**.5
        points = []
        for j in range(101):
            a = tau*j/100
            x = width*cos(a)
            y = r*lat + .27*width*sin(a)
            d = levels[(i+j)%64]*7*sin(a*5+5*t+i*.34)
            points.append((x*.92-y*.39, x*.39+y*.92+d))
        trace(c, points, CYAN if i%4 else WHITE, .25+.24*(1-abs(lat)), 1.5)
    for i in range(4):
        c.arc(0, 0, r+4*i, t*(1+i)+i, t*(1+i)+i+4.4)
        c.ink(WHITE if i == 0 else CYAN, .78/(i+1), 2)
    for x, y, speed, phase in stars:
        k = (y/720 - t*speed*.18) % 1
        d = r+600*k
        c.move_to(d*cos(phase), d*sin(phase))
        c.line_to((d+speed*6)*cos(phase), (d+speed*6)*sin(phase))
        c.ink(CYAN, .73*(1-k), 1.2)


def tunnel(c, levels, t, stars, samples):
    bass = sum(levels[:14])/14
    previous = None
    z0 = (t*5) % 1
    for i in range(28):
        depth = (i+z0)/28
        r = 21*exp(3.75*depth)*(1+.1*bass)
        x = 225*sin(.71*t+depth*3)*(1-depth)
        y = 120*cos(.97*t+depth*3)*(1-depth)
        angle = .42*t+depth*1.35
        ring = [(x+r*cos(angle+k*pi/4), y+r*sin(angle+k*pi/4)) for k in range(8)]
        color = hsv_to_rgb((.53+.42*depth+.04*sin(t))%1,.84,1)
        if previous:
            for a,b in zip(previous, ring):
                trace(c, [a,b], color, .3, 1)
        trace(c, ring+[ring[0]], color, (.2+.75*depth)*(.55+.45*levels[2*i]), 1+depth*3)
        previous = ring


def oscilloscope(c, levels, t, stars, samples):
    # Phase portrait: amplitude against the same signal delayed by 1.5 ms.
    for r in (80, 160, 240, 320):
        c.arc(0, 0, r, 0, tau)
        c.ink(MINT, .15, .9)
    for i in range(24):
        a = i*tau/24
        c.move_to(0,0)
        c.line_to(320*cos(a),320*sin(a))
    c.ink(MINT,.12,.8)
    gain = 230/max(.25, max(map(abs, samples)))
    path = [(v*gain, samples[i+36]*gain) for i,v in enumerate(samples[:-36])]
    trace(c, path, MINT, .17, 5)
    trace(c, path, MINT, .88, 1)
    trace(c, path[-120:], WHITE, .75, 1.1)


def milkdrop(c, levels, t, stars, samples):
    # Original kaleidoscopic ribbons, modulated by independent spectral bands.
    for k in range(24):
        u = k/24
        color = hsv_to_rgb((u*.46+t*.07)%1, .78, 1)
        points = []
        for j in range(241):
            a = tau*j/240
            r = 168+105*sin(5*a+2*t+u*5)+89*cos(3*a-t+u*4)
            r += 43*levels[k*2]*sin(8*a+t*3)
            twist = a + .5*sin(a*3+u+t) + t*.25
            points.append((1.45*r*cos(twist), r*sin(twist)))
        trace(c, points, color, .45+.32*levels[k*2], 1.5)
        trace(c, [(-x,-y) for x,y in points], color, .4, 1.1)


STYLES = {fn.__name__: fn for fn in
          (waveform, particles, energy_sphere, tunnel, oscilloscope, milkdrop)}
