"""The copies of GameFx.java: each a list of (text in 0.22's file, what it becomes). 'now' is 0.22; 'app' whatever the app has today (no patches). The 'no...' ones have a part off, to find causes."""
import os
OLD = os.path.expanduser('~/sotn-work/pass24/GameFx_022.java')                                    # 0.22's own file, the 'before' (also in the 0.22 source zip)
LAMP = "e /= 1. + .8 * lum(e);"; AMB = "amb = mix(amb, vec3(.86) + .10 * uTint, far);"; HALO = " + (e1 * .14 + e2 * .12) * (1. - spr * .55) + e3 * .04;"; EDGE = " * (1. - .16 * smoothstep(.55, 1.9, dot(c, c)))"
V = {
    'now': [], 'app': [],
    'nolamp': [(LAMP, LAMP + " e *= 0.;")],                                                        # what shines lights nothing round it
    'nohalo': [(HALO, ";")],                                                                       # no glow laid over it
    'nobase': [(AMB, "amb = vec3(1.);")],                                                          # the stone as light as the game has it
    'noedge': [(EDGE, "")],                                                                        # no dark corners
}
def old(tag): return src(tag) == OLD
def src(tag):
    """the file a copy is made from: the app's own, a draft kept in the work folder (GameFx_<tag>.java), or 0.22's"""
    d = os.path.dirname(OLD) + '/GameFx_%s.java' % tag; return None if tag == 'app' else d if os.path.exists(d) else OLD
