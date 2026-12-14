# Full logistic regression for SA2 mental wellbeing median-threshold outcome,
# using the prespecified local subset of the v02 research table.
#
# Intended use:
# - Open this file in Positron and run it from the project root, or source it directly.
# - Do not paste this R code into a PowerShell prompt. From PowerShell, run the
#   companion run_full_logistic_regression_median_outcome.ps1 launcher instead.
# - Uses only base R/stats so it does not require package installation.
# - Imputation is fitted on the training split only, then applied to test data.
# - Numeric missingness is represented by an added *_missing_unknown flag, then imputed
#   with the training median. The source logistic-ready table contains numeric columns.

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
OUT_DIR <- file.path(PROJECT_ROOT, "outputs/models/logistic_full_geography_v02", RUN_TS)
dir.create(OUT_DIR, recursive = TRUE, showWarnings = FALSE)

ADD_MISSING_INDICATORS <- TRUE
CLASSIFICATION_THRESHOLD <- 0.50

log_message <- function(...) {
  cat(sprintf("[%s] %s\n", format(Sys.time(), "%H:%M:%S"), paste0(..., collapse = "")))
}

safe_name <- function(x) {
  make.names(x, unique = TRUE)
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

confusion_metrics <- function(y, p, threshold = 0.5) {
  pred <- ifelse(p >= threshold, 1L, 0L)
  tp <- sum(pred == 1 & y == 1, na.rm = TRUE)
  tn <- sum(pred == 0 & y == 0, na.rm = TRUE)
  fp <- sum(pred == 1 & y == 0, na.rm = TRUE)
  fn <- sum(pred == 0 & y == 1, na.rm = TRUE)
  data.frame(
    threshold = threshold,
    true_positive = tp,
    true_negative = tn,
    false_positive = fp,
    false_negative = fn,
    accuracy = (tp + tn) / (tp + tn + fp + fn),
    sensitivity = ifelse((tp + fn) > 0, tp / (tp + fn), NA_real_),
    specificity = ifelse((tn + fp) > 0, tn / (tn + fp), NA_real_),
    precision = ifelse((tp + fp) > 0, tp / (tp + fp), NA_real_),
    stringsAsFactors = FALSE
  )
}

reason_frame <- function(column_names, reason) {
  if (length(column_names) == 0) {
    return(data.frame(column_name = character(0), reason = character(0), stringsAsFactors = FALSE))
  }
  data.frame(column_name = column_names, reason = rep(reason, length(column_names)), stringsAsFactors = FALSE)
}

imputation_frame <- function(column_names, medians) {
  if (length(column_names) == 0) {
    return(data.frame(column_name = character(0), imputation_value = numeric(0), stringsAsFactors = FALSE))
  }
  data.frame(column_name = column_names, imputation_value = as.numeric(medians[column_names]), stringsAsFactors = FALSE)
}


fit_preprocessor <- function(train_x) {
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

apply_preprocessor <- function(x, prep) {
  out <- as.data.frame(lapply(x[, prep$kept_columns, drop = FALSE], function(v) suppressWarnings(as.numeric(v))))

  if (ADD_MISSING_INDICATORS && length(prep$missing_indicator_cols) > 0) {
    for (col in prep$missing_indicator_cols) {
      flag_name <- paste0(col, "__missing_unknown")
      out[[flag_name]] <- as.integer(is.na(out[[col]]))
    }
  }

  for (col in prep$kept_columns) {
    missing <- is.na(out[[col]])
    if (any(missing)) {
      out[[col]][missing] <- prep$medians[[col]]
    }
  }

  out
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

prep <- fit_preprocessor(train_raw[, predictor_columns, drop = FALSE])
train_x <- apply_preprocessor(train_raw[, predictor_columns, drop = FALSE], prep)
test_x <- apply_preprocessor(test_raw[, predictor_columns, drop = FALSE], prep)

train_model <- data.frame(y = train_raw[[OUTCOME]], train_x, check.names = TRUE)
test_model <- data.frame(y = test_raw[[OUTCOME]], test_x, check.names = TRUE)

name_map <- data.frame(
  original_name = c("y", names(train_x)),
  model_name = names(train_model),
  stringsAsFactors = FALSE
)
write.csv(name_map, file.path(OUT_DIR, "model_column_name_map.csv"), row.names = FALSE)

formula <- stats::reformulate(termlabels = setdiff(names(train_model), "y"), response = "y")

warnings_seen <- character(0)
capture_warnings <- function(expr) {
  withCallingHandlers(
    expr,
    warning = function(w) {
      warnings_seen <<- c(warnings_seen, conditionMessage(w))
      invokeRestart("muffleWarning")
    }
  )
}

log_message("Fitting full binomial GLM with ", ncol(train_x), " preprocessed predictors.")
fit <- capture_warnings(
  stats::glm(formula, data = train_model, family = stats::binomial(link = "logit"), control = list(maxit = 100))
)

check_fit(fit)
train_prob <- as.numeric(capture_warnings(stats::predict(fit, newdata = train_model, type = "response")))
test_prob <- as.numeric(capture_warnings(stats::predict(fit, newdata = test_model, type = "response")))

train_metrics <- data.frame(
  split = "train",
  rows = nrow(train_model),
  auc = auc_binary(train_model$y, train_prob),
  brier_score = mean((train_prob - train_model$y)^2),
  log_loss = -mean(train_model$y * log(pmax(train_prob, 1e-15)) + (1 - train_model$y) * log(pmax(1 - train_prob, 1e-15))),
  stringsAsFactors = FALSE
)
test_metrics <- data.frame(
  split = "test",
  rows = nrow(test_model),
  auc = auc_binary(test_model$y, test_prob),
  brier_score = mean((test_prob - test_model$y)^2),
  log_loss = -mean(test_model$y * log(pmax(test_prob, 1e-15)) + (1 - test_model$y) * log(pmax(1 - test_prob, 1e-15))),
  stringsAsFactors = FALSE
)
metrics <- rbind(train_metrics, test_metrics)

confusion <- rbind(
  cbind(split = "train", confusion_metrics(train_model$y, train_prob, CLASSIFICATION_THRESHOLD)),
  cbind(split = "test", confusion_metrics(test_model$y, test_prob, CLASSIFICATION_THRESHOLD))
)

coef_summary <- as.data.frame(summary(fit)$coefficients)
coef_summary$term <- rownames(coef_summary)
rownames(coef_summary) <- NULL
names(coef_summary) <- c("estimate_log_odds", "std_error", "z_value", "p_value", "term")
coef_summary$odds_ratio <- exp(coef_summary$estimate_log_odds)
coef_summary$ci_lower_95 <- exp(coef_summary$estimate_log_odds - 1.96 * coef_summary$std_error)
coef_summary$ci_upper_95 <- exp(coef_summary$estimate_log_odds + 1.96 * coef_summary$std_error)
coef_summary <- coef_summary[, c("term", "estimate_log_odds", "std_error", "z_value", "p_value", "odds_ratio", "ci_lower_95", "ci_upper_95")]

prediction_rows <- rbind(
  data.frame(
    split = "train",
    sa2_code_2021 = train_raw$sa2_code_2021,
    sa2_name_2021 = train_raw$sa2_name_2021,
    observed = train_model$y,
    predicted_probability = train_prob,
    predicted_class = as.integer(train_prob >= CLASSIFICATION_THRESHOLD),
    stringsAsFactors = FALSE
  ),
  data.frame(
    split = "test",
    sa2_code_2021 = test_raw$sa2_code_2021,
    sa2_name_2021 = test_raw$sa2_name_2021,
    observed = test_model$y,
    predicted_probability = test_prob,
    predicted_class = as.integer(test_prob >= CLASSIFICATION_THRESHOLD),
    stringsAsFactors = FALSE
  )
)

preprocess_audit <- data.frame(
  item = c(
    "source_rows",
    "source_predictor_columns",
    "train_rows",
    "test_rows",
    "preprocessed_predictor_columns",
    "dropped_all_missing_columns",
    "dropped_zero_variance_columns",
    "columns_with_training_missingness_indicators",
    "glm_converged",
    "glm_iterations",
    "aliased_or_singular_coefficients",
    "warnings_count"
  ),
  value = c(
    nrow(raw),
    length(predictor_columns),
    nrow(train_model),
    nrow(test_model),
    ncol(train_x),
    length(prep$dropped_all_missing),
    length(prep$dropped_zero_variance),
    length(prep$missing_indicator_cols),
    isTRUE(fit$converged),
    fit$iter,
    sum(is.na(coef(fit))),
    length(warnings_seen)
  ),
  stringsAsFactors = FALSE
)

write.csv(metrics, file.path(OUT_DIR, "full_logistic_metrics.csv"), row.names = FALSE)
write.csv(confusion, file.path(OUT_DIR, "full_logistic_confusion_matrix.csv"), row.names = FALSE)
write.csv(coef_summary, file.path(OUT_DIR, "full_logistic_coefficients_odds_ratios.csv"), row.names = FALSE)
write.csv(prediction_rows, file.path(OUT_DIR, "full_logistic_sa2_predictions.csv"), row.names = FALSE)
write.csv(preprocess_audit, file.path(OUT_DIR, "full_logistic_preprocess_audit.csv"), row.names = FALSE)
write.csv(data.frame(warning = unique(warnings_seen), stringsAsFactors = FALSE), file.path(OUT_DIR, "full_logistic_warnings.csv"), row.names = FALSE)
write.csv(reason_frame(prep$dropped_all_missing, "all_missing_in_training_split"), file.path(OUT_DIR, "dropped_all_missing_columns.csv"), row.names = FALSE)
write.csv(reason_frame(prep$dropped_zero_variance, "zero_variance_in_training_split"), file.path(OUT_DIR, "dropped_zero_variance_columns.csv"), row.names = FALSE)
write.csv(imputation_frame(prep$missing_indicator_cols, prep$medians), file.path(OUT_DIR, "training_imputation_values.csv"), row.names = FALSE)

saveRDS(fit, file.path(OUT_DIR, "full_logistic_glm_model.rds"))

note <- c(
  "# Full logistic regression run note",
  "",
  paste("Run timestamp:", RUN_TS),
  paste("Input file", basename(INPUT_CSV)),
  paste("Outcome:", OUTCOME),
  paste("Training median (%)", spatial$cutoff),
  "Detailed results use fold one. See spatial_validation.csv for all five PHN holdouts.",
  "Research only. The outcome is an ABS model estimate. Local need and program impact require independent evidence.",
  paste("Classification threshold:", CLASSIFICATION_THRESHOLD),
  "",
  "Missingness treatment:",
  "- Preprocessing is fitted on the training split only.",
  "- Numeric missing values receive a *_missing_unknown indicator when missingness is observed in the training split.",
  "- Numeric missing values are imputed with the training median.",
  "",
  "Model:",
  "- stats::glm with binomial logit link.",
  "- This model uses a predefined set of local Census predictors. Interpret associations cautiously.",
  "",
  "Outputs:",
  "- full_logistic_metrics.csv",
  "- full_logistic_confusion_matrix.csv",
  "- full_logistic_coefficients_odds_ratios.csv",
  "- full_logistic_sa2_predictions.csv",
  "- full_logistic_preprocess_audit.csv",
  "- full_logistic_warnings.csv",
  "- full_logistic_glm_model.rds"
)
writeLines(note, file.path(OUT_DIR, "full_logistic_run_note.md"))

log_message("Done. Outputs written to: ", OUT_DIR)
print(metrics)
print(confusion)
