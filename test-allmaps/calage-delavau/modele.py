# Modèle commun : pixel de feuille -> quadrillage (X est, Y sud, mètres depuis Paris) -> lon/lat
import os, json, math, numpy as np
from pyproj import Transformer
D = os.path.dirname(os.path.abspath(__file__)) + '/'
CASS = '+proj=cass +lat_0=48.836439 +lon_0=2.337229 +a=6376523 +rf=308.64 +units=m'
T_fwd = Transformer.from_crs('EPSG:4326', CASS, always_xy=True)
T_inv = Transformer.from_crs(CASS, 'EPSG:4326', always_xy=True)
GR = json.load(open(D + 'grille_mesuree.json'))
def affine(src, dst):
    A = np.c_[np.asarray(src, float), np.ones(len(src))]
    C, *_ = np.linalg.lstsq(A, np.asarray(dst, float), rcond=None); return C
def appl(C, p): p = np.atleast_2d(np.asarray(p, float)); return np.c_[p, np.ones(len(p))] @ C
def lonlat_vers_cass(lon, lat):  # -> (X, Y sud)
    x, y = T_fwd.transform(lon, lat); return np.array([x, -y])
def cass_vers_lonlat(X, Ys):
    return T_inv.transform(X, -Ys)
def helmert(src, dst):  # similitude src->dst (4 paramètres)
    s = np.asarray(src, float); d = np.asarray(dst, float)
    A = np.zeros((2 * len(s), 4)); b = d.reshape(-1)
    A[0::2] = np.c_[s[:, 0], -s[:, 1], np.ones(len(s)), np.zeros(len(s))]
    A[1::2] = np.c_[s[:, 1], s[:, 0], np.zeros(len(s)), np.ones(len(s))]
    p, *_ = np.linalg.lstsq(A, b, rcond=None); return p
def appl_h(p, s):
    s = np.atleast_2d(np.asarray(s, float)); a, b, tx, ty = p
    return np.c_[a * s[:, 0] - b * s[:, 1] + tx, b * s[:, 0] + a * s[:, 1] + ty]
def homographie(src, dst):
    s = np.asarray(src, float); d = np.asarray(dst, float)
    ms, ss = s.mean(0), s.std(); md, sd = d.mean(0), d.std()
    sn, dn = (s - ms) / ss, (d - md) / sd
    A = []
    for (x, y), (u, v) in zip(sn, dn):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u]); A.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    H = np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)
    Ts = np.array([[1/ss, 0, -ms[0]/ss], [0, 1/ss, -ms[1]/ss], [0, 0, 1]])
    Td = np.array([[sd, 0, md[0]], [0, sd, md[1]], [0, 0, 1]])
    return Td @ H @ Ts
def appl_hom(H, p):
    p = np.atleast_2d(np.asarray(p, float)); q = np.c_[p, np.ones(len(p))] @ H.T; return q[:, :2] / q[:, 2:]
