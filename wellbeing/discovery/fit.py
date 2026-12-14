"""All statistical decisions are made again inside each held-out training fold."""
import numpy as np
from sklearn.linear_model import ElasticNet, Ridge
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from ..extract import check
from ..models import candidates
from .archive import DESIGN


def screen(train, test, coverage=None):
    """Keep priority order for near copies. Earlier structural blocks take precedence over activity."""
    if coverage is None:
        coverage = DESIGN["minimum_training_coverage"]
    valid = train.notna().mean()
    reason = {k: "low coverage" for k in valid.index[valid < coverage]}
    for k in train.columns.difference(list(reason)):
        if train[k].nunique() < DESIGN["minimum_distinct"]:
            reason[k] = "too few distinct values"
    names = [k for k in train if k not in reason]
    check(names, "No candidates after training coverage screen")
    imputer = SimpleImputer(strategy="median")
    scaler = StandardScaler()
    a = scaler.fit_transform(imputer.fit_transform(train[names]))
    b = scaler.transform(imputer.transform(test[names]))
    corr = np.abs(a.T @ a / len(a))
    kept = []
    for j, name in enumerate(names):
        matches = np.flatnonzero(corr[j, kept] >= DESIGN["correlation_limit"])
        if len(matches):
            reason[name] = "correlated with " + names[kept[matches[0]]]
        else:
            kept.append(j)
    return a[:, kept], b[:, kept], [names[j] for j in kept], reason


def sparse(a, y):
    """An L1/L2 model with alpha relative to the training fold's zero-solution penalty."""
    mix = DESIGN["elastic_mix"]
    maximum = np.abs(a.T @ (y-y.mean())).max() / (len(y)*mix)
    fit = ElasticNet(alpha=maximum*DESIGN["elastic_fraction"], l1_ratio=mix, tol=1e-5, max_iter=20000)
    fit.fit(a, y)
    active = np.flatnonzero(np.abs(fit.coef_) > 1e-8)
    check(len(active) and fit.n_iter_ < fit.max_iter, "Elastic net failed to converge")
    return fit, active


def ridge(a, y, b):
    model = Ridge(alpha=DESIGN["ridge_penalty"]).fit(a, y)
    return model.predict(b).clip(0, 100)


def grouped(a, test, y, train_keys, test_keys):
    # Penalised varying intercepts. Unseen groups contribute zero to predictions.
    fields = ["sa3", "sa4", "phn", "lga", "lhd"]
    enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    keys = train_keys[fields].fillna("unmapped")
    train_codes = enc.fit_transform(keys)
    test_codes = enc.transform(test_keys[fields].fillna("unmapped"))
    mapped = np.concatenate(enc.categories_) != "unmapped"
    return ridge(np.column_stack([a, train_codes[:, mapped]]), y,
                 np.column_stack([test, test_codes[:, mapped]]))


def ensemble(a, y, b, seed):
    models = candidates(seed)
    # Cap split search on wide tables. For 25 columns this exactly preserves the original forest.
    models["forest"].set_params(max_features=min(max(1, int(.7*a.shape[1])), DESIGN["forest_features_per_split"]),
                                n_jobs=DESIGN["forest_threads"])
    predictions = {name: model.fit(a, y).predict(b).clip(0, 100) for name, model in models.items()}
    return np.mean(list(predictions.values()), axis=0), predictions


def changes(model, b, actual, seed):
    """Held-out change in Elastic Net MAE. Vectorised exactly for a linear predictor."""
    raw = model.predict(b)
    error = abs(actual - raw.clip(0, 100)).mean()
    rng = np.random.default_rng(seed)
    effects = b * model.coef_
    results = []
    for _ in range(DESIGN["importance_repeats"]):
        shuffled = effects[rng.permutation(len(actual))]
        new = raw[:, None] + shuffled - effects
        results.append(abs(actual[:, None]-new.clip(0, 100)).mean(axis=0)-error)
    return np.mean(results, axis=0)


def fold_models(x, y, keys, groups, train, test, seed, secondary=False, local=False):
    """Same rows and split for every ablation. Never pool performance across designs."""
    a, b, names, removed = screen(x.iloc[train], x.iloc[test])
    check(sum(groups[k]=="benchmark" for k in names)==25, "Benchmark altered during screening")
    train_y = y[train]
    blocks = np.array([groups[k] for k in names])
    preds = {"training_mean": np.full(len(test), train_y.mean())}
    sizes = {}
    columns = {}
    for label, included in DESIGN["experiments"].items():
        mask = np.isin(blocks, included)
        method = label + "_ridge"
        preds[method] = ridge(a[:, mask], train_y, b[:, mask])
        sizes[method] = mask.sum()
        columns[label] = np.flatnonzero(mask)

    full = columns["full"]
    elastic, active = sparse(a[:, full], train_y)
    preds["elastic_net"] = elastic.predict(b[:, full]).clip(0, 100)
    sizes["elastic_net"] = len(active)
    sizes["training_mean"] = 0
    if local:
        mask = np.isin(blocks, ["phidu", *DESIGN["experiments"]["full"]])
        preds["phidu_ridge"] = ridge(a[:, mask], train_y, b[:, mask])
        sizes["phidu_ridge"] = mask.sum()
    if secondary or local:
        return preds, sizes, []

    structural = columns["structural"]
    # LHD correspondence covers only some jurisdictions. Compare the same mapped rows within this fold.
    mapped = keys.lhd.notna().to_numpy()
    if mapped[train].sum() >= 100 and mapped[test].sum() > 0:
        train_local = train[mapped[train]]
        test_local = test[mapped[test]]
        fields = [k for k in x if groups[k] in ("benchmark", "sa2", "lhd")]
        u, v, labels, _ = screen(x.iloc[train_local][fields], x.iloc[test_local][fields])
        for method in ("mapped_local", "mapped_lhd"):
            mask = [groups[k] != "lhd" or method=="mapped_lhd" for k in labels]
            pred = np.full(len(test), np.nan)
            pred[mapped[test]] = ridge(u[:, mask], y[train_local], v[:, mask])
            preds[method] = pred
            sizes[method] = sum(mask)
    preds["varying_intercepts"] = grouped(a[:, structural], b[:, structural], train_y, keys.iloc[train], keys.iloc[test])
    sizes["varying_intercepts"] = len(structural)
    for label, idx in (("benchmark", columns["benchmark"]), ("expanded", full), ("reduced", full[active])):
        pred, components = ensemble(a[:, idx], train_y, b[:, idx], seed)
        preds[label + "_ensemble"] = pred
        sizes[label + "_ensemble"] = len(idx)
        for method in ("boosting", "forest"):
            preds[label + "_" + method] = components[method]
            sizes[label + "_" + method] = len(idx)

    impact = changes(elastic, b[:, full], y[test], seed)
    # Record every considered column, including those removed in this fold.
    stats = {k: dict(feature=k, status=removed.get(k, "sensitivity only"), chosen=0,
                     coefficient=np.nan, delta_mae_pp=np.nan) for k in x}
    for j, idx in enumerate(full):
        stats[names[idx]].update(status="tested", chosen=int(j in active), coefficient=elastic.coef_[j],
                                 delta_mae_pp=impact[j])
    return preds, sizes, list(stats.values())
