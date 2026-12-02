# Ajustement final du plan Delavau (4 feuilles) et écriture des annotations Allmaps
# Mesures : grille_mesuree.json (intersections du quadrillage, en pixels de chaque feuille) ; reperes.json
# (pixel sur le plan, position actuelle d'après OpenStreetMap ou le Plan IGN). Usage : python3 ajuste.py
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modele import *
R = json.load(open(D + 'reperes.json'))
SIG_G, SIG_R = 3.0, 50.0   # écarts-types a priori : quadrillage (m), repères (m)
CADRE = {  # coins du cadre (pixels) : HG, HD, BD, BG
 '129': [(705, 2420), (7511, 2337), (7550, 9690), (709, 9748)],
 '130': [(269, 2143), (7083, 2088), (7094, 9428), (239, 9470)],
 '131': [(616, 499), (7427, 504), (7388, 7832), (572, 7842)],
 '132': [(362, 583), (7156, 592), (7123, 7919), (288, 7881)],
}
# observations de lignes partielles : (feuille, 'X' ou 'Y', valeur, px, py)
LIGNES = [('132', 'X', 250000, 913.7, 7550), ('132', 'X', 250000, 910.9, 7850), ('132', 'X', 255000, 4002.8, 7550), ('132', 'X', 255000, 4000.0, 7850),
          ('132', 'Y', 615000, 6850, 3290.6), ('132', 'Y', 615000, 7050, 3290.9), ('132', 'Y', 620000, 6850, 6402.3), ('132', 'Y', 620000, 7050, 6402.3),
          ('130', 'Y', 605000, 6950, 5900.2), ('130', 'Y', 605000, 7050, 5899.9), ('130', 'Y', 610000, 6950, 9024.8), ('130', 'Y', 610000, 7050, 9024.3)]
HOM = {f: homographie(np.array(GR[f])[:, 2:], np.array(GR[f])[:, :2]) for f in ('129', '131')}
def affine_pondere(f, h, actifs):
    a, b, tx, ty = h; M = np.array([[a, -b], [b, a]]); rows, rhs, w = [], [], []
    for X, Y, px, py in GR[f]:
        rows += [[px, py, 1, 0, 0, 0], [0, 0, 0, px, py, 1]]; rhs += [X, Y]; w += [1 / SIG_G] * 2
    for g, c, v, px, py in LIGNES:
        if g != f: continue
        rows.append([px, py, 1, 0, 0, 0] if c == 'X' else [0, 0, 0, px, py, 1]); rhs.append(v); w.append(1 / SIG_G)
    for r in R:
        if r['f'] != f or r['nom'] not in actifs: continue
        G = np.linalg.solve(M, lonlat_vers_cass(r['lon'], r['lat']) - [tx, ty]); px, py = r['px']
        rows += [[px, py, 1, 0, 0, 0], [0, 0, 0, px, py, 1]]; rhs += list(G); w += [1 / SIG_R] * 2
    A = np.array(rows) * np.array(w)[:, None]; bb = np.array(rhs) * np.array(w)
    p, *_ = np.linalg.lstsq(A, bb, rcond=None)
    return np.array([[p[0], p[1], p[2]], [p[3], p[4], p[5]], [0, 0, 1]])
def vers_grille(f, P, px):
    return appl_hom(HOM[f] if f in HOM else P[f], [px])[0]
EXCLUS = {'Cap Croisette'}  # côte trop schématisée
actifs = {r['nom'] for r in R} - EXCLUS; P = {}
h = np.array(json.load(open(D + 'etat.json'))['h'])
for it in range(6):
    for f in ('130', '132'): P[f] = affine_pondere(f, h, actifs)
    use = [r for r in R if r['nom'] in actifs]
    G = np.array([vers_grille(r['f'], P, r['px']) for r in use]); C = np.array([lonlat_vers_cass(r['lon'], r['lat']) for r in use])
    h = helmert(G, C)
    e_all = {r['nom']: float(np.hypot(*(appl_h(h, [vers_grille(r['f'], P, r['px'])])[0] - lonlat_vers_cass(r['lon'], r['lat'])))) for r in R}
    s = 1.4826 * np.median([e_all[n] for n in actifs]) if actifs else 1
    nouveaux = {n for n in e_all if e_all[n] < max(2.5 * s, 60)} - EXCLUS
    if nouveaux == actifs: break
    actifs = nouveaux
print(f'similitude grille -> Cassini : échelle {math.hypot(h[0], h[1]):.5f}, rotation {math.degrees(math.atan2(h[1], h[0])):+.3f}°')
print(f'repères retenus {len(actifs)}/{len(R)} ; écart quadratique moyen {math.sqrt(np.mean([e_all[n]**2 for n in actifs])):.1f} m ; médian {np.median([e_all[n] for n in actifs]):.1f} m')
for r in sorted(R, key=lambda r: (r['f'], r['nom'])):
    print(f"  {r['f']} {'  ' if r['nom'] in actifs else 'X '}{r['nom'][:44]:44s} {e_all[r['nom']]:6.1f} m")
# contrôle des lignes et points du quadrillage sur 130/132 (en pixels->grille)
for f in ('130', '132'):
    res = [np.hypot(*(appl_hom(P[f], [[px, py]])[0] - [X, Y])) for X, Y, px, py in GR[f]]
    res += [abs(appl_hom(P[f], [[px, py]])[0][0 if c == 'X' else 1] - v) for g, c, v, px, py in LIGNES if g == f]
    print(f'  {f} : écart au quadrillage max {max(res):.1f} m')
json.dump({'h': h.tolist(), 'P': {f: P[f].tolist() for f in P}, 'actifs': sorted(actifs)}, open(D + 'final.json', 'w'))
# --- annotations : grille de points dans le cadre de chaque feuille
MAN = {'129': '567034.3133794', '130': '567035.3133795', '131': '567036.3133796', '132': '567037.3133797'}
TAILLE = {'129': (7773, 10145), '130': (7688, 10109), '131': (7773, 10133), '132': (7845, 10229)}
items = []
for f in ('129', '130', '131', '132'):
    c = np.array(CADRE[f], float); feats = []
    for u in np.linspace(0, 1, 5):
        for v in np.linspace(0, 1, 6):
            top = c[0] + u * (c[1] - c[0]); bot = c[3] + u * (c[2] - c[3]); px, py = top + v * (bot - top)
            g = vers_grille(f, P, [px, py]); X, Ys = appl_h(h, [g])[0]; lon, lat = cass_vers_lonlat(X, Ys)
            feats.append({'type': 'Feature', 'properties': {'resourceCoords': [round(px), round(py)]},
                          'geometry': {'type': 'Point', 'coordinates': [round(lon, 7), round(lat, 7)]}})
    W, H = TAILLE[f]; poly = ' '.join(f'{x},{y}' for x, y in CADRE[f])
    ark = MAN[f]
    items.append({'id': f'https://medrbx.github.io/carte-bnr/test-allmaps/marseille-delavau-1830.json#78Fi{f}', 'type': 'Annotation',
      '@context': ['http://iiif.io/api/extension/georef/1/context.json', 'http://iiif.io/api/presentation/3/context.json'],
      'motivation': 'georeferencing',
      'target': {'type': 'SpecificResource',
        'source': {'id': f'https://archives.marseille.fr/iiif/pool1/marseille/documents/AC13055_78Fi/AC13055_78Fi{f}/FOND.TIF', 'type': 'ImageService3', 'width': W, 'height': H,
                   'partOf': [{'id': f'https://archives.marseille.fr/ark:/82766/{ark}/canvas/0/1', 'type': 'Canvas',
                               'partOf': [{'id': f'https://archives.marseille.fr/ark:/82766/{ark}/manifest', 'type': 'Manifest'}]}]},
        'selector': {'type': 'SvgSelector', 'value': f'<svg width="{W}" height="{H}"><polygon points="{poly}" /></svg>'}},
      'body': {'type': 'FeatureCollection', 'transformation': {'type': 'thinPlateSpline'}, 'features': feats}})
json.dump({'type': 'AnnotationPage', '@context': 'http://www.w3.org/ns/anno.jsonld', 'items': items},
          open(D + '../marseille-delavau-1830.json', 'w'), ensure_ascii=False, indent=1)
print('annotation écrite')
# --- repères de contrôle (position actuelle et position donnée par le calage)
ctl = []
for r in R:
    g = vers_grille(r['f'], P, r['px']); X, Ys = appl_h(h, [g])[0]; lon, lat = cass_vers_lonlat(X, Ys)
    ctl.append({'nom': r['nom'], 'feuille': '78 Fi ' + r['f'], 'actuel': [r['lon'], r['lat']], 'plan': [round(lon, 7), round(lat, 7)],
                'ecart_m': round(e_all[r['nom']]), 'retenu': r['nom'] in actifs})
json.dump(ctl, open(D + '../marseille-delavau-1830-controle.json', 'w'), ensure_ascii=False, indent=1)
print('contrôle écrit', len(ctl))
