"""Round-4 combiners: 16 walk-forward portfolio-construction methods over the strategy book.

Every combiner is a function of past data only: at a decision date d it sees the monthly net returns of the
strategies with label <= d and the market-state context with label <= d. Hyperparameters are frozen in
protocols/round4/combiners.json. See that file for the references.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize

from .. import config as _config
from .. import features as _features
from ..features import price_returns
from . import allocators as _allocators
from . import allocators3 as A3


def _cap(w: np.ndarray, cap: float) -> np.ndarray:
    """Iterative water-filling cap (converges fully; the round-3 helper stops after 20 passes)."""
    n = len(w)
    if n * cap < 1:
        return np.full(n, 1.0 / n)
    w = np.asarray(w, float).copy()
    w = w / w.sum()
    for _ in range(500):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over & (w < cap - 1e-12)
        if not free.any():
            break
        w[free] += excess * w[free] / w[free].sum()
    return w / w.sum()

SEED = 42
MIN_OWN = A3.MIN_OWN
FEATURES = ["ret_1m", "ret_3m", "ret_12m", "vol_12m", "drawdown_36m", "avg_corr_12m",
            "vix_z", "vix_slope", "curve_10y_2y", "spy_ret_12m"]


# ------------------------------------------------------------------ context
def macro_ctx(mkt, index: pd.Index) -> pd.DataFrame:
    """Market state per monthly label L, from daily data <= L (as-of). Columns: logvix, vix_slope, curve, spy_r12, spy_vol3, spy_r1."""
    adj = mkt.adj
    spy = adj["SPY"]
    cv = mkt.macro["curve"]
    d = pd.DataFrame({"logvix": np.log(mkt.vix), "vix_slope": mkt.vix3m - mkt.vix,
                      "curve": (cv[10] - cv[2]) if (10 in cv.columns and 2 in cv.columns) else np.nan,
                      "spy_r12": spy / spy.shift(252) - 1,
                      "spy_vol3": price_returns(spy.to_frame()).iloc[:, 0].rolling(63, min_periods=40).std() * np.sqrt(252),
                      "spy_r1": spy / spy.shift(21) - 1})
    return d.reindex(d.index.union(index)).ffill().reindex(index)


# ------------------------------------------------------------------ helpers
def _erc_weights(Rc: pd.DataFrame) -> np.ndarray:
    sig, C, S = A3.estimate_cov(Rc)
    return A3.erc(sig, C, S, None)


def _finish(w: np.ndarray, cols: list, all_cols) -> pd.Series:
    w = np.clip(np.asarray(w, float), 0, None)
    w = w / w.sum() if w.sum() > 0 else np.full(len(w), 1.0 / len(w))
    w = _cap(w, A3.cap_for(len(cols)))
    out = pd.Series(0.0, index=all_cols)
    out[cols] = w
    return out


def _slsqp(obj, n, cap):
    x = minimize(obj, np.full(n, 1.0 / n), bounds=[(0, cap)] * n, constraints=[{"type": "eq", "fun": lambda x: x.sum() - 1}],
                 method="SLSQP", options={"maxiter": 200}).x
    return np.clip(x, 0, None)


def _minvar(S, cap=1.0):
    n = len(S)
    if n == 1:
        return np.array([1.0])
    x = _slsqp(lambda x: x @ S @ x, n, max(cap, 1.0 / n))
    return x / x.sum()


def _prior_mu(Rc, sig):
    sr = (Rc.mean() / Rc.std(ddof=1)).to_numpy()
    return A3.SHRINK_MU * np.nanmean(sr) * sig + (1 - A3.SHRINK_MU) * Rc.mean().to_numpy()


def mp_denoise(C: np.ndarray, T: int) -> np.ndarray:
    """Marchenko-Pastur denoising (constant residual eigenvalue): eigenvalues below (1+sqrt(q))^2 are replaced by their mean."""
    n = len(C)
    q = n / max(T, 1)
    ev, V = np.linalg.eigh((C + C.T) / 2)
    ev, V = ev[::-1], V[:, ::-1]
    lam_max = (1 + np.sqrt(q)) ** 2
    k = int((ev > lam_max).sum())
    if k < n:
        ev = ev.copy()
        ev[k:] = ev[k:].mean()
    Cd = (V * ev) @ V.T
    d = np.sqrt(np.diag(Cd))
    return Cd / np.outer(d, d)


# ------------------------------------------------------------------ static combiners
def c_ew(Rc, **k):  return A3.equal_weight(*_cov(Rc), None)
def c_iv(Rc, **k):  return A3.inverse_vol(*_cov(Rc), None)
def c_erc(Rc, **k): return A3.erc(*_cov(Rc), None)
def c_hrp(Rc, **k): return A3.hrp(*_cov(Rc), None)


def _cov(Rc):
    return A3.estimate_cov(Rc)


def c_mdp(Rc, **k):
    sig, C, S = _cov(Rc)
    return A3.mdp(sig, C, S, None)


def c_nco(Rc, **k):
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    sig, C, S = _cov(Rc)
    n = len(sig)
    Cd = mp_denoise(C, len(Rc))
    Sd = Cd * np.outer(sig, sig)
    if n < 4:
        return _minvar(Sd)
    D = np.sqrt(np.clip((1 - Cd) / 2, 0, None))
    best, lab = -2.0, np.zeros(n, int)
    for kc in range(2, min(6, n - 1) + 1):
        lbl = KMeans(kc, n_init=10, random_state=SEED).fit_predict(D)
        if len(set(lbl)) < 2:
            continue
        s = silhouette_score(D, lbl)
        if s > best:
            best, lab = s, lbl
    ks = sorted(set(lab))
    W = np.zeros((n, len(ks)))
    for j, c in enumerate(ks):
        idx = np.where(lab == c)[0]
        W[idx, j] = _minvar(Sd[np.ix_(idx, idx)])
    outer = _minvar(W.T @ Sd @ W)
    return W @ outer


def c_lwmv(Rc, **k):
    from sklearn.covariance import LedoitWolf
    sig, C, S0 = _cov(Rc)
    S = LedoitWolf().fit(Rc.fillna(Rc.mean()).to_numpy()).covariance_
    d = np.sqrt(np.diag(S))
    return A3.mv(d, S / np.outer(d, d), S, _prior_mu(Rc, d))


def c_bl(Rc, **k):
    sig, C, S = _cov(Rc)
    n = len(sig)
    delta, tau = 2.5, 0.05
    pi = delta * S @ _erc_weights(Rc)
    Q = Rc.tail(12).mean().to_numpy()
    Q = np.where(np.isnan(Q), pi, Q)
    Om = tau * np.diag(np.diag(S))
    mu = pi + tau * S @ np.linalg.solve(tau * S + Om, Q - pi)
    return _slsqp(lambda x: -(x @ mu) + 0.5 * delta * x @ S @ x, n, A3.cap_for(n))


def c_cvar(Rc, alpha=0.95, kappa=1.0, **k):
    sig, C, S = _cov(Rc)
    n = len(sig)
    mu = _prior_mu(Rc, sig)
    X = Rc.tail(120).fillna(Rc.mean()).to_numpy()
    T = len(X)
    cap = A3.cap_for(n)
    # variables: w (n), zeta (1), z (T); min zeta + sum z /((1-a)T) - kappa mu'w ; z >= -Xw - zeta ; z >= 0
    c = np.concatenate([-kappa * mu, [1.0], np.full(T, 1.0 / ((1 - alpha) * T))])
    A_ub = np.hstack([-X, -np.ones((T, 1)), -np.eye(T)])
    b_ub = np.zeros(T)
    A_eq = np.concatenate([np.ones(n), [0.0], np.zeros(T)])[None, :]
    bounds = [(0, cap)] * n + [(None, None)] + [(0, None)] * T
    r = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[1.0], bounds=bounds, method="highs")
    return r.x[:n] if r.status == 0 else np.full(n, 1.0 / n)


def c_dro(Rc, **k):
    sig, C, S = _cov(Rc)
    n = len(sig)
    mu = _prior_mu(Rc, sig)
    eps = 0.25 * float(np.median(sig))
    return _slsqp(lambda x: -(x @ mu) + 2.0 * x @ S @ x + eps * np.sqrt(x @ x), n, A3.cap_for(n))


STATIC = {"EW": c_ew, "IV": c_iv, "ERC": c_erc, "HRP": c_hrp, "NCO": c_nco, "LW_MV": c_lwmv, "BL": c_bl,
          "CVAR": c_cvar, "MDP": c_mdp, "DRO": c_dro}


# ------------------------------------------------------------------ online learners
class _Online:
    def __init__(self):
        self.t = 0
        self.cols = None


class EG(_Online):
    """Exponentiated gradient / Hedge on vol-standardised returns, eta = sqrt(8 ln n / t)."""
    def weights(self, R, **k):
        if self.cols is None:
            self.cols = list(R.columns)
            self.w = np.full(len(self.cols), 1.0 / len(self.cols))
        n = len(self.cols)
        X = R.to_numpy()
        for i in range(self.t, len(X)):
            hist = X[: i + 1]
            sd = np.nanstd(hist, axis=0, ddof=1) if i >= 3 else np.full(n, 0.03)
            sd = np.where(np.isnan(sd) | (sd < 0.005), 0.03, sd)
            r = np.nan_to_num(X[i]) / sd
            self.w = self.w * np.exp(np.sqrt(8 * np.log(n) / (i + 1)) * r)
            self.w = self.w / self.w.sum()
        self.t = len(X)
        return self.w.copy()


class ONS(_Online):
    """Online Newton Step (Agarwal et al. 2006), beta=1, eps=1, 10% uniform mix."""
    BETA, EPS, MIX = 1.0, 1.0, 0.1

    def weights(self, R, **k):
        if self.cols is None:
            self.cols = list(R.columns)
            n = len(self.cols)
            self.p, self.A, self.b = np.full(n, 1.0 / n), self.EPS * np.eye(n), np.zeros(n)
        n = len(self.cols)
        X = R.to_numpy()
        for i in range(self.t, len(X)):
            x = 1.0 + np.nan_to_num(X[i])
            g = x / (self.p @ x)
            self.A = self.A + np.outer(g, g)
            self.b = self.b + (1 + 1 / self.BETA) * g
            c = np.linalg.solve(self.A, self.b)
            A = self.A
            q = minimize(lambda p, c=c, A=A: (p - c) @ A @ (p - c), self.p, jac=lambda p, c=c, A=A: 2 * A @ (p - c), bounds=[(0, 1)] * n,
                         constraints=[{"type": "eq", "fun": lambda p: p.sum() - 1}], method="SLSQP", options={"maxiter": 100}).x
            self.p = np.clip(q, 0, None) / np.clip(q, 0, None).sum()
        self.t = len(X)
        return (1 - self.MIX) * self.p + self.MIX / n


# ------------------------------------------------------------------ panel features (ML)
def panel(R: pd.DataFrame, ctx: pd.DataFrame):
    """Causal panel from history R (labels <= d): X (T,n,F), y (T,n) next-month return / vol, y_raw, mask. Row j uses rows <= j only."""
    W = (1 + R.fillna(0)).cumprod()
    F = {"ret_1m": R, "ret_3m": R.rolling(3, min_periods=3).sum(), "ret_12m": R.rolling(12, min_periods=12).sum(),
         "vol_12m": R.rolling(12, min_periods=12).std(),
         "drawdown_36m": W / W.rolling(36, min_periods=12).max() - 1}
    oth = pd.DataFrame({c: R.drop(columns=c).mean(axis=1) for c in R.columns})
    F["avg_corr_12m"] = pd.DataFrame({c: R[c].rolling(12, min_periods=12).corr(oth[c]) for c in R.columns})
    lv = ctx["logvix"].reindex(R.index)
    z = (lv - lv.rolling(36, min_periods=12).mean()) / lv.rolling(36, min_periods=12).std()
    for name, s in [("vix_z", z), ("vix_slope", ctx["vix_slope"]), ("curve_10y_2y", ctx["curve"]), ("spy_ret_12m", ctx["spy_r12"])]:
        F[name] = pd.DataFrame({c: s.reindex(R.index) for c in R.columns})
    X = np.stack([F[f].to_numpy() for f in FEATURES], axis=2)
    nxt = R.shift(-1)
    y_raw = nxt.to_numpy()
    y = (nxt / F["vol_12m"]).to_numpy()
    mask = np.isfinite(X).all(axis=2) & R.notna().to_numpy()
    return X, y, y_raw, mask


class GBM(_Online):
    def __init__(self):
        super().__init__()
        self.model, self.fit_k = None, None

    def _fit(self, X, y, mask, k):
        from sklearn.ensemble import GradientBoostingRegressor
        rows = [(j, i) for j in range(0, k - 1) for i in range(X.shape[1]) if mask[j, i] and np.isfinite(y[j, i])]
        if len(rows) < 120:
            return None
        Xt = np.array([X[j, i] for j, i in rows])
        yt = np.clip(np.array([y[j, i] for j, i in rows]), -5, 5)
        return GradientBoostingRegressor(n_estimators=100, max_depth=3, learning_rate=0.05, subsample=0.8,
                                         min_samples_leaf=40, random_state=SEED).fit(Xt, yt)

    def weights(self, R, ctx=None, **k):
        X, y, _, mask = panel(R, ctx)
        kk = len(R) - 1                      # last row index; training rows j <= kk-2 (purge + embargo)
        if self.model is None or kk - self.fit_k >= 12:
            m = self._fit(X, y, mask, kk)
            if m is not None:
                self.model, self.fit_k = m, kk
        cols = [i for i in range(R.shape[1]) if mask[kk, i]]
        base = np.zeros(R.shape[1])
        el = [c for c in cols if R.iloc[:, c].notna().sum() >= MIN_OWN]
        if len(el) < 2:
            return None
        base[el] = _erc_weights(R.iloc[:, el])
        if self.model is None:
            return base
        pred = self.model.predict(X[kk, el])
        z = (pred - pred.mean()) / (pred.std() + 1e-9)
        w = np.zeros(R.shape[1])
        w[el] = base[el] * np.exp(0.5 * z)
        return w / w.sum()


class E2E(_Online):
    """Linear softmax policy trained to maximise selection-window Sharpe (numpy Adam, manual gradients)."""
    def __init__(self):
        super().__init__()
        self.theta, self.fit_k, self.mu, self.sd = None, None, None, None

    @staticmethod
    def _train(Xs, yr, m, steps=300, lr=0.05, l2=0.05):
        T, n, F = Xs.shape
        th, mom, vel = np.zeros(F), np.zeros(F), np.zeros(F)
        for s in range(1, steps + 1):
            lg = np.where(m, Xs @ th, -1e9)
            lg = lg - lg.max(1, keepdims=True)
            w = np.exp(lg) * m
            w = w / w.sum(1, keepdims=True)
            yy = np.where(m, yr, 0.0)
            P = (w * yy).sum(1)
            mu, sd = P.mean(), P.std() + 1e-12
            dP = 1 / (T * sd) - mu * (P - mu) / (T * sd ** 3)
            dlog = (dP[:, None] * w * (yy - P[:, None])) * m
            grad = -(dlog[:, :, None] * Xs).sum((0, 1)) + 2 * l2 * th
            mom = 0.9 * mom + 0.1 * grad
            vel = 0.999 * vel + 0.001 * grad ** 2
            th = th - lr * (mom / (1 - 0.9 ** s)) / (np.sqrt(vel / (1 - 0.999 ** s)) + 1e-8)
        return th

    def weights(self, R, ctx=None, **k):
        X, y, y_raw, mask = panel(R, ctx)
        kk = len(R) - 1
        el = [i for i in range(R.shape[1]) if mask[kk, i] and R.iloc[:, i].notna().sum() >= MIN_OWN]
        if len(el) < 2:
            return None
        if self.theta is None or kk - self.fit_k >= 12:
            tr = [j for j in range(0, kk - 1) if mask[j].any() and np.isfinite(y_raw[j][mask[j]]).all()]
            if len(tr) >= 48:
                Xt, mt, yt = X[tr], mask[tr], y_raw[tr]
                flat = Xt[mt]
                self.mu, self.sd = flat.mean(0), flat.std(0) + 1e-9
                Xs = np.where(mt[:, :, None], (np.nan_to_num(Xt) - self.mu) / self.sd, 0.0)
                self.theta, self.fit_k = self._train(Xs, yt, mt), kk
        w = np.zeros(R.shape[1])
        if self.theta is None:
            w[el] = 1.0 / len(el)
            return w
        lg = ((X[kk, el] - self.mu) / self.sd) @ self.theta
        e = np.exp(lg - lg.max())
        w[el] = e / e.sum()
        return w


class HMM(_Online):
    """Two-state Gaussian mixture on market state; soft blend of ERC (risk-on) and beta-averse ERC (risk-off)."""
    def weights(self, R, ctx=None, **k):
        from sklearn.mixture import GaussianMixture
        el = [c for c in R.columns if R[c].notna().sum() >= MIN_OWN]
        if len(el) < 2:
            return None
        base = _erc_weights(R[el])
        F = pd.DataFrame({"lv": ctx["logvix"], "sl": ctx["vix_slope"], "sv": ctx["spy_vol3"], "r12": ctx["spy_r12"], "cv": ctx["curve"]}).reindex(R.index)
        F = F.dropna()
        out = pd.Series(0.0, index=R.columns)
        if len(F) < 60 or F.index[-1] != R.index[-1]:
            out[el] = base
            return out.to_numpy()
        Z = ((F - F.mean()) / F.std()).to_numpy()
        gm = GaussianMixture(2, covariance_type="full", n_init=3, random_state=SEED).fit(Z)
        off = int(np.argmax(gm.means_[:, 0]))
        p_off = float(gm.predict_proba(Z[-1:])[0, off])
        spy = ctx["spy_r1"].reindex(R.index)
        beta = np.array([R[c].tail(36).cov(spy.tail(36)) / spy.tail(36).var() for c in el])
        beta = np.clip(np.nan_to_num(beta), -1, 2)
        w_off = base * np.exp(-2 * beta)
        w_off = w_off / w_off.sum()
        out[el] = p_off * w_off + (1 - p_off) * base
        return out.to_numpy()


STATEFUL = {"EG": EG, "ONS": ONS, "GBM": GBM, "E2E": E2E, "HMM": HMM}
NAMES = ["EW", "IV", "ERC", "HRP", "NCO", "LW_MV", "BL", "CVAR", "MDP", "DRO", "EG", "ONS", "GBM", "E2E", "HMM"]
ALL_COMBINERS = NAMES + ["MV"]   # MV: round-3 shrunk mean-variance, kept as the sixteenth trial


def combine_at(name: str, R: pd.DataFrame, ctx: pd.DataFrame, state=None) -> pd.Series:
    """Weights from history R (rows = months with label <= decision date). Sleeves with < 36 months get 0."""
    cols = [c for c in R.columns if R[c].notna().sum() >= MIN_OWN]
    out = pd.Series(0.0, index=R.columns)
    if not cols:
        return out
    if len(cols) == 1:
        out[cols] = 1.0
        return out
    if name == "MV":
        return A3.weights_at(R, "MV")
    if name in STATIC:
        w = np.clip(STATIC[name](R[cols]), 0, None)
        out[cols] = _cap(w / w.sum(), A3.cap_for(len(cols)))
        return out
    w = state.weights(R, ctx=ctx)
    if w is None:
        out[cols] = 1.0 / len(cols)
        return out
    w = np.asarray(w, float)
    elig = np.array([c in cols for c in R.columns])
    w = np.where(elig, w, 0.0)
    if w.sum() <= 0:
        w = elig.astype(float)
    idx = np.where(elig)[0]
    out.iloc[idx] = _cap(w[idx] / w[idx].sum(), A3.cap_for(len(idx)))  # type: ignore[call-overload]  # pandas-stubs: iloc setitem with ndarray indexer
    return out


_CODE_DEPENDENCIES = (sys.modules[__name__], A3, _allocators, _features, _config)
CACHE_DIR: Path | None = None   # set by the daily job only; the backtest never reads or writes a cache


def _library_versions() -> str:
    """Versions of the numerical libraries (a new release can change a result in the last digits)."""
    from importlib import metadata
    out = [sys.version.split()[0]]
    for pkg in ("numpy", "pandas", "scipy", "scikit-learn", "torch"):
        try:
            out.append(f"{pkg}={metadata.version(pkg)}")
        except metadata.PackageNotFoundError:
            out.append(f"{pkg}=absent")
    return "|".join(out)


def _cache_key(name: str, R: pd.DataFrame, ctx: pd.DataFrame, dates) -> str:
    """Digest of everything a walk-forward up to the last decision date can depend on: the combiner, its code, the seed and the data."""
    last = dates[-1]
    h = hashlib.sha256()
    h.update(f"{name}|{SEED}|{last}|{len(dates)}|".encode())
    for mod in _CODE_DEPENDENCIES:                       # this module and every module whose code a combiner runs
        h.update(Path(mod.__file__ or "").read_bytes())
    h.update(_library_versions().encode())
    for df in (R.loc[:last], ctx.loc[:last]):
        h.update(pd.util.hash_pandas_object(df, index=True).to_numpy().tobytes())
        h.update(",".join(map(str, df.columns)).encode())
    return h.hexdigest()


def walk_forward(name: str, mret: pd.DataFrame, ctx: pd.DataFrame, dates) -> pd.DataFrame:
    """Month-end weights of combiner ``name``. With ``CACHE_DIR`` set (daily job) the result is reused while every input up to the
    last decision date is unchanged, which is the case on every day of a month except the first after a month-end; a miss recomputes."""
    cache = None
    if CACHE_DIR is not None and len(dates):
        cache = Path(CACHE_DIR) / f"wf_{name}_{_cache_key(name, mret, ctx, dates)[:24]}.pkl"
        if cache.exists():
            try:
                return pd.read_pickle(cache)
            except Exception:           # a damaged cache file is never fatal: recompute
                cache.unlink(missing_ok=True)
    out = _walk_forward(name, mret, ctx, dates)
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix(".tmp")
        out.to_pickle(tmp)
        tmp.replace(cache)
    return out


def _walk_forward(name: str, mret: pd.DataFrame, ctx: pd.DataFrame, dates) -> pd.DataFrame:
    state = STATEFUL[name]() if name in STATEFUL else None
    rows = {}
    for d in dates:
        R = mret.loc[:d].dropna(how="all")
        if R.empty:
            continue
        w = combine_at(name, R, ctx.loc[:d], state)
        if w.sum() > 0:
            rows[d] = w
    return pd.DataFrame(rows).T
