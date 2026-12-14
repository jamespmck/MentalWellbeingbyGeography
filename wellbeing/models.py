"""Out-of-network predictions. Geographic folds, transformations and metrics are explicit."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .extract import CONFIG, check


def candidates(seed):
    return {
        "ridge": Ridge(alpha=25),
        "forest": RandomForestRegressor(n_estimators=100, min_samples_leaf=8, max_features=0.7, random_state=seed),
        "boosting": HistGradientBoostingRegressor(max_iter=100, max_leaf_nodes=12, learning_rate=.06,
                                                   l2_regularization=5, early_stopping=False, random_state=seed)
    }


def metrics(actual, predicted):
    errors = predicted - actual
    return dict(n=len(actual), mae_pp=np.abs(errors).mean(), rmse_pp=np.sqrt(np.mean(errors**2)),
                bias_pp=errors.mean())


def standardise(train, test):
    check(train.notna().any().all(), "Training column entirely missing")
    imputer = SimpleImputer(strategy="median")
    raw = imputer.fit_transform(train)
    scaler = StandardScaler().fit(raw)
    return scaler.transform(raw), scaler.transform(imputer.transform(test))


def splits(x, y, groups):
    check(groups.nunique() >= CONFIG["folds"] and len(x) >= 100, "Insufficient independent survey areas")
    for train, test in GroupKFold(n_splits=CONFIG["folds"]).split(x, y, groups):
        check(not set(groups.iloc[train]) & set(groups.iloc[test]), "PHN leakage")
        check(len(train) >= 50 and np.ptp(y[train]) > 0, "Insufficient training variation")
        yield train, test


def explain(model, x, y, columns, seed):
    """Shuffle on held-out data. A domain uses one common permutation for all of its columns."""
    units = [("feature", key, [i]) for i, key in enumerate(columns)]
    units += [("domain", domain, [columns.get_loc(k) for k in keys])
              for domain, keys in CONFIG["domains"].items() if keys]
    baseline = np.abs(model.predict(x).clip(0, 100) - y).mean()
    rng = np.random.default_rng(seed)
    permutations = [rng.permutation(len(y)) for _ in range(CONFIG["permutations"])]
    for level, name, indices in units:
        copies = np.repeat(x[None, :, :], len(permutations), axis=0)
        for copy, order in zip(copies, permutations):
            copy[:, indices] = x[order][:, indices]
        pred = model.predict(copies.reshape(-1, x.shape[1])).clip(0, 100).reshape(len(copies), -1)
        yield dict(level=level, variable=name, delta_mae_pp=np.abs(pred - y).mean() - baseline)


def evaluate(x, target, groups, key):
    eligible = target.notna()
    x, y, groups = x[eligible], target[eligible].to_numpy(), groups[eligible]
    check(np.isfinite(y).all() and ((y >= 0) & (y <= 100)).all(), "Invalid target rates")
    results, effects, predictions, contributions = [], [], [], []
    with threadpool_limits(limits=1):
        for fold, (train, test) in enumerate(splits(x, y, groups), 1):
            seed = CONFIG["seed"] + fold
            a, b = standardise(x.iloc[train], x.iloc[test])
            estimates = {"mean": np.full(len(test), y[train].mean())}
            for name, model in candidates(seed).items():
                model.fit(a, y[train])
                estimates[name] = model.predict(b).clip(0, 100)
                if name == "ridge":
                    # Interventional linear SHAP relative to training means, before clipping.
                    phi = b * model.coef_
                    check(np.allclose(phi.sum(axis=1) + model.intercept_, model.predict(b)), "Attribution mismatch")
                    contributions.append(pd.DataFrame(phi, columns=x.columns).assign(
                        code=x.index[test], target=key, fold=fold, intercept=model.intercept_))
                if name == "boosting":
                    effects.extend(dict(target=key, fold=fold, model=name, **r)
                                   for r in explain(model, b, y[test], x.columns, seed))
            # Equal weighting is fixed before seeing test outcomes. No selection using the test fold.
            estimates["ensemble"] = np.mean([estimates[k] for k in ("ridge", "forest", "boosting")], axis=0)
            for name, pred in estimates.items():
                results.append(dict(target=key, fold=fold, model=name, **metrics(y[test], pred),
                                    held_out=" ".join(sorted(set(groups.iloc[test])))))
            predictions.append(pd.DataFrame(dict(code=x.index[test], target=key, fold=fold, phn=groups.iloc[test].values,
                reference_pct=y[test], **estimates, difference_pp=y[test]-estimates["ensemble"],
                imputed=x.iloc[test].isna().sum(axis=1).to_numpy())))
    scores = pd.concat(predictions).sort_values("code")
    for name in ("mean", "ridge", "forest", "boosting", "ensemble"):
        results.append(dict(target=key, fold="all", model=name, **metrics(scores.reference_pct, scores[name])))
    return scores, pd.DataFrame(results), pd.DataFrame(effects), pd.concat(contributions)
