# Rank standardised associations from the median-threshold logistic model,
# using the prespecified local subset of the v02 research table.
#
# This script refits the logistic model after:
# - whole-PHN holdout with a training-only outcome threshold;
# - training-only median imputation;
# - training-only missingness indicators;
# - training-only standardisation of predictors.
#
# The resulting coefficient magnitudes are comparable as standardised log-odds.
# This is still an unpenalised full logistic model, so rank-deficient/aliased
# terms are flagged and should not be over-interpreted.

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
PROJECT_ROOT <- if (length(script_arg)) {
  normalizePath(file.path(dirname(sub("^--file=", "", script_arg[1])), "../.."))
} else normalizePath(".")
source(file.path(PROJECT_ROOT, "scripts/06_modelling/spatial_validation.R"))
INPUT_CSV <- file.path(
  PROJECT_ROOT,
  "data/processed/logistic_ready_v02/sa2_census_predictors_v02.csv"
)
OUTCOME <- "above_training_median"
ID_COLUMNS <- c("sa2_code_2021", "sa2_name_2021")

RUN_TS <- format(Sys.time(), "%Y%m%d_%H%M%S")
OUT_DIR <- file.path(PROJECT_ROOT, "outputs/models/logistic_full_geography_association_ranking_v02", RUN_TS)
dir.create(OUT_DIR, recursive = TRUE, showWarnings = FALSE)

CLASSIFICATION_THRESHOLD <- 0.50

log_message <- function(...) {
  cat(sprintf("[%s] %s\n", format(Sys.time(), "%H:%M:%S"), paste0(..., collapse = "")))
}

capture_warnings_factory <- function() {
  warnings_seen <- character(0)
  list(
    run = function(expr) {
      withCallingHandlers(
        expr,
        warning = function(w) {
          warnings_seen <<- c(warnings_seen, conditionMessage(w))
          invokeRestart("muffleWarning")
        }
      )
    },
    get = function() warnings_seen
  )
}

auc_binary <- function(y, score) {
  keep <- !is.na(y) & !is.na(score)
  y <- y[keep]
  score <- score[keep]
  n_pos <- sum(y == 1)
  n_neg <- sum(y == 0)
  if (n_pos == 0 || n_neg == 0) {
    return(NA_real_)
  }
  ranks <- rank(score, ties.method = "average")
  (sum(ranks[y == 1]) - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
}


fit_imputer <- function(train_x) {
  numeric_train <- as.data.frame(lapply(train_x, function(x) suppressWarnings(as.numeric(x))))
  all_missing <- vapply(numeric_train, function(x) all(is.na(x)), logical(1))
  numeric_train <- numeric_train[, !all_missing, drop = FALSE]

  zero_variance <- vapply(numeric_train, function(x) {
    ux <- unique(x[!is.na(x)])
    length(ux) <= 1
  }, logical(1))
  numeric_train <- numeric_train[, !zero_variance, drop = FALSE]

  medians <- vapply(numeric_train, function(x) median(x, na.rm = TRUE), numeric(1))
  missing_indicator_cols <- names(numeric_train)[vapply(numeric_train, function(x) any(is.na(x)), logical(1))]

  list(
    kept_columns = names(numeric_train),
    dropped_all_missing = names(all_missing)[all_missing],
    dropped_zero_variance = names(zero_variance)[zero_variance],
    medians = medians,
    missing_indicator_cols = missing_indicator_cols
  )
}

apply_imputer <- function(x, imputer) {
  out <- as.data.frame(lapply(x[, imputer$kept_columns, drop = FALSE], function(v) suppressWarnings(as.numeric(v))))

  if (length(imputer$missing_indicator_cols) > 0) {
    for (col in imputer$missing_indicator_cols) {
      flag_name <- paste0(col, "__missing_unknown")
      out[[flag_name]] <- as.integer(is.na(out[[col]]))
    }
  }

  for (col in imputer$kept_columns) {
    missing <- is.na(out[[col]])
    if (any(missing)) {
      out[[col]][missing] <- imputer$medians[[col]]
    }
  }

  out
}

fit_scaler <- function(train_x) {
  means <- vapply(train_x, mean, numeric(1))
  sds <- vapply(train_x, stats::sd, numeric(1))
  zero_sd <- is.na(sds) | sds == 0
  list(
    kept_columns = names(train_x)[!zero_sd],
    dropped_zero_sd = names(train_x)[zero_sd],
    means = means[!zero_sd],
    sds = sds[!zero_sd]
  )
}

apply_scaler <- function(x, scaler) {
  out <- x[, scaler$kept_columns, drop = FALSE]
  for (col in scaler$kept_columns) {
    out[[col]] <- (out[[col]] - scaler$means[[col]]) / scaler$sds[[col]]
  }
  out
}

predictor_family <- function(column_name) {
  if (grepl("__missing_unknown$", column_name) || grepl("__missing_flag$", column_name)) return("missingness")
  if (grepl("^sa3_aihw__", column_name)) return("sa3_aihw_medicare_service_use")
  if (grepl("^phn_aihw__", column_name)) return("phn_aihw_service_use_need")
  if (grepl("^phn_phidu__", column_name)) return("phn_phidu_context")
  if (grepl("^lga_phidu__", column_name)) return("lga_phidu_context")
  if (grepl("^lga_bridge__", column_name)) return("lga_bridge_quality")
  if (grepl("^lhd_equivalent__", column_name)) return("lhd_equivalent_bridge_availability")
  if (grepl("^remoteness__", column_name)) return("geography_remoteness")
  if (grepl("^language_", column_name)) return("language_spoken_at_home")
  if (grepl("^age_", column_name) || grepl("median_age", column_name)) return("age_demography")
  if (grepl("income|rent|mortgage|low_income|housing|household|bedroom|tenure", column_name)) return("wealth_housing_income")
  if (grepl("unemploy|labour|employment|jobs", column_name)) return("labour_jobs")
  if (grepl("disability|assistance|need_assistance", column_name)) return("disability_access_need")
  if (grepl("remoteness|density|area_albers", column_name)) return("geography_remoteness_density")
  if (grepl("indigenous", column_name)) return("indigenous")
  if (grepl("volunteer|lone_|vehicle", column_name)) return("social_connection_access")
  "other_social_determinants"
}

log_message("Reading input: ", INPUT_CSV)
raw <- read.csv(INPUT_CSV, check.names = FALSE, stringsAsFactors = FALSE)
required <- c(ID_COLUMNS, predictor_columns)
missing_required <- setdiff(required, names(raw))
if (length(missing_required) > 0) {
  stop("Missing required columns: ", paste(missing_required, collapse = ", "))
}

spatial <- spatial_validation(raw, PROJECT_ROOT, OUT_DIR)
raw[[OUTCOME]] <- spatial$y
train_idx <- spatial$training
test_idx <- setdiff(seq_len(nrow(raw)), train_idx)
train_raw <- raw[train_idx, , drop = FALSE]
test_raw <- raw[test_idx, , drop = FALSE]

imputer <- fit_imputer(train_raw[, predictor_columns, drop = FALSE])
train_imputed <- apply_imputer(train_raw[, predictor_columns, drop = FALSE], imputer)
test_imputed <- apply_imputer(test_raw[, predictor_columns, drop = FALSE], imputer)

scaler <- fit_scaler(train_imputed)
train_scaled <- apply_scaler(train_imputed, scaler)
test_scaled <- apply_scaler(test_imputed, scaler)

original_model_names <- names(train_scaled)
safe_model_names <- make.names(original_model_names, unique = TRUE)
names(train_scaled) <- safe_model_names
names(test_scaled) <- safe_model_names

name_map <- data.frame(
  original_name = original_model_names,
  model_name = safe_model_names,
  stringsAsFactors = FALSE
)

train_model <- data.frame(y = train_raw[[OUTCOME]], train_scaled, check.names = FALSE)
test_model <- data.frame(y = test_raw[[OUTCOME]], test_scaled, check.names = FALSE)

formula <- stats::reformulate(termlabels = safe_model_names, response = "y")
warning_capture <- capture_warnings_factory()

log_message("Fitting standardised full binomial GLM with ", length(safe_model_names), " predictors.")
fit <- warning_capture$run(
  stats::glm(formula, data = train_model, family = stats::binomial(link = "logit"), control = list(maxit = 100))
)

check_fit(fit)
train_prob <- as.numeric(warning_capture$run(stats::predict(fit, newdata = train_model, type = "response")))
test_prob <- as.numeric(warning_capture$run(stats::predict(fit, newdata = test_model, type = "response")))
warnings_seen <- warning_capture$get()

coef_summary <- as.data.frame(summary(fit)$coefficients)
coef_summary$term <- rownames(coef_summary)
rownames(coef_summary) <- NULL
names(coef_summary) <- c("standardised_log_odds", "std_error", "z_value", "p_value", "model_name")

coef_summary <- merge(coef_summary, name_map, by = "model_name", all.x = TRUE, sort = FALSE)
coef_summary$original_name[coef_summary$model_name == "(Intercept)"] <- "(Intercept)"
coef_summary$predictor_family <- vapply(coef_summary$original_name, predictor_family, character(1))
coef_summary$standardised_odds_ratio <- exp(coef_summary$standardised_log_odds)
coef_summary$ci_lower_95 <- exp(coef_summary$standardised_log_odds - 1.96 * coef_summary$std_error)
coef_summary$ci_upper_95 <- exp(coef_summary$standardised_log_odds + 1.96 * coef_summary$std_error)
coef_summary$abs_standardised_log_odds <- abs(coef_summary$standardised_log_odds)
coef_summary$direction <- ifelse(
  is.na(coef_summary$standardised_log_odds),
  "aliased_or_not_estimable",
  ifelse(coef_summary$standardised_log_odds > 0, "higher_values_associated_with_higher_odds", "higher_values_associated_with_lower_odds")
)
coef_summary$estimable <- !is.na(coef_summary$standardised_log_odds)

rankable <- coef_summary[coef_summary$model_name != "(Intercept)" & coef_summary$estimable, , drop = FALSE]
rankable <- rankable[order(-rankable$abs_standardised_log_odds, rankable$p_value), , drop = FALSE]
rankable$association_rank <- seq_len(nrow(rankable))

not_rankable <- coef_summary[coef_summary$model_name != "(Intercept)" & !coef_summary$estimable, , drop = FALSE]
not_rankable$association_rank <- rep(NA_integer_, nrow(not_rankable))

intercept <- coef_summary[coef_summary$model_name == "(Intercept)", , drop = FALSE]
intercept$association_rank <- rep(NA_integer_, nrow(intercept))

association_ranking <- rbind(
  rankable,
  not_rankable,
  intercept
)
association_ranking <- association_ranking[, c(
  "association_rank",
  "original_name",
  "model_name",
  "predictor_family",
  "direction",
  "estimable",
  "standardised_log_odds",
  "abs_standardised_log_odds",
  "std_error",
  "z_value",
  "p_value",
  "standardised_odds_ratio",
  "ci_lower_95",
  "ci_upper_95"
)]

metrics <- data.frame(
  split = c("train", "test"),
  rows = c(nrow(train_model), nrow(test_model)),
  auc = c(auc_binary(train_model$y, train_prob), auc_binary(test_model$y, test_prob)),
  brier_score = c(mean((train_prob - train_model$y)^2), mean((test_prob - test_model$y)^2)),
  log_loss = c(
    -mean(train_model$y * log(pmax(train_prob, 1e-15)) + (1 - train_model$y) * log(pmax(1 - train_prob, 1e-15))),
    -mean(test_model$y * log(pmax(test_prob, 1e-15)) + (1 - test_model$y) * log(pmax(1 - test_prob, 1e-15)))
  ),
  stringsAsFactors = FALSE
)

univariate_rows <- list()
for (model_col in safe_model_names) {
  original_col <- name_map$original_name[name_map$model_name == model_col][1]
  uni_formula <- stats::reformulate(termlabels = model_col, response = "y")
  uni_warning_capture <- capture_warnings_factory()
  uni_result <- tryCatch(
    {
      uni_fit <- uni_warning_capture$run(
        stats::glm(uni_formula, data = train_model[, c("y", model_col), drop = FALSE], family = stats::binomial(link = "logit"))
      )
      uni_train_prob <- as.numeric(uni_warning_capture$run(stats::predict(uni_fit, newdata = train_model, type = "response")))
      uni_test_prob <- as.numeric(uni_warning_capture$run(stats::predict(uni_fit, newdata = test_model, type = "response")))
      uni_coef <- as.data.frame(summary(uni_fit)$coefficients)
      if (!model_col %in% rownames(uni_coef)) {
        stop("coefficient not estimable")
      }
      beta <- uni_coef[model_col, "Estimate"]
      se <- uni_coef[model_col, "Std. Error"]
      z <- uni_coef[model_col, "z value"]
      p <- uni_coef[model_col, "Pr(>|z|)"]
      data.frame(
        original_name = original_col,
        model_name = model_col,
        predictor_family = predictor_family(original_col),
        direction = ifelse(beta > 0, "higher_values_associated_with_higher_odds", "higher_values_associated_with_lower_odds"),
        standardised_log_odds = beta,
        abs_standardised_log_odds = abs(beta),
        std_error = se,
        z_value = z,
        p_value = p,
        standardised_odds_ratio = exp(beta),
        ci_lower_95 = exp(beta - 1.96 * se),
        ci_upper_95 = exp(beta + 1.96 * se),
        train_auc = auc_binary(train_model$y, uni_train_prob),
        test_auc = auc_binary(test_model$y, uni_test_prob),
        warnings_count = length(uni_warning_capture$get()),
        estimable = TRUE,
        stringsAsFactors = FALSE
      )
    },
    error = function(e) {
      data.frame(
        original_name = original_col,
        model_name = model_col,
        predictor_family = predictor_family(original_col),
        direction = "not_estimable",
        standardised_log_odds = NA_real_,
        abs_standardised_log_odds = NA_real_,
        std_error = NA_real_,
        z_value = NA_real_,
        p_value = NA_real_,
        standardised_odds_ratio = NA_real_,
        ci_lower_95 = NA_real_,
        ci_upper_95 = NA_real_,
        train_auc = NA_real_,
        test_auc = NA_real_,
        warnings_count = length(uni_warning_capture$get()),
        estimable = FALSE,
        stringsAsFactors = FALSE
      )
    }
  )
  univariate_rows[[length(univariate_rows) + 1]] <- uni_result
}

univariate_ranking <- do.call(rbind, univariate_rows)
univariate_rankable <- univariate_ranking[univariate_ranking$estimable, , drop = FALSE]
univariate_rankable <- univariate_rankable[order(-univariate_rankable$abs_standardised_log_odds, univariate_rankable$p_value), , drop = FALSE]
univariate_rankable$association_rank <- seq_len(nrow(univariate_rankable))
univariate_not_rankable <- univariate_ranking[!univariate_ranking$estimable, , drop = FALSE]
univariate_not_rankable$association_rank <- rep(NA_integer_, nrow(univariate_not_rankable))
univariate_ranking <- rbind(univariate_rankable, univariate_not_rankable)
univariate_ranking <- univariate_ranking[, c(
  "association_rank",
  "original_name",
  "model_name",
  "predictor_family",
  "direction",
  "estimable",
  "standardised_log_odds",
  "abs_standardised_log_odds",
  "std_error",
  "z_value",
  "p_value",
  "standardised_odds_ratio",
  "ci_lower_95",
  "ci_upper_95",
  "train_auc",
  "test_auc",
  "warnings_count"
)]

audit <- data.frame(
  item = c(
    "source_rows",
    "source_predictor_columns",
    "train_rows",
    "test_rows",
    "imputed_predictor_columns",
    "standardised_predictor_columns",
    "dropped_all_missing_columns",
    "dropped_zero_variance_columns",
    "dropped_zero_sd_after_imputation_columns",
    "columns_with_training_missingness_indicators",
    "glm_converged",
    "glm_iterations",
    "aliased_or_singular_coefficients",
    "ranked_estimable_predictors",
    "ranked_univariate_estimable_predictors",
    "warnings_count"
  ),
  value = c(
    nrow(raw),
    length(predictor_columns),
    nrow(train_model),
    nrow(test_model),
    ncol(train_imputed),
    ncol(train_scaled),
    length(imputer$dropped_all_missing),
    length(imputer$dropped_zero_variance),
    length(scaler$dropped_zero_sd),
    length(imputer$missing_indicator_cols),
    isTRUE(fit$converged),
    fit$iter,
    sum(is.na(coef(fit))),
    nrow(rankable),
    nrow(univariate_rankable),
    length(warnings_seen)
  ),
  stringsAsFactors = FALSE
)

write.csv(association_ranking, file.path(OUT_DIR, "standardised_logistic_association_ranking.csv"), row.names = FALSE)
write.csv(head(rankable, 50), file.path(OUT_DIR, "top_50_standardised_logistic_associations.csv"), row.names = FALSE)
write.csv(univariate_ranking, file.path(OUT_DIR, "univariate_standardised_logistic_association_ranking.csv"), row.names = FALSE)
write.csv(head(univariate_rankable, 50), file.path(OUT_DIR, "top_50_univariate_standardised_logistic_associations.csv"), row.names = FALSE)
write.csv(metrics, file.path(OUT_DIR, "standardised_logistic_metrics.csv"), row.names = FALSE)
write.csv(audit, file.path(OUT_DIR, "standardised_logistic_association_audit.csv"), row.names = FALSE)
write.csv(data.frame(warning = unique(warnings_seen), stringsAsFactors = FALSE), file.path(OUT_DIR, "standardised_logistic_warnings.csv"), row.names = FALSE)
write.csv(name_map, file.path(OUT_DIR, "standardised_model_column_name_map.csv"), row.names = FALSE)
saveRDS(fit, file.path(OUT_DIR, "standardised_logistic_glm_model.rds"))

note <- c(
  "# Standardised logistic association ranking note",
  "",
  paste("Run timestamp:", RUN_TS),
  paste("Input file", basename(INPUT_CSV)),
  paste("Outcome:", OUTCOME),
  paste("Training median (%)", spatial$cutoff),
  "Detailed results use fold one. See spatial_validation.csv for all five PHN holdouts.",
  "Research only. The outcome is an ABS model estimate. Local need and program impact require independent evidence.",
  "",
  "Ranking method:",
  "- Training-only median imputation.",
  "- Training-only missingness indicators.",
  "- Training-only standardisation of predictors.",
  "- Full unpenalised binomial GLM.",
  "- Variables ranked by absolute standardised log-odds.",
  "- A separate univariate standardised ranking is also emitted for one-predictor-at-a-time associations.",
  "",
  "Interpretation:",
  "- Positive standardised log-odds means higher predictor values are associated with higher odds of the SA2 being above the training-area median.",
  "- Negative standardised log-odds means higher predictor values are associated with lower odds.",
  "- Because this is a full unpenalised model with correlated predictors, p-values and rank order should be treated as screening evidence, not final causal evidence.",
  "- The univariate ranking is more stable for describing marginal association strength, but it is not adjusted for confounding.",
  "- Aliased/singular coefficients are flagged as not estimable and are not ranked."
)
writeLines(note, file.path(OUT_DIR, "standardised_logistic_association_ranking_note.md"))

log_message("Done. Outputs written to: ", OUT_DIR)
print(metrics)
print(head(rankable[, c("association_rank", "original_name", "predictor_family", "direction", "standardised_log_odds", "p_value")], 25))
print(head(univariate_rankable[, c("association_rank", "original_name", "predictor_family", "direction", "standardised_log_odds", "p_value", "test_auc")], 25))
